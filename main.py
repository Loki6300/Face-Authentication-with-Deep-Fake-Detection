import os
import platform
import time
from collections import deque
from pathlib import Path

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("GLOG_minloglevel", "2")

import cv2

from deepfake_model import load_model, load_threshold, predict_real_probability
from face_detection import detect_faces
from liveness import LivenessAuthenticator


DEFAULT_REAL_THRESHOLD = 0.60
MIN_BLUR_SCORE = 80.0
MIN_BRIGHTNESS = 45.0
MAX_BRIGHTNESS = 210.0
SCORE_HISTORY_SIZE = 8
MIN_SCORES_TO_DECIDE = 4


def assess_face_quality(face_crop):
    gray = cv2.cvtColor(face_crop, cv2.COLOR_BGR2GRAY)
    blur_score = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(gray.mean())
    quality_ok = (
        blur_score >= MIN_BLUR_SCORE
        and MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS
    )
    return quality_ok, blur_score, brightness


def create_capture():
    if platform.system().lower().startswith("win"):
        return cv2.VideoCapture(0, cv2.CAP_DSHOW)
    return cv2.VideoCapture(0)


def main():
    project_root = Path(__file__).resolve().parent
    model_path = project_root / "models" / "deepfake_model.joblib"
    classifier = load_model(model_path)
    real_threshold = load_threshold(model_path, DEFAULT_REAL_THRESHOLD)

    cap = create_capture()
    authenticator = LivenessAuthenticator(
        blink_target=2,
        challenge_timeout_s=12.0,
        min_motion_std=2.0,
    )

    if not cap.isOpened():
        print("Error: Cannot access webcam")
        return

    last_terminal_status = None
    real_score_history = deque(maxlen=SCORE_HISTORY_SIZE)

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Failed to read frame")
                continue

            faces, _ = detect_faces(frame)
            face_box = None
            real_score = None
            smoothed_real_score = None
            face_quality_ok = True
            blur_score = None
            brightness = None

            if len(faces) > 0:
                # Use largest face as the primary authentication target.
                face_box = max(faces, key=lambda box: box[2] * box[3])
                x, y, w, h = face_box
                cv2.rectangle(frame, (x, y), (x + w, y + h), (255, 0, 0), 2)
                cv2.putText(
                    frame,
                    "Face detected",
                    (x, y - 10),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )

                if classifier is not None:
                    h_frame, w_frame = frame.shape[:2]
                    x1 = max(0, x)
                    y1 = max(0, y)
                    x2 = min(w_frame, x + w)
                    y2 = min(h_frame, y + h)
                    face_crop = frame[y1:y2, x1:x2]
                    if face_crop.size > 0:
                        face_quality_ok, blur_score, brightness = assess_face_quality(face_crop)
                        if face_quality_ok:
                            real_score = predict_real_probability(classifier, face_crop)
                            real_score_history.append(real_score)
                        else:
                            real_score_history.clear()
                    else:
                        real_score_history.clear()
                else:
                    real_score_history.clear()
            else:
                real_score_history.clear()

            if len(real_score_history) >= MIN_SCORES_TO_DECIDE:
                smoothed_real_score = sum(real_score_history) / len(real_score_history)

            now_s = time.time()
            if face_box is not None:
                authenticator.start_if_needed(now_s)
            else:
                authenticator.reset()

            state, diagnostics = authenticator.process_frame(frame, face_box, now_s)

            if state is None:
                terminal_status = "WAITING_FACE"
                cv2.putText(
                    frame,
                    "Show your face to start challenge",
                    (20, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 255),
                    2,
                )
            else:
                if diagnostics.get("face_mesh_available", True):
                    terminal_status = "CHALLENGE_RUNNING"
                    cv2.putText(
                        frame,
                        state.challenge_prompt,
                        (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (255, 255, 255),
                        2,
                    )
                else:
                    terminal_status = "CHALLENGE_RUNNING_FALLBACK"
                    cv2.putText(
                        frame,
                        "Face mesh unavailable: using motion liveness fallback",
                        (20, 30),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 200, 255),
                        2,
                    )

                motion_std = diagnostics.get("motion_std")
                ear = diagnostics.get("ear")
                cv2.putText(
                    frame,
                    f"Motion: {motion_std:.2f}  EAR: {ear:.3f}"
                    if motion_std is not None and ear is not None
                    else "Motion/EAR: collecting...",
                    (20, 60),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (200, 200, 200),
                    2,
                )
                if state.challenge_name == "blink":
                    cv2.putText(
                        frame,
                        f"Blinks: {state.blink_count}/{authenticator.blink_target}",
                        (20, 82),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (200, 200, 200),
                        2,
                    )

                if classifier is None:
                    cv2.putText(
                        frame,
                        "Model not found: run train_model.py",
                        (20, 95),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 165, 255),
                        2,
                    )
                else:
                    quality_text = (
                        f"Quality blur={blur_score:.1f} bright={brightness:.1f}"
                        if blur_score is not None and brightness is not None
                        else "Quality: waiting for face crop..."
                    )
                    cv2.putText(
                        frame,
                        quality_text,
                        (20, 95),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 255),
                        2,
                    )
                    score_text = (
                        f"Deepfake prob current={real_score:.2f} smooth={smoothed_real_score:.2f} (thr {real_threshold:.2f})"
                        if real_score is not None and smoothed_real_score is not None
                        else f"Deepfake prob current={real_score:.2f} smooth=collecting... (thr {real_threshold:.2f})"
                        if real_score is not None
                        else "Deepfake model: waiting for good-quality face..."
                    )
                    cv2.putText(
                        frame,
                        score_text,
                        (20, 120),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (255, 255, 255),
                        2,
                    )

                model_real_pass = classifier is None or (
                    smoothed_real_score is not None
                    and face_quality_ok
                    and smoothed_real_score >= real_threshold
                )
                model_fake_reject = classifier is not None and (
                    smoothed_real_score is not None
                    and face_quality_ok
                    and smoothed_real_score < real_threshold
                )
                quality_block = (
                    classifier is not None
                    and face_box is not None
                    and blur_score is not None
                    and not face_quality_ok
                )

                if state.denied:
                    terminal_status = "ACCESS_DENIED_LIVENESS"
                    cv2.putText(
                        frame,
                        "SPOOF/DEEPFAKE SUSPECTED - ACCESS DENIED",
                        (20, 150),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2,
                    )
                    cv2.putText(
                        frame,
                        state.reason,
                        (20, 180),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 0, 255),
                        2,
                    )
                elif quality_block:
                    terminal_status = "QUALITY_TOO_LOW"
                    cv2.putText(
                        frame,
                        "Improve camera quality (lighting/focus)",
                        (20, 150),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 165, 255),
                        2,
                    )
                elif state.authenticated and model_real_pass:
                    terminal_status = "ACCESS_GRANTED"
                    cv2.putText(
                        frame,
                        "REAL USER - ACCESS GRANTED",
                        (20, 150),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 255, 0),
                        2,
                    )
                elif model_fake_reject:
                    terminal_status = "ACCESS_DENIED_MODEL"
                    cv2.putText(
                        frame,
                        "SPOOF/DEEPFAKE SUSPECTED - ACCESS DENIED",
                        (20, 150),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 0, 255),
                        2,
                    )
                    cv2.putText(
                        frame,
                        "Model detected fake face pattern",
                        (20, 180),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.6,
                        (0, 0, 255),
                        2,
                    )
                else:
                    terminal_status = "CHALLENGE_RUNNING"
                    cv2.putText(
                        frame,
                        "Perform live challenge",
                        (20, 150),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.7,
                        (0, 255, 255),
                        2,
                    )

            if terminal_status != last_terminal_status:
                if terminal_status == "ACCESS_GRANTED":
                    print("AUTH RESULT: REAL USER - ACCESS GRANTED")
                elif terminal_status in {"ACCESS_DENIED_LIVENESS", "ACCESS_DENIED_MODEL"}:
                    print("AUTH RESULT: SPOOF/DEEPFAKE SUSPECTED - ACCESS DENIED")
                elif terminal_status == "QUALITY_TOO_LOW":
                    print("AUTH STATUS: Improve camera quality (lighting/focus)")
                elif terminal_status == "WAITING_FACE":
                    print("AUTH STATUS: Show your face to start challenge")
                elif terminal_status == "CHALLENGE_RUNNING_FALLBACK":
                    print("AUTH STATUS: Running motion fallback liveness check")
                else:
                    print("AUTH STATUS: Challenge in progress")
                last_terminal_status = terminal_status

            cv2.imshow("Face Detection Authentication", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == 27:
                break
            if key == ord("r"):
                authenticator.reset()
    except KeyboardInterrupt:
        print("\nStopped by user.")
    finally:
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
