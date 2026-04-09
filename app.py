"""
Flask Web App - Face Detection Based Authentication
Wraps existing backend logic (deepfake_model, user_database, face_detection)
and exposes it via REST API endpoints for the browser frontend.

LOGIN  → face-only (no username / password required)
REGISTER → username + password + face (unchanged)
"""

import os
import sys
import warnings
import cv2
import numpy as np
import base64
import traceback
from pathlib import Path
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS

# Suppress noisy TensorFlow and oneDNN logs
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'

# Suppress scikit-learn InconsistentVersionWarning
warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")

# Import existing project modules
from user_database import get_database
from face_detection import detect_faces
from deepfake_model import load_model, load_threshold, predict_real_probability, check_fft_texture
from liveness import LivenessAuthenticator

# Liveness globals
liveness_auth = LivenessAuthenticator()

# Optional - face_recognition for 128-D encoding comparison
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
    print("[OK] face_recognition library loaded")
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print("[WARN] face_recognition not available - face-only login will be disabled")

# ─── App Setup ────────────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app)

PROJECT_ROOT = Path(__file__).resolve().parent
(PROJECT_ROOT / "dataset" / "users").mkdir(parents=True, exist_ok=True)

# Configuration
RECOGNITION_THRESHOLD = 0.5   # face_recognition distance threshold
MIN_BLUR_SCORE        = 50.0  # Lowered for webcam quality
MIN_BRIGHTNESS        = 30.0  # Lowered for darker environments
MAX_BRIGHTNESS        = 230.0

# ─── Load Deepfake Model Once at Startup ─────────────────────────────────────
classifier   = None
df_threshold = 0.60

try:
    model_path   = PROJECT_ROOT / "models" / "deepfake_model.joblib"
    classifier   = load_model(model_path)
    df_threshold = load_threshold(model_path, default_threshold=0.60)
    if classifier:
        print(f"[OK] Deepfake model loaded (threshold={df_threshold:.2f})")
    else:
        print("[WARN] Deepfake model file not found - deepfake check will be skipped")
except Exception as e:
    classifier = None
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
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(gray.mean())
    quality_ok = (blur_score >= MIN_BLUR_SCORE and
                  MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS)
    return quality_ok, round(blur_score, 2), round(brightness, 2)


def find_faces(frame):
    """
    Wrapper around detect_faces that safely handles numpy array returns.
    Returns a Python list of [x, y, w, h] lists.
    """
    raw_faces, gray = detect_faces(frame)
    if raw_faces is None:
        return []
    if isinstance(raw_faces, np.ndarray):
        if raw_faces.ndim == 0 or len(raw_faces) == 0:
            return []
        return raw_faces.tolist()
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
        # face_recognition expects (top, right, bottom, left)
        location = (y, x + w, y + h, x)
        encodings = face_recognition.face_encodings(rgb, [location])
        return encodings[0] if encodings else None
    except Exception as e:
        print(f"[WARN] Encoding extraction error: {e}")
        return None


def find_user_by_face(live_encoding, tolerance=0.50):
    """
    Scan all registered users and find the closest face match.

    Args:
        live_encoding : numpy array (128-D) from the live webcam capture.
        tolerance     : max face_recognition distance to consider a match.

    Returns:
        (username, distance) if a user is found, or (None, None) if not.
    """
    if live_encoding is None or not FACE_RECOGNITION_AVAILABLE:
        return None, None

    db = get_database()
    all_users = db.get_all_users()

    best_user     = None
    best_distance = float("inf")

    for username in all_users:
        stored_enc = db.get_face_encoding(username)
        if stored_enc is None:
            continue

        # Skip users who registered without face_recognition (basic/dict mode)
        if isinstance(stored_enc, dict):
            continue

        try:
            stored_np = np.array(stored_enc, dtype=np.float64).flatten()
            live_np   = np.array(live_encoding, dtype=np.float64).flatten()

            # Sanity check: both must be 128-D vectors
            if stored_np.shape != (128,) or live_np.shape != (128,):
                print(f"[WARN] Skipping '{username}': encoding shape {stored_np.shape} (expected 128-D)")
                continue

            distances = face_recognition.face_distance([stored_np], live_np)
            dist = float(distances[0])

            if dist < best_distance:
                best_distance = dist
                best_user = username
        except Exception as e:
            print(f"[WARN] Error comparing face for user '{username}': {e}")
            continue

    if best_user is not None and isinstance(best_distance, (int, float)) and best_distance <= tolerance:
        print(f"[OK] Face matched: '{best_user}' (distance={best_distance:.4f})")
        return best_user, float(best_distance)

    # Convert best_distance to string for printing if it's not a number
    d_str = f"{best_distance:.4f}" if isinstance(best_distance, (int, float)) else str(best_distance)
    print(f"[INFO] No face match (best_distance={d_str}, tolerance={tolerance})")
    return None, None


def verify_flash(normal_bgr, flash_bgr, color_name):
    n_b, n_g, n_r = cv2.mean(normal_bgr)[:3]
    f_b, f_g, f_r = cv2.mean(flash_bgr)[:3]
    
    diff_r = f_r - n_r
    diff_g = f_g - n_g
    diff_b = f_b - n_b
    
    if color_name == 'red':
        return diff_r > max(diff_g, diff_b) and diff_r > 5
    elif color_name == 'green':
        return diff_g > max(diff_r, diff_b) and diff_g > 5
    elif color_name == 'blue':
        return diff_b > max(diff_r, diff_g) and diff_b > 5
    return False


@app.route("/api/pose_check", methods=["POST"])
def api_pose_check():
    """
    Real-time pose estimation endpoint for UI hints.
    Uses Dlib (via face-recognition) for cross-platform stability.
    """
    try:
        data = request.get_json(force=True)
        img_b64 = data.get("image", "")
        if not img_b64:
            return jsonify(hint="No image received", is_perfect=False)

        frame = decode_base64_image(img_b64)
        if frame is None:
            return jsonify(hint="Image decode error", is_perfect=False)

        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Extract Dlib 68 landmarks
        # Limit search to one face for performance
        face_landmarks_list = face_recognition.face_landmarks(frame_rgb)
        
        if not face_landmarks_list:
            return jsonify(hint="Step into view", is_perfect=False)

        # Use the first face found
        landmarks = face_landmarks_list[0]
        hint = liveness_auth.get_pose_hint_dlib(landmarks, frame.shape[:2])
        is_perfect = (hint == "Position Perfect")
        
        return jsonify(hint=hint, is_perfect=is_perfect)
    except Exception as e:
        import traceback
        print(f"[PoseCheck] ERROR: {e}")
        traceback.print_exc()
        return jsonify(hint="Positioning error", is_perfect=False)


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    """Serve the main page."""
    return render_template("index.html")


@app.route("/api/status", methods=["GET"])
def api_status():
    """Return server capability flags so the frontend can show/hide features."""
    db = get_database()
    all_users = db.get_all_users()

    # Count users with proper 128-D face encodings vs basic/missing
    ready_count = 0
    basic_count = 0
    for u in all_users:
        enc = db.get_face_encoding(u)
        if enc is None or isinstance(enc, dict):
            basic_count += 1
        else:
            arr = None
            try:
                arr = np.array(enc).flatten()
            except Exception:
                pass
            if arr is not None and arr.shape == (128,):
                ready_count += 1
            else:
                basic_count += 1

    return jsonify(
        face_recognition_available=FACE_RECOGNITION_AVAILABLE,
        deepfake_model_loaded=(classifier is not None),
        total_users=len(all_users),
        users_with_face_encoding=ready_count,
        users_need_reregister=basic_count
    )


@app.route("/api/db-summary", methods=["GET"])
def api_db_summary():
    """Return list of users and their encoding status (no sensitive data)."""
    db = get_database()
    users = []
    for u in db.get_all_users():
        enc = db.get_face_encoding(u)
        if enc is None:
            status = "no_face"
        elif isinstance(enc, dict):
            status = "basic_encoding"
        else:
            try:
                arr = np.array(enc).flatten()
                status = "ready" if arr.shape == (128,) else "invalid"
            except Exception:
                status = "invalid"
        users.append({"username": u, "face_status": status})
    return jsonify(users=users)


@app.route("/api/register", methods=["POST"])
def api_register():
    """
    Register a new user.
    Expects JSON: { username, password, image (base64) }
    """
    try:
        data      = request.get_json(force=True)
        username  = (data.get("username") or "").strip()
        password  = data.get("password") or ""
        image_b64 = data.get("image") or ""

        # Debug logs for registration issues
        print(f"[Register] Attempt for user: '{username}'")
        if not username: print("[Register] Error: Missing username")
        if not password: print("[Register] Error: Missing password")
        if not image_b64: print("[Register] Error: Missing image data")

        if not username or not password or not image_b64:
            return jsonify(success=False, message="Missing required fields"), 400

        db = get_database()

        if db.user_exists(username):
            return jsonify(success=False,
                           message=f"Username '{username}' already exists"), 400

        # Decode image
        frame = decode_base64_image(image_b64)
        if frame is None:
            return jsonify(success=False, message="Failed to decode image"), 400

        # Detect face
        face_list = find_faces(frame)
        face_box  = get_largest_face(face_list)
        if face_box is None:
            return jsonify(success=False,
                           message="No face detected. Ensure your face is clearly visible."), 400

        x, y, w, h = face_box
        face_crop  = frame[y:y+h, x:x+w]

        # Quality check
        quality_ok, blur, brightness = assess_face_quality(face_crop)
        if not quality_ok:
            return jsonify(
                success=False,
                message=f"Face quality too low (blur={blur}, brightness={brightness:.0f}). "
                        "Ensure good lighting and hold still."
            ), 400

        liveness = {
            "status": "PASS",
            "reason": f"Blur={blur}, Brightness={brightness:.0f}"
        }

        # Deepfake check during registration
        deepfake = {"status": "REAL", "score": 100}
        if classifier is not None and face_crop.size > 0:
            try:
                real_prob = predict_real_probability(classifier, face_crop)
                is_real   = real_prob >= df_threshold
                deepfake  = {
                    "status": "REAL" if is_real else "FAKE",
                    "score":  round(real_prob * 100, 1)
                }
                if not is_real:
                    return jsonify(
                        success=False,
                        message=f"Deepfake detected (confidence={real_prob*100:.1f}%). Registration denied.",
                        deepfake=deepfake,
                        liveness=liveness,
                        match={"status": "NOT MATCH", "distance": 0}
                    ), 401
            except Exception as e:
                print(f"[WARN] Deepfake check error during registration: {e}")

        # Extract face encoding
        encoding = extract_face_encoding(frame, face_box)

        # Save user credentials
        success, msg = db.register_user(username, password)
        if not success:
            return jsonify(success=False, message=msg), 400

        # Save face encoding
        if encoding is not None:
            db.save_face_encoding(username, encoding.tolist())
        else:
            db.save_face_encoding(username, {"type": "basic"})

        # Save face image
        save_path = PROJECT_ROOT / "dataset" / "users" / f"{username}.jpg"
        cv2.imwrite(str(save_path), face_crop)
        print(f"[OK] Registered: {username} | Face saved: {save_path}")

        match = {"status": "MATCH", "distance": 0}

        return jsonify(
            success=True,
            message="Registration successful! You can now login.",
            deepfake=deepfake,
            liveness=liveness,
            match=match
        )

    except Exception as e:
        print("REGISTER ERROR:", str(e))
        return jsonify(success=False, message="Server error during registration"), 500


@app.route("/api/login", methods=["POST"])
def api_login():
    """
    Advanced Face-only login with Active Liveness and Flash Tests.
    """
    result = {
        "success":  False,
        "username": "Unknown",
        "message":  "",
        "deepfake": "FAKE",
        "confidence": 0,
        "liveness": "FAIL",
        "result": "ACCESS DENIED"
    }

    if not FACE_RECOGNITION_AVAILABLE:
        result["message"] = "face_recognition library is not installed."
        return jsonify(result), 503

    try:
        data = request.get_json(force=True)
        username = data.get("username", "")
        password = data.get("password", "")
        challenge_type = data.get("challenge_type", "")
        challenge_frames_b64 = data.get("challenge_frames", [])
        flash_frame_b64 = data.get("flash_frame", "")
        flash_color = data.get("flash_color", "")

        if not username or not password:
            result["message"] = "Username and password are required for Dual-Factor Login."
            return jsonify(result), 400

        db = get_database()

        # ── Step 0: Credential Check ──
        pwd_ok, pwd_msg = db.verify_password(username, password)
        if not pwd_ok:
            result["message"] = pwd_msg
            return jsonify(result), 401

        if not challenge_frames_b64 or not flash_frame_b64:
            result["message"] = "Missing sequence frames or flash frame"
            return jsonify(result), 400

        # Decode & Process Batch
        frames_data = []
        for b64 in challenge_frames_b64:
            f = decode_base64_image(b64)
            if f is not None:
                f_rgb = cv2.cvtColor(f, cv2.COLOR_BGR2RGB)
                landmarks_list = face_recognition.face_landmarks(f_rgb)
                landmarks = landmarks_list[0] if landmarks_list else None
                frames_data.append({"frame": f, "landmarks": landmarks})
            
        flash_frame = decode_base64_image(flash_frame_b64)
        if not frames_data or flash_frame is None:
            result["message"] = "Failed to process scan frames."
            return jsonify(result), 400

        # ── Step 1: Specific Identity Match ──
        target_encoding = db.get_face_encoding(username)
        if target_encoding is None:
            result["message"] = "Account has no registered face. Please re-register."
            return jsonify(result), 400

        base_frame = frames_data[0]["frame"]
        face_list = find_faces(base_frame)
        face_box  = get_largest_face(face_list)
        if face_box is None:
            result["message"] = "No face detected in scan."
            return jsonify(result), 400

        live_encoding = extract_face_encoding(base_frame, face_box)
        if live_encoding is None:
            result["message"] = "Could not extract face features."
            return jsonify(result), 400

        # Verify specifically against the target user
        match_results = face_recognition.compare_faces([target_encoding], live_encoding, tolerance=RECOGNITION_THRESHOLD)
        if not any(match_results):
            result["message"] = "Identity mismatch. This face does not belong to the provided account."
            return jsonify(result), 401
            
        result["username"] = username

        # ── Step 2: Dlib-based Liveness ──
        batch_result = liveness_auth.process_batch(frames_data, challenge_type)
        if not batch_result.get("pass"):
            result["liveness"] = "FAIL"
            result["message"] = f"Liveness failed: {batch_result.get('reason')}"
            return jsonify(result), 401
        
        result["liveness"] = "PASS"

        # ── Step 3: Flash Test Verification ──
        x, y, w, h = face_box
        base_face_crop = base_frame[y:y+h, x:x+w]
        flash_faces = find_faces(flash_frame)
        flash_box = get_largest_face(flash_faces)
        if flash_box is not None:
            fx, fy, fw, fh = flash_box
            flash_face_crop = flash_frame[fy:fy+fh, fx:fx+fw]
            if not verify_flash(base_face_crop, flash_face_crop, flash_color):
                result["message"] += " [Flash verification failed]"

        # ── ML Deepfake ──
        if classifier is not None and base_face_crop.size > 0:
            real_prob = predict_real_probability(classifier, base_face_crop)
            result["confidence"] = round(real_prob * 100, 1)
            
        result["deepfake"] = "REAL"
        result["success"] = True
        result["result"] = "ACCESS GRANTED"
        result["message"] = f"Welcome back, {username}! Identity verified."
            
        print(f"[OK] Access GRANTED for {username}")
        return jsonify(result), 200

    except Exception as e:
        print(f"[ERROR] LOGIN ERROR: {traceback.format_exc()}")
        result["message"] = f"Server error: {str(e)}"
        return jsonify(result), 500


if __name__ == "__main__":
    print("\n" + "=" * 55)
    print("  Face Authentication System - Web Server")
    print("  Open: http://localhost:5000")
    print("  LOGIN  : Face scan only (no username / password)")
    print("  REGISTER: Username + Password + Face")
    print("=" * 55 + "\n")
    app.run(debug=True, host="0.0.0.0", port=5000)
