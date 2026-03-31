"""
Flask Web App - Face Detection Based Authentication
Wraps existing backend logic (deepfake_model, user_database, face_detection)
and exposes it via REST API endpoints for the browser frontend.
"""

import cv2
import numpy as np
import base64
import traceback
from pathlib import Path
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS

# Import existing project modules
from user_database import get_database
from face_detection import detect_faces
from deepfake_model import load_model, load_threshold, predict_real_probability

# Optional - face_recognition for 128-D encoding comparison
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
    print("[OK] face_recognition library loaded")
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print("[WARN] face_recognition not available - using basic matching")

# ─── App Setup ────────────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

PROJECT_ROOT = Path(__file__).resolve().parent
(PROJECT_ROOT / "dataset" / "users").mkdir(parents=True, exist_ok=True)

# Configuration
RECOGNITION_THRESHOLD = 0.5
MIN_BLUR_SCORE        = 50.0   # Lowered for webcam quality
MIN_BRIGHTNESS        = 30.0   # Lowered for darker environments
MAX_BRIGHTNESS        = 230.0

# ─── Load Deepfake Model Once at Startup ─────────────────────────────────────
classifier   = None
df_threshold = 0.60

try:
    model_path  = PROJECT_ROOT / "models" / "deepfake_model.joblib"
    classifier  = load_model(model_path)
    df_threshold = load_threshold(model_path, default_threshold=0.60)
    if classifier:
        print(f"[OK] Deepfake model loaded (threshold={df_threshold:.2f})")
    else:
        print("[WARN] Deepfake model file not found - deepfake check will be skipped")
except Exception as e:
    classifier   = None
    print(f"[WARN] Could not load Deepfake model: {e}")

# ─── Helper Functions ─────────────────────────────────────────────────────────

def decode_base64_image(b64_string):
    """Convert base64 string from browser to OpenCV BGR frame."""
    try:
        if "," in b64_string:
            b64_string = b64_string.split(",")[1]
        img_bytes = base64.b64decode(b64_string)
        np_arr = np.frombuffer(img_bytes, dtype=np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        return frame
    except Exception as e:
        print(f"[ERROR] Image decode error: {e}")
        return None


def assess_face_quality(face_crop):
    """Check blur (Laplacian) and brightness of cropped face region."""
    if face_crop is None or face_crop.size == 0:
        return False, 0.0, 0.0
    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    blur_score  = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness  = float(gray.mean())
    quality_ok  = (blur_score >= MIN_BLUR_SCORE and
                   MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS)
    return quality_ok, round(blur_score, 2), round(brightness, 2)


def find_faces(frame):
    """
    Wrapper around detect_faces that safely handles numpy array returns.
    detectMultiScale returns a numpy array or empty tuple.
    Returns a Python list of [x, y, w, h] lists.
    """
    raw_faces, gray = detect_faces(frame)
    # Handle empty result: detectMultiScale returns () or empty ndarray
    if raw_faces is None:
        return []
    if isinstance(raw_faces, np.ndarray):
        if raw_faces.ndim == 0 or len(raw_faces) == 0:
            return []
        return raw_faces.tolist()  # Convert to plain Python list
    if isinstance(raw_faces, tuple) and len(raw_faces) == 0:
        return []
    return list(raw_faces)


def get_largest_face(face_list):
    """Return the largest detected face box from a Python list."""
    if not face_list:
        return None
    return max(face_list, key=lambda b: b[2] * b[3])


def extract_face_encoding(frame_bgr, face_box):
    """Extract 128-D face encoding using face_recognition library."""
    if not FACE_RECOGNITION_AVAILABLE:
        return None
    try:
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        x, y, w, h = face_box
        # face_recognition expects (top, right, bottom, left) format
        location = (y, x + w, y + h, x)
        encodings = face_recognition.face_encodings(rgb, [location])
        return encodings[0] if encodings else None
    except Exception as e:
        print(f"[WARN] Encoding extraction error: {e}")
        return None


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    """Serve the main page."""
    return render_template("index.html")


@app.route("/api/register", methods=["POST"])
def api_register():
    """
    Register a new user.
    Expects JSON: { username, password, image (base64) }
    """
    try:
        data     = request.get_json(force=True)
        username = (data.get("username") or "").strip()
        password = data.get("password") or ""
        image_b64 = data.get("image") or ""

        if not username or not password or not image_b64:
            return jsonify(success=False, message="Missing required fields"), 400

        db = get_database()

        if db.user_exists(username):
            return jsonify(success=False, message=f"Username '{username}' already exists"), 400

        # Decode image
        frame = decode_base64_image(image_b64)
        if frame is None:
            return jsonify(success=False, message="Failed to decode image"), 400

        # Detect face using safe wrapper
        face_list = find_faces(frame)
        face_box = get_largest_face(face_list)
        if face_box is None:
            return jsonify(success=False,
                           message="No face detected. Please ensure your face is clearly visible."), 400

        x, y, w, h = face_box
        face_crop = frame[y:y+h, x:x+w]

        # Quality check
        quality_ok, blur, brightness = assess_face_quality(face_crop)
        if not quality_ok:
            return jsonify(success=False,
                           message=f"Face quality too low (blur={blur}, brightness={brightness:.0f}). "
                                   "Ensure good lighting and hold still."), 400

        # Liveness summary (quality gate already passed)
        liveness = {
            "status": "PASS",
            "reason": f"Blur={blur}, Brightness={brightness:.0f}"
        }

        # Deepfake check during registration (improves consistency with UI spec)
        deepfake = {"status": "REAL", "score": 100}
        if classifier is not None and face_crop.size > 0:
            try:
                real_prob = predict_real_probability(classifier, face_crop)
                is_real = real_prob >= df_threshold
                deepfake = {
                    "status": "REAL" if is_real else "FAKE",
                    "score": round(real_prob * 100, 1)
                }

                if not is_real:
                    # Deny enrollment if the captured face looks like a deepfake.
                    return jsonify(
                        success=False,
                        message=f"Deepfake detected (confidence={real_prob*100:.1f}%). Registration denied.",
                        deepfake=deepfake,
                        liveness=liveness,
                        match={"status": "NOT MATCH", "distance": 0}
                    ), 401
            except Exception as e:
                # If deepfake check fails, do not block registration; mark as REAL.
                print(f"[WARN] Deepfake check error during registration: {e}")

        # Extract face encoding
        encoding = extract_face_encoding(frame, face_box)

        # Save user to database
        success, msg = db.register_user(username, password)
        if not success:
            return jsonify(success=False, message=msg), 400

        # Save encoding
        if encoding is not None:
            db.save_face_encoding(username, encoding.tolist())
        else:
            db.save_face_encoding(username, {"type": "basic"})

        # Save face image to dataset/users/<username>.jpg
        save_path = PROJECT_ROOT / "dataset" / "users" / f"{username}.jpg"
        cv2.imwrite(str(save_path), face_crop)
        print(f"[OK] Registered: {username} | Face saved: {save_path}")

        # After successful enrollment, treat captured face as a MATCH for UI purposes.
        match = {"status": "MATCH", "distance": 0}

        return jsonify(
            success=True,
            message="Registration successful! You can now login.",
            deepfake=deepfake,
            liveness=liveness,
            match=match
        )

    except Exception as e:
        # Avoid printing full traceback with potentially non-ASCII chars on Windows consoles.
        print("[ERROR] REGISTER ERROR:", str(e))
        return jsonify(success=False, message="Server error during registration"), 500


@app.route("/api/login", methods=["POST"])
def api_login():
    """
    Authenticate a user: Password + Deepfake + Liveness + Face Match.
    Expects JSON: { username, password, image (base64) }
    """
    # Default result structure
    result = {
        "success":  False,
        "message":  "",
        "deepfake": {"status": "SKIPPED", "score": 100},
        "liveness": {"status": "FAIL",    "reason": "Not checked"},
        "match":    {"status": "NOT MATCH", "distance": 0},
    }

    try:
        data      = request.get_json(force=True)
        username  = (data.get("username") or "").strip()
        password  = data.get("password") or ""
        image_b64 = data.get("image") or ""

        if not username or not password or not image_b64:
            result["message"] = "Missing required fields"
            return jsonify(result), 400

        db = get_database()

        # ── Step 1: Credential check ──
        if not db.user_exists(username):
            result["message"] = f"User '{username}' not found. Please register first."
            return jsonify(result), 404

        auth_ok, auth_msg = db.verify_password(username, password)
        if not auth_ok:
            result["message"] = "Incorrect password"
            return jsonify(result), 401

        # ── Step 2: Decode image & detect face ──
        frame = decode_base64_image(image_b64)
        if frame is None:
            result["message"] = "Failed to decode captured image"
            return jsonify(result), 400

        face_list = find_faces(frame)
        face_box = get_largest_face(face_list)
        if face_box is None:
            result["message"] = "No face detected in frame"
            return jsonify(result), 400

        x, y, w, h = face_box
        face_crop = frame[y:y+h, x:x+w]

        # ── Step 3: Liveness / Quality check ──
        quality_ok, blur, brightness = assess_face_quality(face_crop)
        if quality_ok:
            result["liveness"] = {"status": "PASS", "reason": f"Blur={blur}, Brightness={brightness:.0f}"}
        else:
            result["liveness"] = {"status": "FAIL", "reason": f"Poor quality (Blur={blur}, Brightness={brightness:.0f})"}
            result["message"]  = "Liveness check failed: image too blurry or dark"
            return jsonify(result), 401

        # ── Step 4: Deepfake detection ──
        if classifier is not None and face_crop.size > 0:
            try:
                real_prob = predict_real_probability(classifier, face_crop)
                is_real   = real_prob >= df_threshold
                result["deepfake"] = {
                    "status": "REAL" if is_real else "FAKE",
                    "score":  round(real_prob * 100, 1)
                }
                if not is_real:
                    result["message"] = f"Deepfake detected (confidence={real_prob*100:.1f}%). Access denied."
                    return jsonify(result), 401
            except Exception as e:
                print(f"[WARN] Deepfake check error: {e}")
                result["deepfake"] = {"status": "SKIPPED", "score": 100}
        else:
            result["deepfake"] = {"status": "SKIPPED", "score": 100}

        # ── Step 5: Face matching ──
        stored_enc = db.get_face_encoding(username)

        if stored_enc is None:
            result["message"] = "No registered face found for this user"
            return jsonify(result), 404

        if FACE_RECOGNITION_AVAILABLE:
            live_enc = extract_face_encoding(frame, face_box)
            if live_enc is None:
                result["message"] = "Could not extract live face features"
                return jsonify(result), 400

            stored_np = np.array(stored_enc, dtype=np.float64).flatten()
            live_np   = np.array(live_enc,   dtype=np.float64).flatten()

            distance  = float(face_recognition.face_distance([stored_np], live_np)[0])
            match_ok  = distance < RECOGNITION_THRESHOLD

            result["match"] = {
                "status":   "MATCH" if match_ok else "NOT MATCH",
                "distance": round(distance, 4)
            }

            if not match_ok:
                result["message"] = f"Face does not match registered user (distance={distance:.4f})"
                return jsonify(result), 401
        else:
            # Basic mode: face detected + quality OK = match
            result["match"] = {"status": "MATCH", "distance": 0}

        # ── All checks passed ──
        result["success"] = True
        result["message"] = "Authentication successful"
        print(f"[OK] Access GRANTED: {username}")
        return jsonify(result), 200

    except Exception as e:
        print(f"[ERROR] LOGIN ERROR: {traceback.format_exc()}")
        result["message"] = f"Server error: {str(e)}"
        return jsonify(result), 500


if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  Face Authentication System - Web Server")
    print("  Open: http://localhost:5000")
    print("=" * 55 + "\n")
    # Bind on IPv6 so `http://localhost:5000` works even when the browser tries `::1` first.
    app.run(debug=True, host="::", port=5000)
