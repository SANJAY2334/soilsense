"""Model loading and real-time inference service (Full & Minimal-Input models)."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any, Dict, Optional

import joblib
import numpy as np
import pandas as pd

from app.core.config import settings
from app.core.karnataka_zones import resolve_agro_climatic_zone
from app.ml.explainability.shap_explainer import compute_shap_explanation
from app.ml.preprocessing.pipeline import (
    CATEGORICAL_FEATURES,
    NITROGEN_CLASSES,
    engineer_features,
)

FULL_OPTIONAL_PARAMS = ["P", "K", "S", "Zn", "Fe", "B", "Cu", "Mn"]


@lru_cache(maxsize=2)
def load_model_artifact(mode: str = "full") -> Dict[str, Any]:
    """Load trained joblib model artifact from disk."""
    filename = "full_model.joblib" if mode == "full" else "minimal_model.joblib"
    path = settings.MODELS_DIR / filename
    if not path.exists():
        raise FileNotFoundError(
            f"Trained {mode} model not found at {path}. Run scripts/train_models.py first."
        )
    return joblib.load(path)


@lru_cache(maxsize=1)
def load_evaluation_metadata() -> Dict[str, Any]:
    """Load model evaluation report JSON."""
    path = settings.METADATA_DIR / "model_evaluation_report.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def clear_model_cache() -> None:
    load_model_artifact.cache_clear()
    load_evaluation_metadata.cache_clear()


def predict_nitrogen(
    soil_input: Dict[str, Any],
    mode: str = "auto",
    include_shap: bool = True,
    include_chart: bool = False,
) -> Dict[str, Any]:
    """Run trained ML inference and SHAP explanation for a soil sample.

    - If mode == 'auto', uses 'full' when P and K (and at least 2 other parameters) are provided,
      otherwise automatically selects 'minimal' (pH, EC, OC, agro-climatic zone) and flags lower confidence.
    - Never fabricates missing Nitrogen values.
    """
    missing_full = [k for k in FULL_OPTIONAL_PARAMS if soil_input.get(k) is None]
    if mode == "auto":
        selected_mode = "minimal" if (soil_input.get("P") is None or soil_input.get("K") is None or len(missing_full) >= 6) else "full"
    else:
        selected_mode = "minimal" if mode == "minimal" else "full"

    artifact = load_model_artifact(selected_mode)
    pipeline = artifact["pipeline"]
    numeric_features = artifact["numeric_features"]
    contig_to_label: Dict[int, int] = artifact["contig_to_label"]

    zone = soil_input.get("agro_climatic_zone") or resolve_agro_climatic_zone(
        soil_input.get("district"), soil_input.get("taluk")
    )

    row = {
        "P": soil_input.get("P"),
        "K": soil_input.get("K"),
        "OC": soil_input.get("OC"),
        "pH": soil_input.get("pH"),
        "EC": soil_input.get("EC"),
        "S": soil_input.get("S"),
        "Zn": soil_input.get("Zn"),
        "Fe": soil_input.get("Fe"),
        "B": soil_input.get("B"),
        "Cu": soil_input.get("Cu"),
        "Mn": soil_input.get("Mn"),
        "agro_climatic_zone": zone,
    }
    raw_df = pd.DataFrame([row])
    feat_df = engineer_features(raw_df)

    X_in = feat_df[numeric_features + CATEGORICAL_FEATURES]
    preprocessor = pipeline.named_steps["preprocessor"]
    clf = pipeline.named_steps["classifier"]

    X_t = preprocessor.transform(X_in)
    pred_contig = int(clf.predict(X_t)[0])
    pred_idx = int(contig_to_label[pred_contig])
    predicted_class = NITROGEN_CLASSES[pred_idx]

    raw_proba = clf.predict_proba(X_t)[0]
    probs = {"LOW": 0.0, "MEDIUM": 0.0, "HIGH": 0.0}
    for col_i, c_contig in enumerate(clf.classes_):
        orig_idx = int(contig_to_label[int(c_contig)])
        probs[NITROGEN_CLASSES[orig_idx]] = round(float(raw_proba[col_i]), 4)

    confidence = round(float(probs[predicted_class]), 4)

    confidence_note_en: Optional[str] = None
    confidence_note_kn: Optional[str] = None
    if selected_mode == "minimal":
        confidence_note_en = (
            "Minimal-input mode (pH, EC, OC, zone only): prediction has lower confidence "
            "due to missing laboratory macronutrient/micronutrient measurements."
        )
        confidence_note_kn = (
            "ಕನಿಷ್ಠ ಮಾಹಿತಿ ವಿಧಾನ (pH, EC, OC, ವಲಯ ಮಾತ್ರ): ಪೋಷಕಾಂಶಗಳ ವಿವರಗಳು ಇಲ್ಲದ ಕಾರಣ "
            "ಅಂದಾಜಿನ ನಿಖರತೆ ಕಡಿಮೆ ಇರುತ್ತದೆ."
        )
    elif missing_full:
        confidence_note_en = (
            f"Some optional parameters ({', '.join(missing_full)}) were not provided and were "
            "median-imputed by the trained pipeline."
        )
        confidence_note_kn = (
            f"ಕೆಲವು ಐಚ್ಛಿಕ ಮಣ್ಣಿನ ಅಂಶಗಳು ({', '.join(missing_full)}) ಲಭ್ಯವಿಲ್ಲದ ಕಾರಣ ಮಾದರಿಯು "
            "ಸರಾಸರಿ ಮೌಲ್ಯವನ್ನು ಬಳಸಿದೆ."
        )

    shap_result = None
    if include_shap:
        shap_result = compute_shap_explanation(
            artifact=artifact,
            input_df=feat_df,
            predicted_class=predicted_class,
            predicted_class_idx=pred_idx,
            include_chart=include_chart,
        )

    return {
        "predicted_status": predicted_class,
        "confidence": confidence,
        "probabilities": probs,
        "model_mode": selected_mode,
        "model_name": artifact["model_name"],
        "model_version": artifact["version"],
        "agro_climatic_zone": zone,
        "low_confidence_warning": selected_mode == "minimal",
        "confidence_note_en": confidence_note_en,
        "confidence_note_kn": confidence_note_kn,
        "shap_explanation": shap_result,
    }
