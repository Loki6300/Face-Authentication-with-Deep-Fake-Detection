# Face-Detection Based Authentication to Protect Against Deepfake Attacks

This project implements a webcam authentication pipeline with anti-spoof checks:

- Face detection (OpenCV Haar Cascade)
- Randomized liveness verification challenge (blink or head motion, with automatic motion-only fallback)
- Deepfake classification trained on your dataset (`dataset/real`, `dataset/fake`)
- Face quality gate (blur + brightness) before model scoring
- Multi-frame score smoothing before final model decision
- Final access decision from combined signals
- Clear terminal logs for auth state and auth result

## Dataset structure

Keep your data in this format:

```text
dataset/
  real/
    real_00001.jpg
    ...
  fake/
    fake_00001.jpg
    ...
```

## Install dependencies

```bash
python -m pip install -r requirements.txt
```

## Train model

```bash
python train_model.py
```

Training outputs:
- `models/deepfake_model.joblib`
- `models/deepfake_model_threshold.txt` (auto-tuned REAL threshold)

Training script also prints:
- best model among candidates
- validation accuracy/F1
- leaderboard
- classification report

## Run live authentication

```bash
python main.py
```

Controls:
- `ESC` quit
- `r` reset challenge

## Runtime decision logic

For each frame:
1. Detect largest face.
2. Run liveness:
   - If `mediapipe.solutions.face_mesh` is available: random challenge (blink or head motion)
   - Otherwise: motion fallback mode
3. Run quality checks on face crop:
   - blur threshold
   - brightness range
4. If quality passes, run deepfake model and collect REAL probabilities across recent frames.
5. Compute smoothed REAL probability (rolling average) and compare with tuned threshold.
6. Grant only when liveness passes and smoothed score is above tuned threshold.
7. Deny on liveness timeout or fake prediction.

## Terminal output examples

The app logs status changes only (not every frame), for example:

- `AUTH STATUS: Show your face to start challenge`
- `AUTH STATUS: Challenge in progress`
- `AUTH STATUS: Running motion fallback liveness check`
- `AUTH STATUS: Improve camera quality (lighting/focus)`
- `AUTH RESULT: REAL USER - ACCESS GRANTED`
- `AUTH RESULT: SPOOF/DEEPFAKE SUSPECTED - ACCESS DENIED`

## Current dependencies

- `opencv-python`
- `mediapipe`
- `numpy`
- `scikit-learn`
- `joblib`

