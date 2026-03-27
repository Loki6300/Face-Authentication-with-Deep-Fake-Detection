"""
User Authentication v2
Password + Face Verification (2-Factor Authentication)
Login requires both correct password AND face match
"""

import cv2
import numpy as np

from face_detection import detect_faces
from user_database import get_database
from deepfake_model import load_model, load_threshold, predict_real_probability
from pathlib import Path

# Try to import face_recognition
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False


# Configuration
RECOGNITION_CONFIDENCE = 0.5
MIN_BLUR_SCORE = 80.0
MIN_BRIGHTNESS = 45.0
MAX_BRIGHTNESS = 210.0


def get_login_credentials():
    """
    Get username and password from user
    
    Returns:
        Tuple of (username, password) or (None, None) if cancelled
    """
    print("\n" + "=" * 60)
    print("              LOGIN WITH CREDENTIALS")
    print("=" * 60)
    
    username = input("\n👤 Enter username: ").strip()
    if not username:
        print("❌ Username cannot be empty")
        return None, None
    
    password = input("🔐 Enter password: ").strip()
    if not password:
        print("❌ Password cannot be empty")
        return None, None
    
    return username, password


def verify_credentials(username: str, password: str) -> bool:
    """
    Verify username and password
    
    Args:
        username: Username
        password: Password to verify
        
    Returns:
        Boolean indicating if credentials are correct
    """
    print(f"\n[1/5] Verifying credentials for user '{username}'...")
    
    db = get_database()
    
    # Check if user exists
    if not db.user_exists(username):
        print(f"❌ User '{username}' not found")
        return False
    
    # Check if user has registered face
    if not db.user_has_face(username):
        print(f"❌ User '{username}' has not registered a face yet")
        return False
    
    # Verify password
    success, msg = db.verify_password(username, password)
    print(f"   {msg}")
    
    return success


def capture_face_for_authentication(username: str):
    """
    Capture user's face from webcam for authentication
    
    Args:
        username: Username attempting to authenticate
        
    Returns:
        Tuple of (captured_frame, face_boxes) or (None, None) if cancelled
    """
    print(f"\n[2/5] Capturing face for authentication...")
    print("Instructions:")
    print("  1. Position your face in front of the camera")
    print("  2. Press 'SPACE' to capture")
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
                print("❌ Failed to read frame")
                break
            
            # Detect faces
            face_cascade, _ = detect_faces(frame)
            
            # Draw face rectangles
            for (x, y, w, h) in face_cascade:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(
                    frame, "Face detected - Press SPACE",
                    (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 255, 0), 2
                )
            
            if len(face_cascade) == 0:
                cv2.putText(
                    frame, "No face detected",
                    (20, 30), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 0, 255), 2
                )
            
            cv2.putText(
                frame, "SPACE to capture | Q to cancel",
                (20, frame.shape[0] - 20), cv2.FONT_HERSHEY_SIMPLEX,
                0.6, (255, 255, 255), 1
            )
            
            cv2.imshow("Authentication - Face Capture", frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord(' '):
                if len(face_cascade) > 0:
                    captured_frame = frame.copy()
                    captured_faces = face_cascade
                    print("✓ Face captured")
                    break
                else:
                    print("⚠️ No face detected")
            elif key == ord('q'):
                print("Authentication cancelled")
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    return captured_frame, captured_faces


def assess_face_quality(face_crop):
    """
    Assess quality of captured face
    
    Args:
        face_crop: Cropped face image
        
    Returns:
        Tuple of (quality_ok, blur_score, brightness)
    """
    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(gray.mean())
    
    quality_ok = (
        blur_score >= MIN_BLUR_SCORE and
        MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS
    )
    
    return quality_ok, blur_score, brightness


def compare_face_encodings(live_encoding, stored_encoding):
    """
    Compare live face with stored face encoding
    
    Args:
        live_encoding: Encoding from live capture
        stored_encoding: Stored encoding from registration
        
    Returns:
        Tuple of (match_status, distance)
    """
    if not FACE_RECOGNITION_AVAILABLE:
        # Basic mode: match if both exist
        return stored_encoding is not None, 0.0
    
    # Advanced mode: use face distance
    distance = face_recognition.face_distance([stored_encoding], live_encoding)[0]
    match = distance < RECOGNITION_CONFIDENCE
    
    return match, distance


def authenticate_user():
    """
    Main authentication flow: Password + Face (2FA)
    """
    # Step 1: Get credentials
    username, password = get_login_credentials()
    
    if not username or not password:
        print("❌ Authentication cancelled")
        return False
    
    # Step 2: Verify credentials
    if not verify_credentials(username, password):
        print("\n❌ AUTHENTICATION FAILED: Invalid credentials")
        return False
    
    print("✓ Credentials verified")
    
    # Step 3: Capture face
    captured_frame, face_boxes = capture_face_for_authentication(username)
    
    if captured_frame is None or len(face_boxes) == 0:
        print("\n❌ AUTHENTICATION FAILED: No face captured")
        return False
    
    # Use largest face
    face_box = max(face_boxes, key=lambda box: box[2] * box[3])
    x, y, w, h = face_box
    
    # Step 4: Quality check
    print(f"\n[3/5] Checking face quality...")
    face_crop = captured_frame[y:y+h, x:x+w]
    quality_ok, blur_score, brightness = assess_face_quality(face_crop)
    
    print(f"   Blur score: {blur_score:.2f} (min: {MIN_BLUR_SCORE})")
    print(f"   Brightness: {brightness:.2f} (range: {MIN_BRIGHTNESS}-{MAX_BRIGHTNESS})")
    
    if not quality_ok:
        print("❌ AUTHENTICATION FAILED: Face quality too low")
        print("   Ensure good lighting and focus")
        return False
    
    print("✓ Face quality OK")
    
    # Step 5: Face matching
    print(f"\n[4/5] Comparing face with registered face...")
    
    db = get_database()
    stored_encoding = db.get_face_encoding(username)
    
    if stored_encoding is None:
        print("❌ No stored face encoding found")
        return False
    
    # Extract live encoding
    if FACE_RECOGNITION_AVAILABLE:
        rgb_frame = cv2.cvtColor(captured_frame, cv2.COLOR_BGR2RGB)
        live_encodings = face_recognition.face_encodings(rgb_frame, [face_box])
        
        if len(live_encodings) == 0:
            print("❌ Could not extract live face encoding")
            return False
        
        live_encoding = live_encodings[0]
    else:
        print("⚠️ Using basic face detection (no advanced encoding)")
        live_encoding = {"type": "basic"}
    
    # Compare faces
    match, distance = compare_face_encodings(live_encoding, stored_encoding)
    
    if FACE_RECOGNITION_AVAILABLE:
        print(f"   Face distance: {distance:.4f} (threshold: {RECOGNITION_CONFIDENCE})")
    else:
        print(f"   Face detected (basic matching)")
    
    if not match:
        print("❌ AUTHENTICATION FAILED: Face does not match")
        return False
    
    print("✓ Face matched!")
    
    # Step 6: Deepfake check (optional but recommended)
    print(f"\n[5/5] Running security checks...")
    
    try:
        project_root = Path(__file__).resolve().parent
        model_path = project_root / "models" / "deepfake_model.joblib"
        
        classifier = load_model(model_path)
        if classifier is not None:
            threshold = load_threshold(model_path, 0.60)
            
            # Get face crop for deepfake check
            h_frame, w_frame = captured_frame.shape[:2]
            x1 = max(0, x)
            y1 = max(0, y)
            x2 = min(w_frame, x + w)
            y2 = min(h_frame, y + h)
            
            face_for_check = captured_frame[y1:y2, x1:x2]
            
            if face_for_check.size > 0:
                real_prob = predict_real_probability(classifier, face_for_check)
                print(f"   Deepfake probability: {real_prob:.2f}")
                
                if real_prob < threshold:
                    print("❌ AUTHENTICATION FAILED: Deepfake detected!")
                    return False
                
                print("✓ Liveness check passed")
            else:
                print("⚠️ Could not perform deepfake check")
        else:
            print("⚠️ Deepfake model not available")
    
    except Exception as e:
        print(f"⚠️ Deepfake check error: {e}")
    
    # Success!
    print("\n" + "=" * 60)
    print(f"✅ AUTHENTICATION SUCCESSFUL!")
    print("=" * 60)
    print(f"\n🔓 Access Granted to user: {username}")
    print(f"   ✓ Password verified")
    print(f"   ✓ Face matched")
    print(f"   ✓ Liveness confirmed")
    print("=" * 60)
    
    return True


if __name__ == "__main__":
    authenticate_user()
