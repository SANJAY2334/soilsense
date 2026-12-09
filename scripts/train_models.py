"""CLI script to run SoilSense data preprocessing and ML training pipelines."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.ml.preprocessing.pipeline import run_preprocessing_pipeline
from app.ml.training.train import train_and_evaluate


def main():
    print("1. Running data preprocessing pipeline...")
    _, dq_report = run_preprocessing_pipeline()
    print(f"   Cleaned rows: {dq_report['cleaned_row_count']} / {dq_report['raw_row_count']}")

    print("2. Training and evaluating ML models...")
    eval_report = train_and_evaluate()
    print("   Selected Full Model:", json.dumps(eval_report["selected_models"]["full"], indent=2))
    print("   Selected Minimal Model:", json.dumps(eval_report["selected_models"]["minimal"], indent=2))


if __name__ == "__main__":
    main()
