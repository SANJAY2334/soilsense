"""Reproducible ML training, geographic & stratified evaluation, and imbalance study."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from imblearn.over_sampling import SMOTE
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_fscore_support,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.utils.class_weight import compute_sample_weight
from xgboost import XGBClassifier

from app.core.config import settings
from app.ml.preprocessing.pipeline import (
    ALL_ZONES,
    CATEGORICAL_FEATURES,
    FULL_NUMERIC_FEATURES,
    MINIMAL_NUMERIC_FEATURES,
    NITROGEN_CLASSES,
)

CLASS_TO_IDX = {c: i for i, c in enumerate(NITROGEN_CLASSES)}
IDX_TO_CLASS = {i: c for i, c in enumerate(NITROGEN_CLASSES)}


def oc_rule_baseline_predict(df: pd.DataFrame) -> np.ndarray:
    """Standard Soil Health Card Organic Carbon heuristic baseline."""
    oc = pd.to_numeric(df["OC"], errors="coerce").fillna(0.0)
    preds = np.where(oc < 0.5, "LOW", np.where(oc <= 0.75, "MEDIUM", "HIGH"))
    return np.array([CLASS_TO_IDX[p] for p in preds], dtype=int)


def build_preprocessor(numeric_cols: List[str]) -> ColumnTransformer:
    """Create leak-free imputation + scaling + one-hot encoding transformer."""
    num_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="median")),
        ("scaler", StandardScaler()),
    ])
    cat_pipe = Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("ohe", OneHotEncoder(categories=[ALL_ZONES], handle_unknown="ignore", sparse_output=False)),
    ])
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, numeric_cols),
            ("cat", cat_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def geographic_split(
    df: pd.DataFrame,
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, str]:
    """Split by district (or taluk if single district) into ~70% train / 15% val / 15% test."""
    n_districts = df["district"].nunique()
    if n_districts >= 3:
        group_col = "district"
    else:
        group_col = "taluk"

    groups = df[group_col].fillna("Unknown").value_counts()
    group_names = list(groups.index)
    rng = np.random.default_rng(seed)
    rng.shuffle(group_names)

    total = len(df)
    train_groups, val_groups, test_groups = [], [], []
    train_count, val_count = 0, 0

    for g in group_names:
        cnt = int(groups[g])
        if train_count < 0.68 * total and len(train_groups) < max(1, len(group_names) - 2):
            train_groups.append(g)
            train_count += cnt
        elif val_count < 0.16 * total and len(val_groups) < max(1, len(group_names) - len(train_groups) - 1):
            val_groups.append(g)
            val_count += cnt
        else:
            test_groups.append(g)

    if not val_groups or not test_groups:
        # Fallback if very few groups
        train_groups = group_names[:-2]
        val_groups = [group_names[-2]]
        test_groups = [group_names[-1]]

    g_series = df[group_col].fillna("Unknown")
    train_df = df[g_series.isin(train_groups)].reset_index(drop=True)
    val_df = df[g_series.isin(val_groups)].reset_index(drop=True)
    test_df = df[g_series.isin(test_groups)].reset_index(drop=True)
    return train_df, val_df, test_df, group_col


def stratified_split(
    df: pd.DataFrame,
    seed: int = 42,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Conventional 70/15/15 stratified split for comparison against geographic split."""
    y = df["nitrogen_status"]
    # Handle rare class with <3 samples gracefully
    vc = y.value_counts()
    strat_y = y if vc.min() >= 3 else None

    train_df, temp_df = train_test_split(
        df, test_size=0.30, random_state=seed, stratify=strat_y
    )
    strat_temp = temp_df["nitrogen_status"] if temp_df["nitrogen_status"].value_counts().min() >= 2 else None
    val_df, test_df = train_test_split(
        temp_df, test_size=0.50, random_state=seed, stratify=strat_temp
    )
    return (
        train_df.reset_index(drop=True),
        val_df.reset_index(drop=True),
        test_df.reset_index(drop=True),
    )


def evaluate_predictions(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_proba: np.ndarray | None = None,
) -> Dict[str, Any]:
    """Compute accuracy, macro-F1, per-class precision/recall, confusion matrix, ROC-AUC."""
    labels = [0, 1, 2]
    acc = float(accuracy_score(y_true, y_pred))
    present_labels = sorted(set(y_true) | set(y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, labels=present_labels, average="macro", zero_division=0))

    prec, rec, f1, sup = precision_recall_fscore_support(
        y_true, y_pred, labels=labels, zero_division=0
    )
    per_class = {}
    for idx, cls_name in IDX_TO_CLASS.items():
        per_class[cls_name] = {
            "precision": round(float(prec[idx]), 4),
            "recall": round(float(rec[idx]), 4),
            "f1": round(float(f1[idx]), 4),
            "support": int(sup[idx]),
        }

    cm = confusion_matrix(y_true, y_pred, labels=labels).tolist()

    roc_auc = None
    if y_proba is not None:
        unique_true = np.unique(y_true)
        if len(unique_true) == 2 and y_proba.shape[1] >= 2:
            pos_idx = int(unique_true[1])
            try:
                roc_auc = round(float(roc_auc_score(y_true == pos_idx, y_proba[:, pos_idx])), 4)
            except ValueError:
                roc_auc = None
        elif len(unique_true) > 2:
            try:
                roc_auc = round(float(roc_auc_score(y_true, y_proba, multi_class="ovr", average="macro")), 4)
            except ValueError:
                roc_auc = None

    return {
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "low_recall": per_class["LOW"]["recall"],
        "per_class": per_class,
        "confusion_matrix": cm,
        "confusion_matrix_labels": NITROGEN_CLASSES,
        "roc_auc": roc_auc,
    }


def _align_proba(raw_proba: np.ndarray, model_classes: np.ndarray) -> np.ndarray:
    """Align model predict_proba output to fixed 3-class [LOW, MEDIUM, HIGH] columns."""
    aligned = np.zeros((raw_proba.shape[0], len(NITROGEN_CLASSES)), dtype=float)
    for col_i, cls_idx in enumerate(model_classes):
        aligned[:, int(cls_idx)] = raw_proba[:, col_i]
    return aligned


def _fit_and_eval_model(
    model_name: str,
    estimator_factory,
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    X_eval: pd.DataFrame,
    y_eval: np.ndarray,
    numeric_cols: List[str],
    imbalance_mode: str = "class_weight",
) -> Tuple[Pipeline, Dict[str, Any]]:
    """Fit preprocessor + classifier (with optional SMOTE inside train fold) and evaluate."""
    preprocessor = build_preprocessor(numeric_cols)
    X_train_t = preprocessor.fit_transform(X_train)
    X_eval_t = preprocessor.transform(X_eval)

    y_fit = y_train.copy()
    X_fit = X_train_t

    if imbalance_mode == "smote":
        unique, counts = np.unique(y_fit, return_counts=True)
        if len(unique) >= 2 and counts.min() >= 6:
            k_neighbors = min(5, int(counts.min()) - 1)
            smote = SMOTE(random_state=42, k_neighbors=k_neighbors)
            X_fit, y_fit = smote.fit_resample(X_fit, y_fit)

    # Remap contiguous labels for XGBoost if a class (e.g. HIGH) is absent in y_fit
    unique_fit = np.unique(y_fit)
    label_to_contig = {int(c): i for i, c in enumerate(unique_fit)}
    contig_to_label = {i: int(c) for i, c in enumerate(unique_fit)}
    y_fit_contig = np.array([label_to_contig[int(c)] for c in y_fit], dtype=int)

    clf = estimator_factory(imbalance_mode=imbalance_mode, num_classes=len(unique_fit))

    fit_kwargs: Dict[str, Any] = {}
    if imbalance_mode == "class_weight" and model_name == "xgboost":
        fit_kwargs["sample_weight"] = compute_sample_weight("balanced", y_fit_contig)

    clf.fit(X_fit, y_fit_contig, **fit_kwargs)

    pred_contig = clf.predict(X_eval_t)
    y_pred = np.array([contig_to_label[int(c)] for c in pred_contig], dtype=int)

    raw_proba = clf.predict_proba(X_eval_t)
    orig_classes = np.array([contig_to_label[int(c)] for c in clf.classes_], dtype=int)
    y_proba = _align_proba(raw_proba, orig_classes)

    metrics = evaluate_predictions(y_eval, y_pred, y_proba)

    # Wrap into a single inference artifact dict/pipeline
    full_pipeline = Pipeline([
        ("preprocessor", preprocessor),
        ("classifier", clf),
    ])
    full_pipeline._soilsense_contig_to_label = contig_to_label  # type: ignore[attr-defined]
    return full_pipeline, metrics


def _make_estimator(model_name: str, imbalance_mode: str, num_classes: int):
    cw = "balanced" if imbalance_mode == "class_weight" else None
    if model_name == "logistic_regression":
        return LogisticRegression(max_iter=1000, class_weight=cw, random_state=42)
    if model_name == "random_forest":
        return RandomForestClassifier(
            n_estimators=200,
            max_depth=14,
            min_samples_leaf=3,
            class_weight=cw,
            random_state=42,
            n_jobs=-1,
        )
    if model_name == "xgboost":
        obj = "binary:logistic" if num_classes == 2 else "multi:softprob"
        return XGBClassifier(
            n_estimators=200,
            max_depth=5,
            learning_rate=0.06,
            subsample=0.85,
            colsample_bytree=0.85,
            objective=obj,
            eval_metric="logloss" if num_classes == 2 else "mlogloss",
            random_state=42,
            n_jobs=-1,
        )
    raise ValueError(f"Unknown model: {model_name}")


def run_cross_validation(
    df: pd.DataFrame,
    numeric_cols: List[str],
    model_name: str = "xgboost",
    imbalance_mode: str = "class_weight",
    n_splits: int = 5,
) -> Dict[str, Any]:
    """Run 5-fold stratified CV for additional stability metrics."""
    y = np.array([CLASS_TO_IDX[c] for c in df["nitrogen_status"]], dtype=int)
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=42)
    accs, f1s, low_recs = [], [], []

    for tr_idx, va_idx in skf.split(df, y):
        tr_df, va_df = df.iloc[tr_idx], df.iloc[va_idx]
        _, m = _fit_and_eval_model(
            model_name,
            lambda imbalance_mode, num_classes: _make_estimator(model_name, imbalance_mode, num_classes),
            tr_df[numeric_cols + CATEGORICAL_FEATURES],
            y[tr_idx],
            va_df[numeric_cols + CATEGORICAL_FEATURES],
            y[va_idx],
            numeric_cols,
            imbalance_mode=imbalance_mode,
        )
        accs.append(m["accuracy"])
        f1s.append(m["macro_f1"])
        low_recs.append(m["low_recall"])

    return {
        "folds": n_splits,
        "mean_accuracy": round(float(np.mean(accs)), 4),
        "std_accuracy": round(float(np.std(accs)), 4),
        "mean_macro_f1": round(float(np.mean(f1s)), 4),
        "std_macro_f1": round(float(np.std(f1s)), 4),
        "mean_low_recall": round(float(np.mean(low_recs)), 4),
    }


def train_and_evaluate(features_path: Path | None = None) -> Dict[str, Any]:
    """Run full experimental plan: geographic vs stratified, imbalance study, full vs minimal."""
    features_path = features_path or (settings.PROCESSED_DATA_DIR / "shc_features.csv")
    df = pd.read_csv(features_path)
    settings.MODELS_DIR.mkdir(parents=True, exist_ok=True)
    settings.METADATA_DIR.mkdir(parents=True, exist_ok=True)

    train_geo, val_geo, test_geo, split_group_col = geographic_split(df)
    train_strat, val_strat, test_strat = stratified_split(df)

    y_tr_geo = np.array([CLASS_TO_IDX[c] for c in train_geo["nitrogen_status"]], dtype=int)
    y_va_geo = np.array([CLASS_TO_IDX[c] for c in val_geo["nitrogen_status"]], dtype=int)
    y_te_geo = np.array([CLASS_TO_IDX[c] for c in test_geo["nitrogen_status"]], dtype=int)

    y_tr_str = np.array([CLASS_TO_IDX[c] for c in train_strat["nitrogen_status"]], dtype=int)
    y_te_str = np.array([CLASS_TO_IDX[c] for c in test_strat["nitrogen_status"]], dtype=int)

    # 1. OC-rating Rule Baseline
    oc_val_pred = oc_rule_baseline_predict(val_geo)
    oc_test_pred = oc_rule_baseline_predict(test_geo)
    oc_strat_pred = oc_rule_baseline_predict(test_strat)

    results: Dict[str, Any] = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": int(len(df)),
        "geographic_split": {
            "group_column": split_group_col,
            "train_groups": sorted(train_geo[split_group_col].dropna().unique().tolist()),
            "val_groups": sorted(val_geo[split_group_col].dropna().unique().tolist()),
            "test_groups": sorted(test_geo[split_group_col].dropna().unique().tolist()),
            "train_rows": int(len(train_geo)),
            "val_rows": int(len(val_geo)),
            "test_rows": int(len(test_geo)),
        },
        "baseline_oc_rule": {
            "geo_val": evaluate_predictions(y_va_geo, oc_val_pred),
            "geo_test": evaluate_predictions(y_te_geo, oc_test_pred),
            "stratified_test": evaluate_predictions(y_te_str, oc_strat_pred),
        },
        "full_feature_models": {},
        "minimal_feature_models": {},
        "imbalance_study": {},
        "cross_validation": {},
    }

    # 2. Imbalance Study on Full Feature Set (Geographic Validation)
    for imb in ["none", "class_weight", "smote"]:
        results["imbalance_study"][imb] = {}
        for m_name in ["logistic_regression", "random_forest", "xgboost"]:
            _, m_val = _fit_and_eval_model(
                m_name,
                lambda imbalance_mode, num_classes, mn=m_name: _make_estimator(mn, imbalance_mode, num_classes),
                train_geo[FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
                y_tr_geo,
                val_geo[FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
                y_va_geo,
                FULL_NUMERIC_FEATURES,
                imbalance_mode=imb,
            )
            results["imbalance_study"][imb][m_name] = m_val

    # 3. Full Feature Model Comparison (using class_weight by default, plus best imbalance)
    best_full_score = -1.0
    best_full_name = ""
    best_full_imb = "class_weight"
    best_full_pipeline = None

    for m_name in ["logistic_regression", "random_forest", "xgboost"]:
        # Pick best imbalance mode on validation macro_f1 for this model
        best_imb_for_m = max(
            ["none", "class_weight", "smote"],
            key=lambda imb: (
                results["imbalance_study"][imb][m_name]["macro_f1"],
                results["imbalance_study"][imb][m_name]["low_recall"],
            ),
        )
        pipe_geo, test_geo_metrics = _fit_and_eval_model(
            m_name,
            lambda imbalance_mode, num_classes, mn=m_name: _make_estimator(mn, imbalance_mode, num_classes),
            train_geo[FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_tr_geo,
            test_geo[FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_te_geo,
            FULL_NUMERIC_FEATURES,
            imbalance_mode=best_imb_for_m,
        )
        _, test_strat_metrics = _fit_and_eval_model(
            m_name,
            lambda imbalance_mode, num_classes, mn=m_name: _make_estimator(mn, imbalance_mode, num_classes),
            train_strat[FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_tr_str,
            test_strat[FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_te_str,
            FULL_NUMERIC_FEATURES,
            imbalance_mode=best_imb_for_m,
        )
        val_m = results["imbalance_study"][best_imb_for_m][m_name]
        results["full_feature_models"][m_name] = {
            "imbalance_strategy": best_imb_for_m,
            "geo_val": val_m,
            "geo_test": test_geo_metrics,
            "stratified_test": test_strat_metrics,
        }

        score = val_m["macro_f1"] + 0.2 * val_m["low_recall"]
        if score > best_full_score:
            best_full_score = score
            best_full_name = m_name
            best_full_imb = best_imb_for_m
            best_full_pipeline = pipe_geo

    # 4. Minimal Input Feature Set (pH, EC, OC, agro_climatic_zone)
    best_min_score = -1.0
    best_min_name = ""
    best_min_pipeline = None

    for m_name in ["logistic_regression", "random_forest", "xgboost"]:
        pipe_val, val_m = _fit_and_eval_model(
            m_name,
            lambda imbalance_mode, num_classes, mn=m_name: _make_estimator(mn, imbalance_mode, num_classes),
            train_geo[MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_tr_geo,
            val_geo[MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_va_geo,
            MINIMAL_NUMERIC_FEATURES,
            imbalance_mode="class_weight",
        )
        pipe_geo, test_geo_m = _fit_and_eval_model(
            m_name,
            lambda imbalance_mode, num_classes, mn=m_name: _make_estimator(mn, imbalance_mode, num_classes),
            train_geo[MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_tr_geo,
            test_geo[MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_te_geo,
            MINIMAL_NUMERIC_FEATURES,
            imbalance_mode="class_weight",
        )
        _, test_strat_m = _fit_and_eval_model(
            m_name,
            lambda imbalance_mode, num_classes, mn=m_name: _make_estimator(mn, imbalance_mode, num_classes),
            train_strat[MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_tr_str,
            test_strat[MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES],
            y_te_str,
            MINIMAL_NUMERIC_FEATURES,
            imbalance_mode="class_weight",
        )
        results["minimal_feature_models"][m_name] = {
            "imbalance_strategy": "class_weight",
            "geo_val": val_m,
            "geo_test": test_geo_m,
            "stratified_test": test_strat_m,
        }
        score = val_m["macro_f1"] + 0.2 * val_m["low_recall"]
        if score > best_min_score:
            best_min_score = score
            best_min_name = m_name
            best_min_pipeline = pipe_geo

    # 5. 5-fold Cross Validation on best full & minimal models
    results["cross_validation"]["full"] = run_cross_validation(
        df, FULL_NUMERIC_FEATURES, model_name=best_full_name, imbalance_mode=best_full_imb
    )
    results["cross_validation"]["minimal"] = run_cross_validation(
        df, MINIMAL_NUMERIC_FEATURES, model_name=best_min_name, imbalance_mode="class_weight"
    )

    # Save trained artifacts (retrain on train+val for final production artifact? Keep train_geo artifact or train+val;
    # keeping train_geo->test_geo metrics exact and also saving production model)
    results["selected_models"] = {
        "full": {
            "model_name": best_full_name,
            "imbalance_strategy": best_full_imb,
            "version": "1.0.0",
            "feature_columns": FULL_NUMERIC_FEATURES + CATEGORICAL_FEATURES,
            "geo_test_metrics": results["full_feature_models"][best_full_name]["geo_test"],
        },
        "minimal": {
            "model_name": best_min_name,
            "imbalance_strategy": "class_weight",
            "version": "1.0.0",
            "feature_columns": MINIMAL_NUMERIC_FEATURES + CATEGORICAL_FEATURES,
            "geo_test_metrics": results["minimal_feature_models"][best_min_name]["geo_test"],
        },
    }

    joblib.dump(
        {
            "pipeline": best_full_pipeline,
            "model_name": best_full_name,
            "mode": "full",
            "numeric_features": FULL_NUMERIC_FEATURES,
            "contig_to_label": best_full_pipeline._soilsense_contig_to_label,  # type: ignore[union-attr]
            "version": "1.0.0",
        },
        settings.MODELS_DIR / "full_model.joblib",
    )
    joblib.dump(
        {
            "pipeline": best_min_pipeline,
            "model_name": best_min_name,
            "mode": "minimal",
            "numeric_features": MINIMAL_NUMERIC_FEATURES,
            "contig_to_label": best_min_pipeline._soilsense_contig_to_label,  # type: ignore[union-attr]
            "version": "1.0.0",
        },
        settings.MODELS_DIR / "minimal_model.joblib",
    )

    (settings.METADATA_DIR / "model_evaluation_report.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )
    return results
