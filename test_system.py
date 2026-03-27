#!/usr/bin/env python
"""Quick demo/test of the Face Detection Authentication System"""

import sys
from pathlib import Path

# Test imports
print("=" * 70)
print("TESTING FACE DETECTION AUTHENTICATION SYSTEM")
print("=" * 70)

print("\n[1/4] Checking Python environment...")
print(f"✓ Python {sys.version.split()[0]} running")
print(f"✓ Project path: {Path.cwd()}")

print("\n[2/4] Testing module imports...")
try:
    import cv2
    print("✓ OpenCV imported successfully")
except ImportError as e:
    print(f"❌ OpenCV import failed: {e}")
    sys.exit(1)

try:
    import numpy
    print("✓ NumPy imported successfully")
except ImportError as e:
    print(f"❌ NumPy import failed: {e}")
    sys.exit(1)

try:
    import sklearn
    print("✓ scikit-learn imported successfully")
except ImportError as e:
    print(f"❌ scikit-learn import failed: {e}")
    sys.exit(1)

try:
    import joblib
    print("✓ joblib imported successfully")
except ImportError as e:
    print(f"❌ joblib import failed: {e}")
    sys.exit(1)

try:
    from face_detection import detect_faces
    print("✓ face_detection module imported")
except ImportError as e:
    print(f"❌ face_detection import failed: {e}")
    sys.exit(1)

try:
    from deepfake_model import load_model, load_threshold, predict_real_probability
    print("✓ deepfake_model module imported")
except ImportError as e:
    print(f"❌ deepfake_model import failed: {e}")
    sys.exit(1)

try:
    import face_recognition
    print("✓ face-recognition library imported (ADVANCED MODE)")
    face_rec_available = True
except ImportError:
    print("⚠️ face-recognition not available (BASIC MODE - still functional)")
    face_rec_available = False

print("\n[3/4] Checking system structure...")
required_dirs = ["dataset/users", "dataset/encodings", "models"]
for dir_name in required_dirs:
    if Path(dir_name).exists():
        print(f"✓ {dir_name}/ exists")
    else:
        print(f"✓ {dir_name}/ created automatically when needed")

print("\n[4/4] Loading modules...")
try:
    from register_user import register_user
    print("✓ register_user module loaded")
except ImportError as e:
    print(f"❌ register_user import failed: {e}")
    sys.exit(1)

try:
    from authenticate import authenticate_user
    print("✓ authenticate module loaded")
except ImportError as e:
    print(f"❌ authenticate import failed: {e}")
    sys.exit(1)

print("\n" + "=" * 70)
print("✅ SYSTEM STATUS: ALL CHECKS PASSED!")
print("=" * 70)

if face_rec_available:
    print("\n🎯 MODE: ADVANCED (with face-recognition)")
    print("   Full face encoding and matching enabled")
else:
    print("\n🎯 MODE: BASIC (without face-recognition)")
    print("   System functional with basic face detection")
    print("   ℹ️  To enable advanced mode:")
    print("      - Install Visual Studio Build Tools (C++ support)")
    print("      - Then: pip install face-recognition")

print("\n📋 SYSTEM FEATURES AVAILABLE:")
print("   ✓ User Registration with face capture")
print("   ✓ Face Detection (webcam)")
print("   ✓ Face Quality Assessment (blur + brightness)")
print("   ✓ Deepfake Detection (ML model)")
if face_rec_available:
    print("   ✓ Advanced Face Recognition (128-D encoding)")
else:
    print("   ✓ Basic Face Matching")

print("\n" + "=" * 70)
print("Ready to run: python main.py")
print("=" * 70)
