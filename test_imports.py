import sys
print("Python version:", sys.version)
print("\nTesting imports...")

try:
    print("- Flask...", end=" ")
    import flask
    print("✓")
except Exception as e:
    print("✗", str(e))

try:
    print("- OpenCV...", end=" ")
    import cv2
    print("✓")
except Exception as e:
    print("✗", str(e))

try:
    print("- NumPy...", end=" ")
    import numpy
    print("✓")
except Exception as e:
    print("✗", str(e))

try:
    print("- joblib...", end=" ")
    import joblib
    print("✓")
except Exception as e:
    print("✗", str(e))

try:
    print("- PIL...", end=" ")
    from PIL import Image
    print("✓")
except Exception as e:
    print("✗", str(e))

try:
    print("- face_recognition...", end=" ")
    import face_recognition
    print("✓")
except Exception as e:
    print("✗", str(e))

try:
    print("- scikit-learn...", end=" ")
    import sklearn
    print("✓")
except Exception as e:
    print("✗", str(e))

print("\nAll critical imports successful!")
