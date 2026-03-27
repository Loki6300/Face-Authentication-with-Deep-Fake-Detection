"""
Registration System for Face Detection Based Authentication
Allows users to register their face for authentication
"""

import os
import pickle
from pathlib import Path

import cv2
import numpy as np

from face_detection import detect_faces

# Try to import face_recognition, but handle gracefully if not available
try:
    import face_recognition
    FACE_RECOGNITION_AVAILABLE = True
except ImportError:
    FACE_RECOGNITION_AVAILABLE = False
    print("⚠️ WARNING: face-recognition library not available.")
    print("   Using simplified face detection mode (no face encoding).")


def create_directories():
    """Create necessary directories for storing user data"""
    Path("dataset/users").mkdir(parents=True, exist_ok=True)
    Path("dataset/encodings").mkdir(parents=True, exist_ok=True)
    print("✓ Directories created/verified")


def capture_face_for_registration(username):
    """
    Capture user's face from webcam and return the captured frame
    
    Args:
        username: The username to register
        
    Returns:
        Captured face image (BGR format) or None if cancelled
    """
    print(f"\n📷 Starting face capture for user: {username}")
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
                    frame, "Face detected - Press SPACE to capture",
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
                    print("⚠ No face detected. Please try again.")
            elif key == ord('q'):  # Q key
                print("Registration cancelled")
                break
    
    finally:
        cap.release()
        cv2.destroyAllWindows()
    
    return captured_frame


def extract_face_encoding(frame, username):
    """
    Extract face encoding from the captured frame
    
    Args:
        frame: Captured image frame
        username: Username for logging
        
    Returns:
        Tuple of (face_encoding, face_location) or (None, None) if extraction fails
    """
    if frame is None:
        return None, None
    
    # If face_recognition is not available, use simplified encoding
    if not FACE_RECOGNITION_AVAILABLE:
        print("⚠️ Using simplified face detection (no advanced encoding)")
        print("✓ Face data ready for storage (install face-recognition for advanced matching)")
        return {"type": "basic", "shape": frame.shape}, (0, 0, frame.shape[1], frame.shape[0])
    
    # Convert BGR to RGB (face_recognition uses RGB)
    rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    
    # Detect face locations and encodings
    face_locations = face_recognition.face_locations(rgb_frame)
    
    if len(face_locations) == 0:
        print("❌ No face found in captured image")
        return None, None
    
    if len(face_locations) > 1:
        print(f"⚠ Multiple faces detected ({len(face_locations)}). Using the largest one.")
    
    # Use the first (or largest) face
    face_location = face_locations[0]
    face_encodings = face_recognition.face_encodings(rgb_frame, [face_location])
    
    if len(face_encodings) == 0:
        print("❌ Could not extract face encoding")
        return None, None
    
    face_encoding = face_encodings[0]
    print(f"✓ Face encoding extracted successfully (128-dimensional vector)")
    
    return face_encoding, face_location


def save_user_data(username, frame, face_encoding):
    """
    Save user's face image and encoding
    
    Args:
        username: Username to register
        frame: Captured face image (BGR)
        face_encoding: 128-dimensional face encoding
        
    Returns:
        Boolean indicating success
    """
    try:
        # Save face image
        image_path = f"dataset/users/{username}.jpg"
        cv2.imwrite(image_path, frame)
        print(f"✓ Face image saved: {image_path}")
        
        # Save face encoding as pickle file
        encoding_path = f"dataset/encodings/{username}_encoding.pkl"
        with open(encoding_path, 'wb') as f:
            pickle.dump(face_encoding, f)
        print(f"✓ Face encoding saved: {encoding_path}")
        
        return True
    
    except Exception as e:
        print(f"❌ Error saving user data: {e}")
        return False


def check_user_exists(username):
    """
    Check if user is already registered
    
    Args:
        username: Username to check
        
    Returns:
        Boolean indicating if user exists
    """
    encoding_path = f"dataset/encodings/{username}_encoding.pkl"
    return os.path.exists(encoding_path)


def register_user():
    """
    Main registration flow
    """
    print("\n" + "=" * 50)
    print("        FACE REGISTRATION SYSTEM")
    print("=" * 50)
    
    # Create necessary directories
    create_directories()
    
    # Get username
    while True:
        username = input("\nEnter username (alphanumeric only): ").strip()
        
        if not username:
            print("❌ Username cannot be empty")
            continue
        
        if not username.isalnum():
            print("❌ Username must contain only letters and numbers")
            continue
        
        if check_user_exists(username):
            overwrite = input(f"User '{username}' already exists. Overwrite? (yes/no): ").strip().lower()
            if overwrite != 'yes':
                continue
            print(f"⚠ Overwriting existing user '{username}'")
        
        break
    
    # Capture face from webcam
    captured_frame = capture_face_for_registration(username)
    if captured_frame is None:
        print("❌ Registration failed: No face captured")
        return False
    
    # Extract face encoding
    face_encoding, face_location = extract_face_encoding(captured_frame, username)
    if face_encoding is None:
        print("❌ Registration failed: Could not extract face encoding")
        return False
    
    # Save user data
    if save_user_data(username, captured_frame, face_encoding):
        print("\n" + "=" * 50)
        print(f"✅ Registration successful for user: {username}")
        print("=" * 50)
        return True
    else:
        print("❌ Registration failed: Could not save user data")
        return False


if __name__ == "__main__":
    register_user()
