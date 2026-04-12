# Face Detection Based Authentication System
## Protected Against Deepfake Attacks

A professional, multi-layered security system that combines **Traditional Credentials**, **Advanced Biometrics**, and **AI-driven Anti-Spoofing** to ensure high-security authentication.

---

## 🎯 Key Features

- ✅ **Dual-Factor Login**: Combines Password + Face scan for maximum security.
- ✅ **Deepfake Detection**: ML classification trained to detect digital masks and AI-generated spoofs.
- ✅ **Active Liveness Detection**: Real-time challenges (Blink detection, Head motion, Flash reflection test).
- ✅ **Face Search & Match**: 128-dimensional biometric encoding comparison.
- ✅ **Web & CLI Interfaces**: Choose between a modern browser experience or a terminal-based demo.

---

## 💻 System Requirements

### Hardware Requirements
- **CPU**: Minimum 2.0 GHz Dual-Core processor (Intel i3/Ryzen 3 or better).
- **RAM**: 4GB Minimum (8GB Recommended for smooth liveness checks).
- **Storage**: 500MB Free disk space.
- **Webcam**: Standard USB or Integrated camera (720p resolution recommended).

### Software Requirements
- **Operating System**: Windows 10/11, Linux (Ubuntu 20.0+), or macOS.
- **Python Version**: Python 3.8, 3.9, 3.10, or 3.11.
- **Web Browser**: Latest version of Chrome, Edge, or Firefox.

---

## 🚀 Installation & Setup

### 1. Project Setup
If you are moving this project to a **separate PC/Laptop**, copy the entire folder or clone it:
```bash
cd "Face Detection"
```

### 2. Install Dependencies
Run the following command to install all required libraries:
```bash
pip install -r requirements.txt
```
> [!NOTE]
> If you are on Windows and face issues with `face-recognition` or `dlib`, ensure you have **Visual Studio Build Tools** installed with C++ development support.

### 3. Initialize the AI Model
Before running the demo, you must train the deepfake detection model using the provided dataset:
```bash
python train_model.py
```
This generates `models/deepfake_model.joblib` which is required for all authentication checks.

---

## 🌐 Running the Demo (Web App)

The Web App is the primary interface for this project.

1.  **Start the Server**:
    ```bash
    python app.py
    ```
2.  **Access the UI**: Open your browser and navigate to `http://localhost:5000`.
3.  **Registration**:
    - Click **"Register"** in the sidebar.
    - Set a username and a strong password.
    - Follow instructions to capture your face.
4.  **Login**:
    - Select **"Login"** mode.
    - Enter your credentials and complete the live face scan.
    - Perform liveness challenges (Blink/Turn head) as prompted.

---

## 🖥️ Running the Demo (CLI/Terminal)

For a terminal-based experience, use:
```bash
python main.py
```
This will open a menu where you can register and authenticate using an OpenCV window. Use `ESC` to exit and `r` to reset challenges.

---

## 📁 Project Structure

- `app.py`: Main Flask web server.
- `main.py`: CLI entrance point.
- `train_model.py`: Script to train the Deepfake detection model.
- `liveness.py`: Logic for motion and blink detection.
- `deepfake_model.py`: AI inference logic for spoof detection.
- `user_database.py`: Handles local storage of user credentials and biometric data.
- `dataset/`: Contains training data (`real`/`fake`) and registered user data (`users`).
- `templates/` & `static/`: Frontend files for the Web UI.

---

## 🔧 Troubleshooting

| Issue | Solution |
| :--- | :--- |
| **"Webcam not found"** | Ensure no other apps (Zoom, Teams) are using the camera. |
| **"Model not found"** | You must run `python train_model.py` at least once before starting the app. |
| **"dlib install error"** | On Windows, download the [pre-compiled dlib wheel](https://pypi.org/project/dlib/) if pip fails. |
| **Low Quality Denied** | Improve room lighting and ensure you are looking directly at the camera. |

---

## 📜 Credits & License
Created for **Educational Purposes** to demonstrate anti-spoofing techniques in biometric systems.
