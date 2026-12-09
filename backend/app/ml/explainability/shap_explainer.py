"""Real SHAP explainability for SoilSense predictions."""

from __future__ import annotations

import base64
import io
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap

from app.ml.preprocessing.pipeline import ALL_ZONES, CATEGORICAL_FEATURES

FEATURE_LABELS: Dict[str, Dict[str, str]] = {
    "OC": {"en": "Organic Carbon (%)", "kn": "ಸಾವಯವ ಇಂಗಾಲ (%)"},
    "pH": {"en": "Soil pH", "kn": "ಮಣ್ಣಿನ pH"},
    "EC": {"en": "Electrical Conductivity (dS/m)", "kn": "ವಿದ್ಯುತ್ ವಾಹಕತೆ (EC)"},
    "P": {"en": "Available Phosphorus (kg/ha)", "kn": "ಲಭ್ಯ ರಂಜಕ (P)"},
    "K": {"en": "Available Potassium (kg/ha)", "kn": "ಲಭ್ಯ ಪೊಟ್ಯಾಶ್ (K)"},
    "S": {"en": "Sulphur (ppm)", "kn": "ಗಂಧಕ (S)"},
    "Zn": {"en": "Zinc (ppm)", "kn": "ಸತು (Zn)"},
    "Fe": {"en": "Iron (ppm)", "kn": "ಕಬ್ಬಿಣ (Fe)"},
    "B": {"en": "Boron (ppm)", "kn": "ಬೋರಾನ್ (B)"},
    "Cu": {"en": "Copper (ppm)", "kn": "ತಾಮ್ರ (Cu)"},
    "Mn": {"en": "Manganese (ppm)", "kn": "ಮ್ಯಾಂಗನೀಸ್ (Mn)"},
    "log1p_S": {"en": "Log Sulphur", "kn": "ಗಂಧಕ (ಲಾಗ್)"},
    "log1p_Zn": {"en": "Log Zinc", "kn": "ಸತು (ಲಾಗ್)"},
    "log1p_Fe": {"en": "Log Iron", "kn": "ಕಬ್ಬಿಣ (ಲಾಗ್)"},
    "log1p_B": {"en": "Log Boron", "kn": "ಬೋರಾನ್ (ಲಾಗ್)"},
    "log1p_Cu": {"en": "Log Copper", "kn": "ತಾಮ್ರ (ಲಾಗ್)"},
    "log1p_Mn": {"en": "Log Manganese", "kn": "ಮ್ಯಾಂಗನೀಸ್ (ಲಾಗ್)"},
    "OC_P_ratio": {"en": "OC : Phosphorus Ratio", "kn": "ಸಾವಯವ ಇಂಗಾಲ : ರಂಜಕ ಅನುಪಾತ"},
    "OC_K_ratio": {"en": "OC : Potassium Ratio", "kn": "ಸಾವಯವ ಇಂಗಾಲ : ಪೊಟ್ಯಾಶ್ ಅನುಪಾತ"},
    "P_K_ratio": {"en": "Phosphorus : Potassium Ratio", "kn": "ರಂಜಕ : ಪೊಟ್ಯಾಶ್ ಅನುಪಾತ"},
    "pH_EC_interaction": {"en": "pH × EC Interaction", "kn": "pH × EC ಸಂಯೋಜನೆ"},
    "pH_deviation": {"en": "pH Deviation from Neutral (7.0)", "kn": "ತಟಸ್ಥ pH (7.0) ವ್ಯತ್ಯಾಸ"},
    "agro_climatic_zone": {"en": "Agro-Climatic Zone", "kn": "ಕೃಷಿ-ಹವಾಮಾನ ವಲಯ"},
}


def compute_shap_explanation(
    artifact: Dict[str, Any],
    input_df: pd.DataFrame,
    predicted_class: str,
    predicted_class_idx: int,
    include_chart: bool = False,
) -> Dict[str, Any]:
    """Compute real SHAP feature attributions for a single prediction."""
    pipeline = artifact["pipeline"]
    model_name = artifact["model_name"]
    numeric_features: List[str] = artifact["numeric_features"]
    contig_to_label: Dict[int, int] = artifact["contig_to_label"]
    label_to_contig = {v: k for k, v in contig_to_label.items()}

    preprocessor = pipeline.named_steps["preprocessor"]
    clf = pipeline.named_steps["classifier"]

    X_t = preprocessor.transform(input_df[numeric_features + CATEGORICAL_FEATURES])
    feature_names_out = list(numeric_features) + [f"zone_{z}" for z in ALL_ZONES]

    # Target class index in classifier's internal contiguous space
    target_contig = label_to_contig.get(predicted_class_idx, 0)

    if model_name in {"random_forest", "xgboost"}:
        explainer = shap.TreeExplainer(clf)
        sv = explainer.shap_values(X_t)
        if isinstance(sv, list):
            # Old shap multi-class list: [class0_arr, class1_arr, ...]
            vals = np.asarray(sv[target_contig])[0]
        else:
            sv_arr = np.asarray(sv)
            if sv_arr.ndim == 3:
                # (n_samples, n_features, n_classes)
                vals = sv_arr[0, :, target_contig]
            elif sv_arr.ndim == 2:
                # Binary classifier: sv_arr is for class 1 (positive class)
                vals = sv_arr[0] if target_contig == 1 else -sv_arr[0]
            else:
                vals = sv_arr.ravel()
    else:
        # LogisticRegression: compute linear attribution directly from coef_ * X_t
        # (equivalent to LinearExplainer with zero-mean standardized features)
        if hasattr(clf, "coef_"):
            coefs = clf.coef_
            if coefs.shape[0] == 1:
                w = coefs[0] if target_contig == 1 else -coefs[0]
            else:
                w = coefs[target_contig]
            vals = (X_t[0] * w).astype(float)
        else:
            vals = np.zeros(X_t.shape[1], dtype=float)

    # Aggregate one-hot zone features into single agro_climatic_zone
    n_num = len(numeric_features)
    aggregated: List[Dict[str, Any]] = []
    for i, fname in enumerate(numeric_features):
        raw_val = input_df[fname].iloc[0] if fname in input_df.columns else None
        val_float = None if pd.isna(raw_val) else round(float(raw_val), 4)
        s_val = float(vals[i])
        labels = FEATURE_LABELS.get(fname, {"en": fname, "kn": fname})
        aggregated.append({
            "feature": fname,
            "label_en": labels["en"],
            "label_kn": labels["kn"],
            "value": val_float,
            "shap_value": round(s_val, 4),
            "abs_shap": abs(s_val),
            "direction": "increases" if s_val >= 0 else "decreases",
        })

    zone_shap = float(np.sum(vals[n_num:]))
    zone_val = str(input_df["agro_climatic_zone"].iloc[0])
    z_labels = FEATURE_LABELS["agro_climatic_zone"]
    aggregated.append({
        "feature": "agro_climatic_zone",
        "label_en": z_labels["en"],
        "label_kn": z_labels["kn"],
        "value": zone_val,
        "shap_value": round(zone_shap, 4),
        "abs_shap": abs(zone_shap),
        "direction": "increases" if zone_shap >= 0 else "decreases",
    })

    # Sort by absolute SHAP magnitude
    aggregated.sort(key=lambda d: d["abs_shap"], reverse=True)
    top_factors = aggregated[:8]
    factors_increasing = [f for f in aggregated if f["shap_value"] > 0][:5]
    factors_decreasing = [f for f in aggregated if f["shap_value"] < 0][:5]

    # Build bilingual plain-language summary
    top3_en = ", ".join(f"{f['label_en']} ({'+' if f['shap_value'] >= 0 else ''}{f['shap_value']:.3f})" for f in top_factors[:3])
    top3_kn = ", ".join(f"{f['label_kn']} ({'+' if f['shap_value'] >= 0 else ''}{f['shap_value']:.3f})" for f in top_factors[:3])

    summary_en = (
        f"The model predicted {predicted_class} nitrogen status primarily driven by: {top3_en}."
    )
    status_kn_map = {"LOW": "ಕಡಿಮೆ (LOW)", "MEDIUM": "ಮಧ್ಯಮ (MEDIUM)", "HIGH": "ಹೆಚ್ಚು (HIGH)"}
    summary_kn = (
        f"ಮಾದರಿಯು ಮಣ್ಣಿನ ಸಾರಜನಕ ಸ್ಥಿತಿಯನ್ನು {status_kn_map.get(predicted_class, predicted_class)} ಎಂದು ಅಂದಾಜಿಸಿದೆ. "
        f"ಪ್ರಮುಖ ಪ್ರಭಾವ ಬೀರಿದ ಅಂಶಗಳು: {top3_kn}."
    )

    chart_b64 = None
    if include_chart:
        chart_b64 = _render_shap_bar_chart(top_factors, predicted_class)

    return {
        "predicted_class": predicted_class,
        "top_factors": top_factors,
        "factors_increasing": factors_increasing,
        "factors_decreasing": factors_decreasing,
        "summary_en": summary_en,
        "summary_kn": summary_kn,
        "chart_base64": chart_b64,
    }


def _render_shap_bar_chart(top_factors: List[Dict[str, Any]], predicted_class: str) -> str:
    """Render a clean horizontal SHAP bar chart as base64 PNG."""
    factors = list(reversed(top_factors[:8]))
    labels = [f["label_en"] for f in factors]
    values = [f["shap_value"] for f in factors]
    colors = ["#2e7d32" if v >= 0 else "#c62828" for v in values]

    fig, ax = plt.subplots(figsize=(6.5, 3.6), dpi=130)
    ax.barh(labels, values, color=colors)
    ax.axvline(0, color="#475569", linewidth=0.9)
    ax.set_xlabel(f"SHAP contribution toward {predicted_class}")
    ax.set_title("Top Soil Factors Explaining Nitrogen Prediction")
    plt.tight_layout()

    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("ascii")
