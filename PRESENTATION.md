# Face Authentication with Deepfake Detection
## 10-Slide Presentation (Updated)

---

# Slide 1: Project Overview

- Project: Face Authentication System v2
- Goal: Secure login using password + face verification
- Protection: Deepfake detection and liveness checks
- Modes: CLI app (`main.py`) and Web app (`app.py`)

---

# Slide 2: Problem Statement

- Password-only login can be stolen
- Face-only login can be spoofed with photos/videos
- Deepfake content increases identity risk
- Need multi-layer verification before granting access

---

# Slide 3: Proposed Solution

Registration flow:
1. Username + password
2. Face capture
3. Store password hash + face data

Login flow:
1. Verify username/password
2. Capture live face
3. Quality + deepfake + face-match checks
4. Final decision: ACCESS GRANTED / ACCESS DENIED

---

# Slide 4: Security Layers

1. Credential verification (username/password)
2. Face detection from live frame
3. Liveness/quality checks (blur + brightness)
4. Deepfake model classification (REAL/FAKE)
5. Face comparison (MATCH/NOT MATCH)

Access is granted only when all required checks pass.

---

# Slide 5: Input Rules and Validation

- Username rule: alphanumeric only (`A-Z`, `a-z`, `0-9`)
- Password rule for registration:
  - minimum 8 characters
  - at least 1 letter
  - at least 1 digit
  - at least 1 symbol (example: `loki@79`)
- Backend also enforces these rules (not just UI)

---

# Slide 6: Technology Stack

- Python 3
- Flask (web server + REST APIs)
- OpenCV (face detection / image processing)
- scikit-learn + joblib (deepfake model)
- face_recognition (optional advanced face encoding)
- JSON-based local user database (`database/users.json`)

---

# Slide 7: System Architecture

- Frontend: `templates/index.html` + `static/` (dark glassmorphism UI)
- Backend: `app.py`
  - `POST /api/register`
  - `POST /api/login`
- Core modules:
  - `user_database.py`
  - `face_detection.py`
  - `deepfake_model.py`
  - `register_v2.py`, `authenticate_v2.py` (CLI flow)

---

# Slide 8: Current Features

- Clean auth UI with mode toggle (Register/Login)
- Forgot password placeholder action
- Live camera scan and frame capture
- Result panel:
  - Deepfake: REAL/FAKE
  - Liveness: PASS/FAIL
  - Authentication: MATCH/NOT MATCH
- Final verdict highlight:
  - ACCESS GRANTED (green)
  - ACCESS DENIED (red)

---

# Slide 9: Project Cleanup and Maintenance

- Removed unused prototype UI files from `web_ui/`
- Active web UI kept in `templates/` and `static/`
- Console output adjusted to ASCII-safe logging on Windows
- Registration and login paths now aligned with backend API checks

---

# Slide 10: Demo and Run Steps

```bash
pip install -r requirements.txt
python train_model.py
python app.py
```

Open:
- `http://localhost:5000`

Demo steps:
1. Switch to Register mode and create a user
2. Use strong password (example: `loki@79`)
3. Run face scan and complete registration
4. Switch to Login mode and authenticate
5. Show final security verdict
