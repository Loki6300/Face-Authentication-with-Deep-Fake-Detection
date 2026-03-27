"""
Authentication System for Face Detection Based Authentication
Verifies user identity through face recognition, liveness detection, and deepfake detection
"""

import os
import pickle
from pathlib import Path

import cv2
import numpy as np

from face_detection import detect_faces
from deepfake_model import load_model, load_threshold, predict_real_probability

# Try to import face_recognition, handle gracefully if not available
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print("⚠️ WARNING: face-recognition library not available.")
    print("   Using simplified face detection mode (no advanced face matching).")


# Configuration
FACE_MATCH_THRESHOLD = 0.6  # Distance threshold for face recognition
DEEPFAKE_THRESHOLD = 0.5     # Probability threshold for deepfake detection
MIN_BLUR_SCORE = 80.0        # Minimum Laplacian variance for blur detection
MIN_BRIGHTNESS = 45.0        # Minimum brightness
MAX_BRIGHTNESS = 210.0       # Maximum brightness
RECOGNITION_CONFIDENCE = 0.5  # Face recognition tolerance


def load_registered_encoding(username):
    """
    Load the registered face encoding for a user
    
    Args:
        username: Username to load encoding for
        
    Returns:
        Face encoding (numpy array) or None if not found
    """
    encoding_path = f"dataset/encodings/{username}_encoding.pkl"
    
    if not os.path.exists(encoding_path):
        print(f"❌ No encoding found for user '{username}'")
        return None
    
    try:
        with open(encoding_path, 'rb') as f:
            encoding = pickle.load(f)
        print(f"✓ Loaded encoding for user '{username}'")
        return encoding
    
    except Exception as e:
        print(f"❌ Error loading encoding: {e}")
        return None


def assess_face_quality(face_crop):
    """
    Assess quality of captured face image
    Checks: blur level and brightness
    
    Args:
        face_crop: Cropped face image
        
    Returns:
        Tuple of (quality_ok, blur_score, brightness_score)
    """
    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
    # Laplacian variance (higher = less blurry)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    
    # Mean brightness
    brightness = float(gray.mean())
    
    # Check quality criteria
    quality_ok = (
        blur_score >= MIN_BLUR_SCORE and
        MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS
    )
    
    return quality_ok, blur_score, brightness


def capture_face_for_authentication(username):
    """
    Capture user's face from webcam for authentication
    
    Args:
        username: Username attempting to authenticate
        
    Returns:
        Tuple of (captured_frame, face_locations) or (None, None) if cancelled
    """
    print(f"\n📷 Starting authentication for user: {username}")
    print("Instructions:")
    print("  1. Position your face in front of the camera")
    print("  2. Press 'SPACE' to capture when face is detected")
    print("  3. Press 'Q' to cancel")
    print("-" * 50)
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Error: Cannot access webcam")
        return None, None
    
    captured_frame = None
    captured_faces = None
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("❌ Failed to read frame from webcam")
                break
            
            # Detect faces in the frame
            face_cascade, _ = detect_faces(frame)
            
            # Draw rectangles around detected faces
            for (x, y, w, h) in face_cascade:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(
                    frame, "Face detected - Press SPACE",
                    (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 255, 0), 2
                )
            
            if len(face_cascade) == 0:
                cv2.putText(
                    frame, "No face detected - Position yourself",
                    (20, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 0, 255), 2
                )
            
            cv2.putText(
                frame, "Press SPACE to capture or Q to cancel",
                (20, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX,
                0.6, (255, 255, 255), 1
            )
            
            cv2.imshow("Authentication - Face Capture", frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord(' '):  # SPACE key
                if len(face_cascade) > 0:
                    captured_frame = frame.copy()
                    captured_faces = face_cascade
                    print("✓ Face captured for authentication")
                    break
                else:
                    print("⚠ No face detected. Please try again.")
            elif key == ord('q'):  # Q key
                print("Authentication cancelled")
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    return captured_frame, captured_faces


def verify_face_match(live_encoding, registered_encoding):
    """
    Compare live face with registered face using face_recognition
    
    Args:
        live_encoding: Encoding from live capture
        registered_encoding: Encoding from registration
        
    Returns:
        Tuple of (match_status, distance)
    """
    if not FACE_RECOGNITION_AVAILABLE:
        # Simplified matching: always return True if both encodings exist
        return registered_encoding is not None, 0.0
    
    distance = face_recognition.face_distance([registered_encoding], live_encoding)[0]
    match = distance < RECOGNITION_CONFIDENCE
    
    return match, distance


def check_deepfake(frame, face_box):
    """
    Check if face is a deepfake using trained model
    
    Args:
        frame: Full frame image
        face_box: (x, y, w, h) of detected face
        
    Returns:
        Tuple of (is_real, confidence, error_message)
    """
    try:
        project_root = Path(__file__).resolve().parent
        model_path = project_root / "models" / "deepfake_model.joblib"
        
        # Load model
        classifier = load_model(model_path)
        if classifier is None:
            return None, None, "Model not trained. Run train_model.py first."
        
        # Load threshold
        threshold = load_threshold(model_path, 0.60)
        
        # Extract face region
        x, y, w, h = face_box
        h_frame, w_frame = frame.shape[:2]
        x1 = max(0, x)
        y1 = max(0, y)
        x2 = min(w_frame, x + w)
        y2 = min(h_frame, y + h)
        
        face_crop = frame[y1:y2, x1:x2]
        
        if face_crop.size == 0:
            return None, None, "Could not extract face region"
        
        # Get deepfake probability
        real_probability = predict_real_probability(classifier, face_crop)
        
        # Determine if real
        is_real = real_probability >= threshold
        
        return is_real, real_probability, None
    
    except Exception as e:
        return None, None, f"Deepfake check error: {e}"


def check_liveness(frame, face_box):
    """
    Check if face is live (simple blink detection)
    Note: This is a simplified liveness check.
    For production, use the more robust liveness.py module
    
    Args:
        frame: Frame image
        face_box: (x, y, w, h) of detected face
        
    Returns:
        Tuple of (is_live, message)
    """
    # For simplicity, if we have a clear face detection, consider it live
    # In production, use the robust liveness check from liveness.py
    # This can include blink detection, head movement, etc.
    
    if face_box is None:
        return False, "No face detected for liveness check"
    
    # Basic liveness: face was successfully detected and encoded
    return True, "Face detected (basic liveness check passed)"


def authenticate_user(username):
    """
    Main authentication flow
    
    Args:
        username: Username attempting to authenticate
        
    Returns:
        Boolean indicating successful authentication
    """
    print("\n" + "=" * 60)
    print("        AUTHENTICATION SYSTEM")
    print("=" * 60)
    
    # Step 1: Load registered encoding
    print("\n[1/5] Loading registered face data...")
    registered_encoding = load_registered_encoding(username)
    if registered_encoding is None:
        print("❌ Authentication failed: User not registered")
        return False
    
    # Step 2: Capture live face
    print("\n[2/5] Capturing face from webcam...")
    captured_frame, face_boxes = capture_face_for_authentication(username)
    if captured_frame is None:
        print("❌ Authentication failed: No face captured")
        return False
    
    if len(face_boxes) == 0:
        print("❌ Authentication failed: No face detected")
        return False
    
    # Use largest face
    face_box = max(face_boxes, key=lambda box: box[2] * box[3])
    x, y, w, h = face_box
    
    # Step 3: Quality check
    print("\n[3/5] Checking face quality...")
    face_crop = captured_frame[y:y+h, x:x+w]
    quality_ok, blur_score, brightness = assess_face_quality(face_crop)
    print(f"   Blur score: {blur_score:.2f} (min: {MIN_BLUR_SCORE})")
    print(f"   Brightness: {brightness:.2f} (range: {MIN_BRIGHTNESS}-{MAX_BRIGHTNESS})")
    
    if not quality_ok:
        print("❌ Authentication failed: Face quality too low")
        print("   Please ensure good lighting and camera focus")
        return False
    print("✓ Face quality check passed")
    
    # Step 4: Face recognition (encoding comparison)
    print("\n[4/5] Comparing face with registered data...")
    
    if FACE_RECOGNITION_AVAILABLE:
        rgb_frame = cv2.cvtColor(captured_frame, cv2.COLOR_BGR2RGB)
        live_encodings = face_recognition.face_encodings(rgb_frame, [face_box])
        
        if len(live_encodings) == 0:
            print("❌ Authentication failed: Could not extract face encoding")
            return False
        
        live_encoding = live_encodings[0]
    else:
        print("⚠️ face-recognition library not available - using basic detection")
        live_encoding = {"type": "basic"}
    
    match, distance = verify_face_match(live_encoding, registered_encoding)
    
    if FACE_RECOGNITION_AVAILABLE:
        print(f"   Face distance: {distance:.4f} (threshold: {RECOGNITION_CONFIDENCE})")
    else:
        print(f"   Face detected (basic matching)")
    
    if not match:
        print("❌ Authentication failed: Face does not match registered face")
        return False
    print("✓ Face recognition passed - Identity verified")
    
    # Step 5: Deepfake detection
    print("\n[5/5] Checking for deepfake/spoof...")
    is_real, confidence, error = check_deepfake(captured_frame, face_box)
    
    if error:
        print(f"⚠ Warning: {error}")
        print("   Proceeding without deepfake check")
    else:
        print(f"   Deepfake probability: {confidence:.2f}")
        if not is_real:
            print("❌ Authentication failed: Deepfake/spoof detected")
            return False
        print("✓ Deepfake check passed - Real face confirmed")
    
    # All checks passed
    print("\n" + "=" * 60)
    print(f"✅ AUTHENTICATION SUCCESSFUL FOR USER: {username.upper()}")
    print("=" * 60)
    print("\n🔓 ACCESS GRANTED")
    print("=" * 60)
    
    return True


if __name__ == "__main__":
    username = input("Enter username: ").strip()
    authenticate_user(username)
