from pathlib import Path

from deepfake_model import train_and_save_model


def main():
    project_root = Path(__file__).resolve().parent
    dataset_dir = project_root / "dataset"
    model_path = project_root / "models" / "deepfake_model.joblib"

    print("Training deepfake classifier...")
    print(f"Dataset: {dataset_dir}")
    print(f"Model output: {model_path}")

    metrics = train_and_save_model(dataset_dir, model_path)

    print("\nTraining complete.")
    print(f"Total samples: {metrics['samples']}")
    print(f"Train samples: {metrics['train_samples']}")
    print(f"Train samples (augmented): {metrics['train_samples_augmented']}")
    print(f"Val samples: {metrics['val_samples']}")
    print(f"Best model: {metrics['best_model']}")
    print(f"Validation accuracy: {metrics['accuracy']:.4f}")
    print(f"Validation F1 (real): {metrics['f1_real']:.4f}")
    print(f"Tuned REAL threshold: {metrics['threshold']:.4f}")
    print(f"Threshold file: {metrics['threshold_file']}")
    print("\nModel leaderboard (accuracy, f1_real):")
    for name, acc, f1 in metrics["leaderboard"]:
        print(f"- {name}: {acc:.4f}, {f1:.4f}")
    print("\nClassification report:")
    print(metrics["report"])


if __name__ == "__main__":
    main()
