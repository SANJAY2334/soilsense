"""Unit tests for data preprocessing, nitrogen labelling, ML inference, and SHAP."""

import pandas as pd
from app.ml.inference.predictor import predict_nitrogen
from app.ml.preprocessing.pipeline import (
    classify_nitrogen,
    clean_and_validate,
    engineer_features,
    standardize_columns,
)


def test_nitrogen_classification_thresholds():
    assert classify_nitrogen(279.9) == "LOW"
    assert classify_nitrogen(280.0) == "MEDIUM"
    assert classify_nitrogen(560.0) == "MEDIUM"
    assert classify_nitrogen(560.1) == "HIGH"


def test_preprocessing_cleaning_and_deduplication():
    raw = pd.DataFrame([
        {"soilsampleid": "S1", "taluku": "CHALLAKERE", "avl_n": 150, "avl_p": 20, "avl_k": 150, "avl_oc": 0.4, "ph": 7.2, "ec": 0.2},
        {"soilsampleid": "S1", "taluku": "CHALLAKERE", "avl_n": 150, "avl_p": 20, "avl_k": 150, "avl_oc": 0.4, "ph": 7.2, "ec": 0.2},
        {"soilsampleid": "S2", "taluku": "Hosadurga", "avl_n": 0, "avl_p": 20, "avl_k": 150, "avl_oc": 0.4, "ph": 7.2, "ec": 0.2},
        {"soilsampleid": "S3", "taluku": "Hiriyuru", "avl_n": 320, "avl_p": 30, "avl_k": 210, "avl_oc": 0.72, "ph": 99.0, "ec": 0.3},
    ])
    std = standardize_columns(raw)
    cleaned, report = clean_and_validate(std, require_nitrogen=True)
    assert report["duplicate_sample_ids_removed"] == 1
    assert report["missing_or_zero_nitrogen_count"] == 1
    # S3 has pH=99.0 -> nulled -> dropped by core minimal check
    assert len(cleaned) == 1
    assert cleaned.iloc[0]["district"] == "Chitradurga"
    assert cleaned.iloc[0]["nitrogen_status"] == "LOW"

    feats = engineer_features(cleaned)
    assert "OC_P_ratio" in feats.columns
    assert "pH_EC_interaction" in feats.columns


def test_full_and_minimal_ml_inference_with_shap():
    full = predict_nitrogen(
        {
            "district": "Chitradurga",
            "taluk": "Hosadurga",
            "P": 24.0,
            "K": 180.0,
            "OC": 0.38,
            "pH": 7.3,
            "EC": 0.22,
            "S": 15.0,
            "Zn": 0.6,
            "Fe": 4.0,
            "B": 0.3,
            "Cu": 0.8,
            "Mn": 3.0,
        },
        mode="full",
        include_shap=True,
    )
    assert full["predicted_status"] in {"LOW", "MEDIUM", "HIGH"}
    assert 0.0 <= full["confidence"] <= 1.0
    assert full["model_mode"] == "full"
    assert full["low_confidence_warning"] is False
    assert len(full["shap_explanation"]["top_factors"]) > 0

    minimal = predict_nitrogen(
        {"district": "Mandya", "OC": 0.72, "pH": 6.1, "EC": 0.4},
        mode="auto",
        include_shap=True,
    )
    assert minimal["model_mode"] == "minimal"
    assert minimal["low_confidence_warning"] is True
    assert minimal["confidence_note_en"] is not None
    assert len(minimal["shap_explanation"]["top_factors"]) > 0
