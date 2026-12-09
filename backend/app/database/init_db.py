"""Database initialization and reference data seeding."""

from __future__ import annotations

import json
from sqlalchemy.orm import Session

from app.advisory.engine import load_default_crops_rdf
from app.core.config import settings
from app.database.session import Base, engine
from app.models.entities import CropRDF, DatasetMetadata, ModelVersion


def init_db_and_seed(db: Session) -> None:
    """Create tables if needed and seed crop RDFs, model versions, and dataset metadata."""
    Base.metadata.create_all(bind=engine)

    # Ensure password_hash column exists on existing SQLite databases
    try:
        from sqlalchemy import inspect, text
        insp = inspect(engine)
        cols = [c["name"] for c in insp.get_columns("farmers")]
        if "password_hash" not in cols:
            db.execute(text("ALTER TABLE farmers ADD COLUMN password_hash VARCHAR(255)"))
            db.commit()
    except Exception:
        db.rollback()

    # 1. Seed Crop RDFs
    if db.query(CropRDF).count() == 0:
        for crop in load_default_crops_rdf():
            db.add(
                CropRDF(
                    crop_code=crop["crop_code"],
                    crop_name_en=crop["crop_name_en"],
                    crop_name_kn=crop["crop_name_kn"],
                    crop_type=crop["crop_type"],
                    is_legume=crop["is_legume"],
                    rdf_n_kg_ha=crop["rdf_n_kg_ha"],
                    rdf_p2o5_kg_ha=crop["rdf_p2o5_kg_ha"],
                    rdf_k2o_kg_ha=crop["rdf_k2o_kg_ha"],
                    source=crop["source"],
                    split_schedule_en_json=crop["split_schedule_en"],
                    split_schedule_kn_json=crop["split_schedule_kn"],
                )
            )
        db.commit()

    # 2. Seed Model Versions from evaluation report if empty
    eval_path = settings.METADATA_DIR / "model_evaluation_report.json"
    if db.query(ModelVersion).count() == 0 and eval_path.exists():
        eval_data = json.loads(eval_path.read_text(encoding="utf-8"))
        for mode_key in ["full", "minimal"]:
            sel = eval_data.get("selected_models", {}).get(mode_key)
            if sel:
                m = sel.get("geo_test_metrics", {})
                db.add(
                    ModelVersion(
                        mode=mode_key,
                        model_name=sel["model_name"],
                        version=sel.get("version", "1.0.0"),
                        accuracy=m.get("accuracy"),
                        macro_f1=m.get("macro_f1"),
                        low_recall=m.get("low_recall"),
                        metrics_json=sel,
                        is_active=True,
                    )
                )
        db.commit()

    # 3. Seed Dataset Metadata if empty
    dq_path = settings.METADATA_DIR / "data_quality_report.json"
    if db.query(DatasetMetadata).count() == 0 and dq_path.exists():
        dq = json.loads(dq_path.read_text(encoding="utf-8"))
        db.add(
            DatasetMetadata(
                name="Karnataka NFSM Soil Health Card Dataset (APMC Chitradurga)",
                source_url="https://raw.githubusercontent.com/Raghavendramy09/crop-recommendation/main/Cleaned_NFSM_Dataset.csv",
                file_name=dq.get("source_file", "karnataka_nfsm_shc.csv"),
                raw_rows=dq.get("raw_row_count", 0),
                cleaned_rows=dq.get("cleaned_row_count", 0),
                quality_report_json=dq,
            )
        )
        db.commit()
