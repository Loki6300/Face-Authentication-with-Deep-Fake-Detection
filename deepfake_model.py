from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler


IMAGE_SIZE = (96, 96)
REAL_LABEL = 1
FAKE_LABEL = 0


def preprocess_image(image_bgr: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    resized = cv2.resize(gray, IMAGE_SIZE, interpolation=cv2.INTER_AREA)
    normalized = resized.astype(np.float32) / 255.0
    return normalized.flatten()


def _collect_images_from_folder(folder: Path, label: int) -> Tuple[List[np.ndarray], List[int]]:
    samples: List[np.ndarray] = []
    labels: List[int] = []
    for image_path in sorted(folder.glob("*")):
        if not image_path.is_file():
            continue
        image = cv2.imread(str(image_path))
        if image is None:
            continue
        samples.append(preprocess_image(image))
        labels.append(label)
    return samples, labels


def load_dataset(dataset_dir: Path) -> Tuple[np.ndarray, np.ndarray]:
    real_dir = dataset_dir / "real"
    fake_dir = dataset_dir / "fake"

    if not real_dir.exists() or not fake_dir.exists():
        raise FileNotFoundError(
            "Expected dataset structure: dataset/real and dataset/fake"
        )

    real_samples, real_labels = _collect_images_from_folder(real_dir, REAL_LABEL)
    fake_samples, fake_labels = _collect_images_from_folder(fake_dir, FAKE_LABEL)

    samples = real_samples + fake_samples
    labels = real_labels + fake_labels

    if not samples:
        raise ValueError("No valid images found in dataset folders.")

    x = np.array(samples, dtype=np.float32)
    y = np.array(labels, dtype=np.int32)
    return x, y


def _augment_with_horizontal_flip(
    x: np.ndarray, y: np.ndarray
) -> Tuple[np.ndarray, np.ndarray]:
    image_h, image_w = IMAGE_SIZE
    reshaped = x.reshape(-1, image_h, image_w)
    flipped = reshaped[:, :, ::-1].copy().reshape(-1, image_h * image_w)
    x_aug = np.vstack([x, flipped])
    y_aug = np.concatenate([y, y])
    return x_aug, y_aug


def _build_candidate_models() -> List[Tuple[str, Pipeline]]:
    return [
        (
            "logistic_regression",
            Pipeline(
                steps=[
                    ("scaler", StandardScaler(with_mean=True, with_std=True)),
                    (
                        "classifier",
                        LogisticRegression(
                            max_iter=2000,
                            class_weight="balanced",
                            random_state=42,
                        ),
                    ),
                ]
            ),
        ),
        (
            "sgd_log_loss",
            Pipeline(
                steps=[
                    ("scaler", StandardScaler(with_mean=True, with_std=True)),
                    (
                        "classifier",
                        SGDClassifier(
                            loss="log_loss",
                            alpha=1e-4,
                            max_iter=3000,
                            tol=1e-3,
                            class_weight="balanced",
                            random_state=42,
                        ),
                    ),
                ]
            ),
        ),
        (
            "random_forest",
            Pipeline(
                steps=[
                    (
                        "classifier",
                        RandomForestClassifier(
                            n_estimators=300,
                            class_weight="balanced_subsample",
                            random_state=42,
                            n_jobs=-1,
                        ),
                    ),
                ]
            ),
        ),
    ]


def _predict_real_scores(model: Pipeline, x: np.ndarray) -> np.ndarray:
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(x)
        classes = list(model.classes_)
        real_idx = classes.index(REAL_LABEL)
        return proba[:, real_idx]

    if hasattr(model, "decision_function"):
        scores = model.decision_function(x)
        return 1.0 / (1.0 + np.exp(-scores))

    pred = model.predict(x)
    return np.where(pred == REAL_LABEL, 1.0, 0.0)


def _select_best_threshold(
    y_true: np.ndarray, real_scores: np.ndarray
) -> Tuple[float, float, float]:
    best_threshold = 0.60
    best_accuracy = -1.0
    best_f1 = -1.0

    for threshold in np.arange(0.35, 0.86, 0.01):
        y_pred = (real_scores >= threshold).astype(np.int32)
        acc = accuracy_score(y_true, y_pred)
        f1 = f1_score(y_true, y_pred, zero_division=0)
        if acc > best_accuracy or (acc == best_accuracy and f1 > best_f1):
            best_threshold = float(threshold)
            best_accuracy = float(acc)
            best_f1 = float(f1)

    return best_threshold, best_accuracy, best_f1


def train_and_save_model(dataset_dir: Path, model_path: Path) -> dict:
    x, y = load_dataset(dataset_dir)

    x_train, x_val, y_train, y_val = train_test_split(
        x, y, test_size=0.2, random_state=42, stratify=y
    )

    x_train_aug, y_train_aug = _augment_with_horizontal_flip(x_train, y_train)

    best_name = ""
    best_model: Optional[Pipeline] = None
    best_accuracy = -1.0
    best_f1 = -1.0
    leaderboard: List[Tuple[str, float, float]] = []

    for model_name, model in _build_candidate_models():
        model.fit(x_train_aug, y_train_aug)
        y_pred = model.predict(x_val)
        accuracy = accuracy_score(y_val, y_pred)
        f1 = f1_score(y_val, y_pred, zero_division=0)
        leaderboard.append((model_name, float(accuracy), float(f1)))
        if accuracy > best_accuracy or (accuracy == best_accuracy and f1 > best_f1):
            best_accuracy = float(accuracy)
            best_f1 = float(f1)
            best_model = model
            best_name = model_name

    if best_model is None:
        raise RuntimeError("Model training failed for all candidate classifiers.")

    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(best_model, model_path)

    real_scores = _predict_real_scores(best_model, x_val)
    tuned_threshold, tuned_accuracy, tuned_f1 = _select_best_threshold(y_val, real_scores)
    y_pred = (real_scores >= tuned_threshold).astype(np.int32)

    threshold_path = model_path.with_name(model_path.stem + "_threshold.txt")
    threshold_path.write_text(f"{tuned_threshold:.4f}", encoding="ascii")

    report = classification_report(
        y_val, y_pred, target_names=["fake", "real"], zero_division=0
    )
    return {
        "best_model": best_name,
        "accuracy": float(tuned_accuracy),
        "f1_real": float(tuned_f1),
        "threshold": float(tuned_threshold),
        "samples": int(len(x)),
        "train_samples": int(len(x_train)),
        "train_samples_augmented": int(len(x_train_aug)),
        "val_samples": int(len(x_val)),
        "threshold_file": str(threshold_path),
        "leaderboard": leaderboard,
        "report": report,
    }


def load_model(model_path: Path) -> Optional[Pipeline]:
    if not model_path.exists():
        return None
    return joblib.load(model_path)


def load_threshold(model_path: Path, default_threshold: float = 0.60) -> float:
    threshold_path = model_path.with_name(model_path.stem + "_threshold.txt")
    if not threshold_path.exists():
        return float(default_threshold)
    try:
        return float(threshold_path.read_text(encoding="ascii").strip())
    except (ValueError, OSError):
        return float(default_threshold)


def predict_real_probability(model: Pipeline, face_bgr: np.ndarray) -> float:
    features = preprocess_image(face_bgr).reshape(1, -1)
    if hasattr(model, "predict_proba"):
        proba = model.predict_proba(features)[0]
        # class index for REAL_LABEL
        classes = list(model.classes_)
        real_idx = classes.index(REAL_LABEL)
        return float(proba[real_idx])

    if hasattr(model, "decision_function"):
        score = float(model.decision_function(features)[0])
        return 1.0 / (1.0 + np.exp(-score))

    # Fallback for estimators without predict_proba.
    pred = model.predict(features)[0]
    return 1.0 if int(pred) == REAL_LABEL else 0.0


def check_fft_texture(image_bgr: np.ndarray) -> Tuple[bool, float]:
    """
    Analyzes high and low frequency ratios using 2D FFT.
    Screens and photos often lack the high-frequency detail of a real 3D face, 
    or they have distinct moire pattern spikes.
    Returns (is_real: bool, ratio_score: float).
    """
    gray = cv2.cvtColor(image_bgr, cv2.COLOR_BGR2GRAY)
    f = np.fft.fft2(gray)
    fshift = np.fft.fftshift(f)
    magnitude_spectrum = 20 * np.log(np.abs(fshift) + 1e-8)
    
    h, w = gray.shape
    cy, cx = h // 2, w // 2
    
    # Mask out the DC component (central low frequencies - 15% radius)
    mask = np.ones((h, w), np.uint8)
    r = int(min(h, w) * 0.15)
    cv2.circle(mask, (cx, cy), r, 0, -1)
    
    high_freq = magnitude_spectrum * mask
    low_freq = magnitude_spectrum * (1 - mask)
    
    mean_high = np.mean(high_freq[high_freq > 0]) if np.any(high_freq > 0) else 0
    mean_low = np.mean(low_freq[low_freq > 0]) if np.any(low_freq > 0) else 1
    
    ratio = mean_high / max(mean_low, 1e-6)
    
    # Empirically, real 3D webcam faces can vary wildly based on hardware sharpening.
    # We use a very broad relaxed check to prevent extreme edge cases.
    is_real = 0.20 < ratio < 1.70
    return is_real, float(ratio)
