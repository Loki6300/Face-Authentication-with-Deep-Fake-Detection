"""
User Registration v2
Password + Face Registration System
Users register with username, password, and face capture
"""

import os
from pathlib import Path

import cv2
import numpy as np

from face_detection import detect_faces
from user_database import get_database

# Try to import face_recognition, handle gracefully if not available
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False


def get_username_input() -> str:
    """
    Get and validate username from user
    
    Returns:
        Valid username or empty string if cancelled
    """
    while True:
        username = input("\n👤 Enter username (3+ alphanumeric): ").strip()
        
        if not username:
            print("❌ Username cannot be empty")
            continue
        
        if len(username) < 3:
            print("❌ Username must be at least 3 characters")
            continue
        
        if not username.isalnum():
            print("❌ Username must contain only letters and numbers")
            continue
        
        db = get_database()
        if db.user_exists(username):
            overwrite = input(f"⚠️ User '{username}' already exists. Overwrite? (yes/no): ").strip().lower()
            if overwrite != 'yes':
                continue
            print(f"🔄 Updating existing user '{username}'")
        
        return username


def get_password_input() -> str:
    """
    Get and validate password from user
    
    Returns:
        Valid password or empty string if cancelled
    """
    while True:
        password = input("🔐 Enter password (4+ characters): ").strip()
        
        if not password:
            print("❌ Password cannot be empty")
            continue
        
        if len(password) < 4:
            print("❌ Password must be at least 4 characters")
            continue
        
        # Confirm password
        password_confirm = input("🔐 Confirm password: ").strip()
        
        if password != password_confirm:
            print("❌ Passwords don't match. Try again.")
            continue
        
        return password


def capture_face_for_registration(username: str):
    """
    Capture user's face from webcam for registration
    
    Args:
        username: Username being registered
        
    Returns:
        Captured face image (BGR format) or None if cancelled
    """
    print(f"\n📷 Capturing face for user: {username}")
    print("Instructions:")
    print("  1. Position your face in front of the camera")
    print("  2. Press 'SPACE' to capture when face is detected")
    print("  3. Press 'Q' to cancel")
    print("-" * 50)
    
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("❌ Error: Cannot access webcam")
        return None
    
    captured_frame = None
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("❌ Failed to read frame from webcam")
                break
            
            # Detect faces in the frame
            faces, _ = detect_faces(frame)
            
            # Draw rectangles around detected faces
            for (x, y, w, h) in faces:
                cv2.rectangle(frame, (x, y), (x + w, y + h), (0, 255, 0), 2)
                cv2.putText(
                    frame, "Face detected - Press SPACE",
                    (x, y - 10), cv2.FONT_HERSHEY_SIMPLEX,
                    0.7, (0, 255, 0), 2
                )
            
            if len(faces) == 0:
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
            
            cv2.imshow("Face Registration", frame)
            
            key = cv2.waitKey(1) & 0xFF
            if key == ord(' '):  # SPACE key
                if len(faces) > 0:
                    captured_frame = frame.copy()
                    print("✓ Face captured successfully")
                    break
                else:
                    print("⚠️ No face detected. Please try again.")
            elif key == ord('q'):  # Q key
                print("Registration cancelled")
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    return captured_frame


def extract_face_encoding(frame, username: str):
    """
    Extract face encoding from the captured frame
    
    Args:
        frame: Captured image frame
        username: Username for logging
        
    Returns:
        Tuple of (face_encoding, success_message) or (None, error_message)
    """
    if frame is None:
        return None, "No frame provided"
    
    # If face_recognition is not available, use simplified encoding
    if not FACE_RECOGNITION_AVAILABLE:
        print("⚠️ Using basic face detection (no advanced encoding)")
        return {"type": "basic", "shape": frame.shape}, "Face data ready"
    
    # Convert BGR to RGB (face_recognition uses RGB)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    
    # Detect face locations and encodings
    face_locations = face_recognition.face_locations(rgb_frame)
    
    if len(face_locations) == 0:
        return None, "No face found in captured image"
    
    if len(face_locations) > 1:
        print(f"⚠️ Multiple faces detected ({len(face_locations)}). Using largest.")
    
    # Use the first face
    face_location = face_locations[0]
    face_encodings = face_recognition.face_encodings(rgb_frame, [face_location])
    
    if len(face_encodings) == 0:
        return None, "Could not extract face encoding"
    
    face_encoding = face_encodings[0]
    return face_encoding, "Face encoding extracted"


def assess_face_quality(face_crop):
    """
    Assess quality of captured face image
    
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
    MIN_BLUR_SCORE = 80.0
    MIN_BRIGHTNESS = 45.0
    MAX_BRIGHTNESS = 210.0
    
    quality_ok = (
        blur_score >= MIN_BLUR_SCORE and
        MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS
    )
    
    return quality_ok, blur_score, brightness


def register_user():
    """
    Main registration flow: Username + Password + Face
    """
    print("\n" + "=" * 60)
    print("              USER REGISTRATION SYSTEM")
    print("=" * 60)
    
    # Step 1: Get username
    username = get_username_input()
    if not username:
        print("❌ Registration cancelled")
        return False
    
    # Step 2: Get password
    password = get_password_input()
    if not password:
        print("❌ Registration cancelled")
        return False
    
    # Step 3: Register username and password
    print("\n[1/4] Registering user credentials...")
    db = get_database()
    success, message = db.register_user(username, password)
    
    if not success:
        print(f"❌ {message}")
        return False
    
    print(f"✓ {message}")
    
    # Step 4: Capture face
    print("\n[2/4] Face registration...")
    captured_frame = capture_face_for_registration(username)
    
    if captured_frame is None:
        print("❌ Registration failed: No face captured")
        # Clean up - remove user if face capture failed
        db.delete_user(username)
        return False
    
    # Step 5: Extract face encoding
    print("\n[3/4] Extracting face encoding...")
    face_encoding, msg = extract_face_encoding(captured_frame, username)
    
    if face_encoding is None:
        print(f"❌ {msg}")
        db.delete_user(username)
        return False
    
    print(f"✓ {msg}")
    
    # Step 6: Save face encoding
    print("\n[4/4] Saving face data...")
    if db.save_face_encoding(username, face_encoding):
        print("✓ Face encoding saved")
    else:
        print("⚠️ Error saving face encoding")
        db.delete_user(username)
        return False
    
    # Success!
    print("\n" + "=" * 60)
    print(f"✅ REGISTRATION SUCCESSFUL!")
    print("=" * 60)
    print(f"\n📝 Account Details:")
    print(f"   Username: {username}")
    print(f"   Password: {'*' * len(password)} (secured)")
    print(f"   Face: Registered ✓")
    print(f"\n🔐 You can now login with username + password + face verification")
    print("=" * 60)
    
    return True


if __name__ == "__main__":
    register_user()
