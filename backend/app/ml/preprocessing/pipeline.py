"""Data ingestion, validation, cleaning, and feature engineering pipeline for SoilSense."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import numpy as np
import pandas as pd

from app.core.config import settings
from app.core.karnataka_zones import AGRO_CLIMATIC_ZONES, resolve_agro_climatic_zone

NITROGEN_CLASSES = ["LOW", "MEDIUM", "HIGH"]

PHYSICAL_BOUNDS: Dict[str, Tuple[float, float]] = {
    "N": (0.01, 2000.0),
    "P": (0.0, 500.0),
    "K": (0.0, 2000.0),
    "OC": (0.001, 10.0),
    "pH": (3.0, 11.0),
    "EC": (0.0, 20.0),
    "S": (0.0, 500.0),
    "Zn": (0.0, 100.0),
    "Fe": (0.0, 500.0),
    "B": (0.0, 50.0),
    "Cu": (0.0, 100.0),
    "Mn": (0.0, 500.0),
}

SOIL_NUMERIC_COLUMNS: List[str] = [
    "N", "P", "K", "OC", "pH", "EC", "S", "Zn", "Fe", "B", "Cu", "Mn"
]

FULL_NUMERIC_FEATURES: List[str] = [
    "P", "K", "OC", "pH", "EC", "S", "Zn", "Fe", "B", "Cu", "Mn",
    "log1p_S", "log1p_Zn", "log1p_Fe", "log1p_B", "log1p_Cu", "log1p_Mn",
    "OC_P_ratio", "OC_K_ratio", "P_K_ratio", "pH_EC_interaction", "pH_deviation",
]

MINIMAL_NUMERIC_FEATURES: List[str] = [
    "pH", "EC", "OC", "pH_EC_interaction", "pH_deviation",
]

CATEGORICAL_FEATURES: List[str] = ["agro_climatic_zone"]
ALL_ZONES: List[str] = list(AGRO_CLIMATIC_ZONES.keys())


def classify_nitrogen(n_kg_ha: float) -> str:
    """Classify available soil nitrogen (kg/ha) per Subbiah & Asija / SHC standard."""
    if n_kg_ha < 280.0:
        return "LOW"
    if n_kg_ha <= 560.0:
        return "MEDIUM"
    return "HIGH"


def load_raw_dataset(file_path: Path) -> pd.DataFrame:
    """Load CSV or Excel soil health card dataset."""
    suffix = file_path.suffix.lower()
    if suffix == ".csv":
        return pd.read_csv(file_path, low_memory=False)
    if suffix in {".xlsx", ".xls"}:
        return pd.read_excel(file_path)
    raise ValueError(f"Unsupported file format: {suffix}. Expected .csv or .xlsx")


def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Map heterogeneous SHC / NFSM column names to canonical SoilSense schema."""
    df = df.copy()
    # Strip whitespace and lowercase for matching
    col_map_lower = {str(c).strip().lower(): c for c in df.columns}

    def pick(*candidates: str) -> pd.Series:
        for cand in candidates:
            if cand in col_map_lower:
                return df[col_map_lower[cand]]
        return pd.Series([np.nan] * len(df), index=df.index)

    out = pd.DataFrame(index=df.index)
    out["sample_id"] = pick("sample_id", "soilsampleid", "sampleid", "id")
    out["district"] = pick("district", "district_name", "dist")
    out["taluk"] = pick("taluk", "taluku", "taluka", "block")
    out["village"] = pick("village", "villagename", "village_name")
    out["latitude"] = pd.to_numeric(pick("latitude", "lat"), errors="coerce")
    out["longitude"] = pd.to_numeric(pick("longitude", "lon", "lng"), errors="coerce")

    # Prefer avl_* columns when both raw and avl_* exist (as in NFSM Chitradurga)
    out["N"] = pd.to_numeric(pick("avl_n", "n", "nitrogen", "available_nitrogen"), errors="coerce")
    out["P"] = pd.to_numeric(pick("avl_p", "p", "phosphorus", "available_phosphorus", "p2o5"), errors="coerce")
    out["K"] = pd.to_numeric(pick("avl_k", "k", "potassium", "available_potassium", "k2o"), errors="coerce")
    out["OC"] = pd.to_numeric(pick("avl_oc", "oc", "organic_carbon", "organic carbon"), errors="coerce")
    out["pH"] = pd.to_numeric(pick("ph", "soil_ph"), errors="coerce")
    out["EC"] = pd.to_numeric(pick("ec", "electrical_conductivity"), errors="coerce")
    out["S"] = pd.to_numeric(pick("avl_s", "s", "sulphur", "sulfur"), errors="coerce")
    out["Zn"] = pd.to_numeric(pick("avl_zn", "zn", "zinc"), errors="coerce")
    out["Fe"] = pd.to_numeric(pick("avl_fe", "fe", "iron"), errors="coerce")
    out["B"] = pd.to_numeric(pick("avl_b", "b", "boron"), errors="coerce")
    out["Cu"] = pd.to_numeric(pick("avl_cu", "cu", "copper"), errors="coerce")
    out["Mn"] = pd.to_numeric(pick("avl_mn", "mn", "manganese"), errors="coerce")

    # Normalize location strings
    out["taluk"] = (
        out["taluk"]
        .astype(str)
        .str.strip()
        .replace({"nan": np.nan, "N/A": np.nan, "None": np.nan, "": np.nan})
    )
    out["taluk"] = out["taluk"].apply(lambda x: x.title() if isinstance(x, str) else x)

    out["district"] = (
        out["district"]
        .astype(str)
        .str.strip()
        .replace({"nan": np.nan, "N/A": np.nan, "None": np.nan, "": np.nan})
    )
    # Infer Chitradurga when taluk belongs to Chitradurga and district is absent
    chitradurga_taluks = {"Challakere", "Chitradurga", "Hiriyuru", "Hiriyur", "Holalkere", "Hosadurga", "Molakalmuru"}
    mask_infer = out["district"].isna() & out["taluk"].isin(chitradurga_taluks)
    out.loc[mask_infer, "district"] = "Chitradurga"
    out["district"] = out["district"].fillna("Unknown")

    out["village"] = (
        out["village"]
        .astype(str)
        .str.strip()
        .replace({"nan": np.nan, "N/A": np.nan, "None": np.nan, "": np.nan})
        .fillna("Unknown")
    )

    out["agro_climatic_zone"] = [
        resolve_agro_climatic_zone(d, t)
        for d, t in zip(out["district"], out["taluk"])
    ]
    return out


def clean_and_validate(df: pd.DataFrame, require_nitrogen: bool = True) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Validate units/bounds, remove duplicates & zero/missing N, and build quality report."""
    report: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "raw_row_count": int(len(df)),
        "duplicate_sample_ids_removed": 0,
        "duplicate_rows_removed": 0,
        "missing_or_zero_nitrogen_count": 0,
        "abnormal_values_nulled": {},
        "missing_core_minimal_removed": 0,
        "iqr_outlier_counts": {},
        "cleaned_row_count": 0,
        "class_distribution": {},
        "district_distribution": {},
        "taluk_distribution": {},
    }

    work = df.copy()

    # 1. Duplicate detection
    if "sample_id" in work.columns and work["sample_id"].notna().any():
        before = len(work)
        non_null_id = work["sample_id"].notna()
        dedup_id = work[non_null_id].drop_duplicates(subset=["sample_id"], keep="first")
        work = pd.concat([dedup_id, work[~non_null_id]], ignore_index=True)
        report["duplicate_sample_ids_removed"] = int(before - len(work))

    before_exact = len(work)
    work = work.drop_duplicates(
        subset=["district", "taluk", "village", "N", "P", "K", "OC", "pH", "EC"],
        keep="first",
    ).reset_index(drop=True)
    report["duplicate_rows_removed"] = int(before_exact - len(work))

    # 2. Missing or zero Nitrogen
    if require_nitrogen:
        invalid_n = work["N"].isna() | (work["N"] <= 0)
        report["missing_or_zero_nitrogen_count"] = int(invalid_n.sum())
        work = work[~invalid_n].reset_index(drop=True)

    # 3. Physical/unit bounds validation
    for col, (low, high) in PHYSICAL_BOUNDS.items():
        if col not in work.columns:
            continue
        if col == "N" and not require_nitrogen:
            continue
        out_of_bounds = work[col].notna() & ((work[col] < low) | (work[col] > high))
        count = int(out_of_bounds.sum())
        if count > 0:
            report["abnormal_values_nulled"][col] = count
            work.loc[out_of_bounds, col] = np.nan

    if require_nitrogen:
        # Drop any rows where N became NaN after bounds check
        work = work[work["N"].notna()].reset_index(drop=True)

    # 4. Require core minimal inputs (pH, EC, OC)
    before_min = len(work)
    work = work.dropna(subset=["pH", "EC", "OC"]).reset_index(drop=True)
    report["missing_core_minimal_removed"] = int(before_min - len(work))

    # 5. Outlier analysis (IQR) for reporting
    for col in SOIL_NUMERIC_COLUMNS:
        series = work[col].dropna()
        if len(series) >= 10:
            q1, q3 = series.quantile(0.25), series.quantile(0.75)
            iqr = q3 - q1
            outliers = ((series < (q1 - 1.5 * iqr)) | (series > (q3 + 1.5 * iqr))).sum()
            report["iqr_outlier_counts"][col] = int(outliers)

    # 6. Target label
    if require_nitrogen:
        work["nitrogen_status"] = work["N"].apply(classify_nitrogen)
        report["class_distribution"] = work["nitrogen_status"].value_counts().to_dict()

    report["cleaned_row_count"] = int(len(work))
    report["district_distribution"] = work["district"].value_counts().head(35).to_dict()
    report["taluk_distribution"] = work["taluk"].fillna("Unknown").value_counts().head(35).to_dict()

    return work, report


def engineer_features(df: pd.DataFrame) -> pd.DataFrame:
    """Create engineered soil chemical ratios, log-micronutrients, and pH-EC interactions."""
    out = df.copy()
    for col in ["S", "Zn", "Fe", "B", "Cu", "Mn"]:
        vals = pd.to_numeric(out[col], errors="coerce").clip(lower=0.0)
        out[f"log1p_{col}"] = np.log1p(vals)

    oc = pd.to_numeric(out["OC"], errors="coerce").clip(lower=0.0)
    p_val = pd.to_numeric(out["P"], errors="coerce").clip(lower=0.0)
    k_val = pd.to_numeric(out["K"], errors="coerce").clip(lower=0.0)
    ph = pd.to_numeric(out["pH"], errors="coerce")
    ec = pd.to_numeric(out["EC"], errors="coerce").clip(lower=0.0)

    out["OC_P_ratio"] = oc / (p_val + 1.0)
    out["OC_K_ratio"] = oc / (k_val + 1.0)
    out["P_K_ratio"] = p_val / (k_val + 1.0)
    out["pH_EC_interaction"] = ph * ec
    out["pH_deviation"] = (ph - 7.0).abs()
    return out


def run_preprocessing_pipeline(
    raw_path: Path | None = None,
    cleaned_out: Path | None = None,
    features_out: Path | None = None,
    report_out: Path | None = None,
) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Execute the end-to-end preprocessing pipeline and persist outputs."""
    raw_path = raw_path or (settings.RAW_DATA_DIR / "karnataka_nfsm_shc.csv")
    cleaned_out = cleaned_out or (settings.PROCESSED_DATA_DIR / "shc_cleaned.csv")
    features_out = features_out or (settings.PROCESSED_DATA_DIR / "shc_features.csv")
    report_out = report_out or (settings.METADATA_DIR / "data_quality_report.json")

    cleaned_out.parent.mkdir(parents=True, exist_ok=True)
    features_out.parent.mkdir(parents=True, exist_ok=True)
    report_out.parent.mkdir(parents=True, exist_ok=True)

    raw_df = load_raw_dataset(raw_path)
    std_df = standardize_columns(raw_df)
    cleaned_df, report = clean_and_validate(std_df, require_nitrogen=True)
    feat_df = engineer_features(cleaned_df)

    cleaned_df.to_csv(cleaned_out, index=False)
    feat_df.to_csv(features_out, index=False)
    report["source_file"] = str(raw_path.name)
    report["cleaned_file"] = str(cleaned_out.name)
    report["features_file"] = str(features_out.name)
    report_out.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return feat_df, report
