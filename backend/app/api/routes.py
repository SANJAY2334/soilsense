"""FastAPI REST API routes for SoilSense."""

from __future__ import annotations

import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, File, Header, HTTPException, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.advisory.engine import calculate_fertilizer_advisory
from app.core.config import settings
from app.core.karnataka_zones import KARNATAKA_DISTRICTS, resolve_agro_climatic_zone
from app.database.session import get_db
from app.ml.inference.predictor import load_evaluation_metadata, predict_nitrogen
from app.ml.preprocessing.pipeline import (
    clean_and_validate,
    load_raw_dataset,
    run_preprocessing_pipeline,
    standardize_columns,
)
from app.models.entities import (
    CropRDF,
    DatasetMetadata,
    Farm,
    Farmer,
    Feedback,
    FertilizerAdvisory,
    ModelVersion,
    Prediction,
    ShapExplanation,
    SoilReport,
)
from app.reports.pdf_generator import generate_advisory_pdf
from app.schemas.api import (
    AdvisoryRequest,
    CropRDFUpdate,
    FarmerCreate,
    FarmerOut,
    FeedbackCreate,
    LoginRequest,
    PredictRequest,
    RegisterRequest,
    SoilReportCreate,
    TTSRequest,
)
from app.services.auth_service import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.services.tts_service import synthesize_speech_mp3

logger = logging.getLogger("soilsense.api")

router = APIRouter()


def _db_crops_as_dicts(db: Session) -> List[Dict[str, Any]]:
    rows = db.query(CropRDF).order_by(CropRDF.id).all()
    return [
        {
            "crop_code": r.crop_code,
            "crop_name_en": r.crop_name_en,
            "crop_name_kn": r.crop_name_kn,
            "crop_type": r.crop_type,
            "is_legume": r.is_legume,
            "rdf_n_kg_ha": r.rdf_n_kg_ha,
            "rdf_p2o5_kg_ha": r.rdf_p2o5_kg_ha,
            "rdf_k2o_kg_ha": r.rdf_k2o_kg_ha,
            "source": r.source,
            "split_schedule_en": r.split_schedule_en_json,
            "split_schedule_kn": r.split_schedule_kn_json,
        }
        for r in rows
    ]


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> Dict[str, Any]:
    crops_count = db.query(CropRDF).count()
    models_ready = (
        (settings.MODELS_DIR / "full_model.joblib").exists()
        and (settings.MODELS_DIR / "minimal_model.joblib").exists()
    )
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "database": "connected",
        "crops_seeded": crops_count,
        "models_ready": models_ready,
    }


@router.get("/locations/districts")
def list_districts() -> List[Dict[str, str]]:
    return KARNATAKA_DISTRICTS


# ---------------- Auth (Register / Sign In) ----------------
def _serialize_farmer_auth(farmer: Farmer) -> Dict[str, Any]:
    farms = [
        {
            "id": fm.id,
            "farm_name": fm.farm_name,
            "size_acres": fm.size_acres,
            "primary_crop_code": fm.primary_crop_code,
        }
        for fm in farmer.farms
    ]
    return {
        "id": farmer.id,
        "name": farmer.name,
        "phone": farmer.phone,
        "village": farmer.village,
        "taluk": farmer.taluk,
        "district": farmer.district,
        "preferred_language": farmer.preferred_language,
        "farms": farms,
    }


@router.post("/auth/register", status_code=status.HTTP_201_CREATED)
def register_farmer(payload: RegisterRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    phone_clean = payload.phone.strip()
    existing = db.query(Farmer).filter(Farmer.phone == phone_clean).first()
    if existing:
        raise HTTPException(status_code=409, detail="An account with this phone number already exists.")

    farmer = Farmer(
        name=payload.name.strip(),
        phone=phone_clean,
        password_hash=hash_password(payload.password),
        village=payload.village.strip() if payload.village else None,
        taluk=payload.taluk.strip() if payload.taluk else None,
        district=payload.district.strip(),
        preferred_language=payload.preferred_language,
    )
    db.add(farmer)
    db.flush()
    farm = Farm(
        farmer_id=farmer.id,
        farm_name="Primary Farm",
        size_acres=payload.farm_size_acres,
        primary_crop_code=payload.primary_crop_code,
    )
    db.add(farm)
    db.commit()
    db.refresh(farmer)
    token = create_access_token(farmer.id)
    return {"access_token": token, "token_type": "bearer", "farmer": _serialize_farmer_auth(farmer)}


@router.post("/auth/login")
def login_farmer(payload: LoginRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    phone_clean = payload.phone.strip()
    farmer = db.query(Farmer).filter(Farmer.phone == phone_clean).first()
    if not farmer or not verify_password(payload.password, farmer.password_hash):
        raise HTTPException(status_code=401, detail="Invalid phone number or password.")
    token = create_access_token(farmer.id)
    return {"access_token": token, "token_type": "bearer", "farmer": _serialize_farmer_auth(farmer)}


@router.get("/auth/me")
def get_current_farmer(
    authorization: Optional[str] = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token.")
    token = authorization.split(" ", 1)[1].strip()
    farmer_id = decode_access_token(token)
    if not farmer_id:
        raise HTTPException(status_code=401, detail="Invalid or expired token.")
    farmer = db.query(Farmer).filter(Farmer.id == farmer_id).first()
    if not farmer:
        raise HTTPException(status_code=404, detail="Farmer not found.")
    return _serialize_farmer_auth(farmer)


# ---------------- Farmers ----------------
@router.post("/farmers", response_model=FarmerOut, status_code=status.HTTP_201_CREATED)
def create_farmer(payload: FarmerCreate, db: Session = Depends(get_db)):
    farmer = Farmer(
        name=payload.name.strip(),
        phone=payload.phone.strip() if payload.phone else None,
        village=payload.village.strip() if payload.village else None,
        taluk=payload.taluk.strip() if payload.taluk else None,
        district=payload.district.strip(),
        preferred_language=payload.preferred_language,
    )
    db.add(farmer)
    db.flush()
    farm = Farm(
        farmer_id=farmer.id,
        farm_name="Primary Farm",
        size_acres=payload.farm_size_acres,
        primary_crop_code=payload.primary_crop_code,
    )
    db.add(farm)
    db.commit()
    db.refresh(farmer)
    return farmer


@router.get("/farmers")
def list_farmers(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    farmers = db.query(Farmer).order_by(Farmer.id.desc()).limit(limit).all()
    out = []
    for f in farmers:
        farms = [
            {
                "id": fm.id,
                "farm_name": fm.farm_name,
                "size_acres": fm.size_acres,
                "primary_crop_code": fm.primary_crop_code,
            }
            for fm in f.farms
        ]
        out.append({
            "id": f.id,
            "name": f.name,
            "phone": f.phone,
            "village": f.village,
            "taluk": f.taluk,
            "district": f.district,
            "preferred_language": f.preferred_language,
            "farms": farms,
            "created_at": f.created_at,
        })
    return out


# ---------------- Soil Reports ----------------
@router.post("/soil-reports", status_code=status.HTTP_201_CREATED)
def create_soil_report(payload: SoilReportCreate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    zone = resolve_agro_climatic_zone(payload.district, payload.taluk)
    report = SoilReport(
        farmer_id=payload.farmer_id,
        sample_id=payload.sample_id,
        district=payload.district.strip(),
        taluk=payload.taluk.strip() if payload.taluk else None,
        village=payload.village.strip() if payload.village else None,
        agro_climatic_zone=zone,
        latitude=payload.latitude,
        longitude=payload.longitude,
        crop_code=payload.crop_code.lower(),
        farm_size_acres=payload.farm_size_acres,
        measured_n=payload.measured_n,
        p=payload.P,
        k=payload.K,
        oc=payload.OC,
        ph=payload.pH,
        ec=payload.EC,
        s=payload.S,
        zn=payload.Zn,
        fe=payload.Fe,
        b=payload.B,
        cu=payload.Cu,
        mn=payload.Mn,
        source=payload.source,
    )
    db.add(report)
    db.commit()
    db.refresh(report)
    return {"id": report.id, "agro_climatic_zone": report.agro_climatic_zone, "created_at": report.created_at}


@router.get("/soil-reports")
def list_soil_reports(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(SoilReport).order_by(SoilReport.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "farmer_id": r.farmer_id,
            "sample_id": r.sample_id,
            "district": r.district,
            "taluk": r.taluk,
            "village": r.village,
            "agro_climatic_zone": r.agro_climatic_zone,
            "crop_code": r.crop_code,
            "farm_size_acres": r.farm_size_acres,
            "measured_n": r.measured_n,
            "P": r.p,
            "K": r.k,
            "OC": r.oc,
            "pH": r.ph,
            "EC": r.ec,
            "S": r.s,
            "Zn": r.zn,
            "Fe": r.fe,
            "B": r.b,
            "Cu": r.cu,
            "Mn": r.mn,
            "source": r.source,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.post("/soil-reports/upload-csv")
async def upload_soil_reports_csv(file: UploadFile = File(...)) -> Dict[str, Any]:
    """Parse and validate an uploaded CSV/XLSX soil report file (returns cleaned preview rows)."""
    filename = file.filename or "upload.csv"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="Only .csv or .xlsx files are supported.")

    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds maximum 20 MB limit.")

    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        raw_df = load_raw_dataset(tmp_path)
        std_df = standardize_columns(raw_df)
        cleaned_df, report = clean_and_validate(std_df, require_nitrogen=False)
        preview = cleaned_df.head(20).where(cleaned_df.notna(), None).to_dict(orient="records")
        return {
            "file_name": filename,
            "quality_report": report,
            "valid_rows": int(len(cleaned_df)),
            "preview_records": preview,
        }
    finally:
        tmp_path.unlink(missing_ok=True)


# ---------------- Predictions & SHAP ----------------
@router.post("/predictions")
def create_prediction(payload: PredictRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    """Run trained ML inference, SHAP explanation, and Crop Fertilizer Advisory."""
    soil_dict = {
        "district": payload.district,
        "taluk": payload.taluk,
        "village": payload.village,
        "P": payload.P,
        "K": payload.K,
        "OC": payload.OC,
        "pH": payload.pH,
        "EC": payload.EC,
        "S": payload.S,
        "Zn": payload.Zn,
        "Fe": payload.Fe,
        "B": payload.B,
        "Cu": payload.Cu,
        "Mn": payload.Mn,
    }
    try:
        ml_result = predict_nitrogen(
            soil_dict,
            mode=payload.mode,
            include_shap=True,
            include_chart=payload.include_chart,
        )
    except FileNotFoundError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    crops_list = _db_crops_as_dicts(db)
    try:
        advisory = calculate_fertilizer_advisory(
            crop_code=payload.crop_code,
            nitrogen_status=ml_result["predicted_status"],
            p_kg_ha=payload.P,
            k_kg_ha=payload.K,
            ph=payload.pH,
            ec=payload.EC,
            farm_size_acres=payload.farm_size_acres,
            crops_list=crops_list,
            is_lab_confirmed_n=payload.measured_n is not None and payload.measured_n > 0,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    report_id = None
    prediction_id = None
    advisory_id = None

    if payload.save_to_db:
        sr = SoilReport(
            farmer_id=payload.farmer_id,
            sample_id=payload.sample_id,
            district=payload.district.strip(),
            taluk=payload.taluk.strip() if payload.taluk else None,
            village=payload.village.strip() if payload.village else None,
            agro_climatic_zone=ml_result["agro_climatic_zone"],
            latitude=payload.latitude,
            longitude=payload.longitude,
            crop_code=payload.crop_code.lower(),
            farm_size_acres=payload.farm_size_acres,
            measured_n=payload.measured_n,
            p=payload.P,
            k=payload.K,
            oc=payload.OC,
            ph=payload.pH,
            ec=payload.EC,
            s=payload.S,
            zn=payload.Zn,
            fe=payload.Fe,
            b=payload.B,
            cu=payload.Cu,
            mn=payload.Mn,
            source=payload.source,
        )
        db.add(sr)
        db.flush()

        mv = (
            db.query(ModelVersion)
            .filter(ModelVersion.mode == ml_result["model_mode"], ModelVersion.is_active.is_(True))
            .first()
        )
        pred = Prediction(
            soil_report_id=sr.id,
            model_version_id=mv.id if mv else None,
            predicted_status=ml_result["predicted_status"],
            confidence=ml_result["confidence"],
            probabilities_json=ml_result["probabilities"],
            model_mode=ml_result["model_mode"],
            model_name=ml_result["model_name"],
            low_confidence_warning=ml_result["low_confidence_warning"],
            confidence_note_en=ml_result["confidence_note_en"],
            confidence_note_kn=ml_result["confidence_note_kn"],
        )
        db.add(pred)
        db.flush()

        shap_data = ml_result["shap_explanation"]
        if shap_data:
            db.add(
                ShapExplanation(
                    prediction_id=pred.id,
                    top_factors_json=shap_data["top_factors"],
                    factors_increasing_json=shap_data["factors_increasing"],
                    factors_decreasing_json=shap_data["factors_decreasing"],
                    summary_en=shap_data["summary_en"],
                    summary_kn=shap_data["summary_kn"],
                )
            )

        adv = FertilizerAdvisory(
            soil_report_id=sr.id,
            prediction_id=pred.id,
            crop_code=advisory["crop_code"],
            nitrogen_status=advisory["nitrogen_status"],
            farm_size_acres=advisory["farm_size_acres"],
            dap_kg_ha=advisory["fertilizer_kg_ha"]["DAP"],
            urea_kg_ha=advisory["fertilizer_kg_ha"]["Urea"],
            mop_kg_ha=advisory["fertilizer_kg_ha"]["MOP"],
            dap_kg_acre=advisory["fertilizer_kg_acre"]["DAP"],
            urea_kg_acre=advisory["fertilizer_kg_acre"]["Urea"],
            mop_kg_acre=advisory["fertilizer_kg_acre"]["MOP"],
            dap_total_kg=advisory["fertilizer_total_farm_kg"]["DAP"],
            urea_total_kg=advisory["fertilizer_total_farm_kg"]["Urea"],
            mop_total_kg=advisory["fertilizer_total_farm_kg"]["MOP"],
            split_schedule_en_json=advisory["split_schedule_en"],
            split_schedule_kn_json=advisory["split_schedule_kn"],
            soil_alerts_json=advisory["soil_alerts"],
            explanation_en=advisory["explanation_en"],
            explanation_kn=advisory["explanation_kn"],
            guidance_type_en=advisory["guidance_type_en"],
            guidance_type_kn=advisory["guidance_type_kn"],
        )
        db.add(adv)
        db.commit()

        report_id = sr.id
        prediction_id = pred.id
        advisory_id = adv.id

    return {
        "soil_report_id": report_id,
        "prediction_id": prediction_id,
        "advisory_id": advisory_id,
        "prediction": ml_result,
        "advisory": advisory,
    }


@router.get("/predictions")
def list_predictions(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    preds = db.query(Prediction).order_by(Prediction.id.desc()).limit(limit).all()
    return [
        {
            "id": p.id,
            "soil_report_id": p.soil_report_id,
            "predicted_status": p.predicted_status,
            "confidence": p.confidence,
            "probabilities": p.probabilities_json,
            "model_mode": p.model_mode,
            "model_name": p.model_name,
            "low_confidence_warning": p.low_confidence_warning,
            "created_at": p.created_at,
        }
        for p in preds
    ]


@router.get("/predictions/{prediction_id}/explanation")
def get_prediction_explanation(prediction_id: int, db: Session = Depends(get_db)) -> Dict[str, Any]:
    pred = db.query(Prediction).filter(Prediction.id == prediction_id).first()
    if not pred:
        raise HTTPException(status_code=404, detail="Prediction not found.")
    shap_row = db.query(ShapExplanation).filter(ShapExplanation.prediction_id == prediction_id).first()
    if not shap_row:
        raise HTTPException(status_code=404, detail="SHAP explanation not found for this prediction.")
    return {
        "prediction_id": prediction_id,
        "predicted_status": pred.predicted_status,
        "confidence": pred.confidence,
        "top_factors": shap_row.top_factors_json,
        "factors_increasing": shap_row.factors_increasing_json,
        "factors_decreasing": shap_row.factors_decreasing_json,
        "summary_en": shap_row.summary_en,
        "summary_kn": shap_row.summary_kn,
    }


# ---------------- Fertilizer Advisory & Crops ----------------
@router.post("/fertilizer/advisory")
def compute_advisory(payload: AdvisoryRequest, db: Session = Depends(get_db)) -> Dict[str, Any]:
    crops_list = _db_crops_as_dicts(db)
    try:
        return calculate_fertilizer_advisory(
            crop_code=payload.crop_code,
            nitrogen_status=payload.nitrogen_status,
            p_kg_ha=payload.P,
            k_kg_ha=payload.K,
            ph=payload.pH,
            ec=payload.EC,
            farm_size_acres=payload.farm_size_acres,
            crops_list=crops_list,
            is_lab_confirmed_n=payload.is_lab_confirmed_n,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/crops")
def list_crops(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    return _db_crops_as_dicts(db)


@router.patch("/crops/{crop_code}")
def update_crop_rdf(crop_code: str, payload: CropRDFUpdate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    crop = db.query(CropRDF).filter(CropRDF.crop_code == crop_code.lower()).first()
    if not crop:
        raise HTTPException(status_code=404, detail=f"Crop '{crop_code}' not found.")
    if payload.rdf_n_kg_ha is not None:
        crop.rdf_n_kg_ha = payload.rdf_n_kg_ha
    if payload.rdf_p2o5_kg_ha is not None:
        crop.rdf_p2o5_kg_ha = payload.rdf_p2o5_kg_ha
    if payload.rdf_k2o_kg_ha is not None:
        crop.rdf_k2o_kg_ha = payload.rdf_k2o_kg_ha
    if payload.source is not None:
        crop.source = payload.source
    db.commit()
    db.refresh(crop)
    return {
        "crop_code": crop.crop_code,
        "rdf_n_kg_ha": crop.rdf_n_kg_ha,
        "rdf_p2o5_kg_ha": crop.rdf_p2o5_kg_ha,
        "rdf_k2o_kg_ha": crop.rdf_k2o_kg_ha,
        "source": crop.source,
    }


# ---------------- Datasets & Models ----------------
@router.get("/datasets")
def list_datasets(db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(DatasetMetadata).order_by(DatasetMetadata.id.desc()).all()
    return [
        {
            "id": d.id,
            "name": d.name,
            "source_url": d.source_url,
            "file_name": d.file_name,
            "raw_rows": d.raw_rows,
            "cleaned_rows": d.cleaned_rows,
            "quality_report": d.quality_report_json,
            "imported_at": d.imported_at,
        }
        for d in rows
    ]


@router.post("/datasets/import")
async def import_dataset(
    name: str = Query(..., min_length=2, max_length=200),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    filename = file.filename or "dataset.csv"
    suffix = Path(filename).suffix.lower()
    if suffix not in {".csv", ".xlsx", ".xls"}:
        raise HTTPException(status_code=400, detail="Only .csv or .xlsx files are supported.")
    content = await file.read()
    if len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(status_code=413, detail="File exceeds 20 MB limit.")

    settings.RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    dest_path = settings.RAW_DATA_DIR / safe_name
    dest_path.write_bytes(content)

    _, report = run_preprocessing_pipeline(raw_path=dest_path)
    meta = DatasetMetadata(
        name=name,
        file_name=safe_name,
        raw_rows=report["raw_row_count"],
        cleaned_rows=report["cleaned_row_count"],
        quality_report_json=report,
    )
    db.add(meta)
    db.commit()
    db.refresh(meta)
    return {"id": meta.id, "quality_report": report}


@router.get("/models")
def get_models_info(db: Session = Depends(get_db)) -> Dict[str, Any]:
    versions = db.query(ModelVersion).order_by(ModelVersion.id.desc()).all()
    eval_report = load_evaluation_metadata()
    return {
        "active_models": [
            {
                "id": m.id,
                "mode": m.mode,
                "model_name": m.model_name,
                "version": m.version,
                "accuracy": m.accuracy,
                "macro_f1": m.macro_f1,
                "low_recall": m.low_recall,
                "is_active": m.is_active,
            }
            for m in versions
        ],
        "evaluation_report": eval_report,
    }


# ---------------- Feedback ----------------
@router.post("/feedback", status_code=status.HTTP_201_CREATED)
def submit_feedback(payload: FeedbackCreate, db: Session = Depends(get_db)) -> Dict[str, Any]:
    fb = Feedback(
        farmer_id=payload.farmer_id,
        prediction_id=payload.prediction_id,
        rating=payload.rating,
        helpful=payload.helpful,
        language=payload.language,
        comments=payload.comments,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return {"id": fb.id, "rating": fb.rating, "helpful": fb.helpful, "created_at": fb.created_at}


@router.get("/feedback")
def list_feedback(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    rows = db.query(Feedback).order_by(Feedback.id.desc()).limit(limit).all()
    return [
        {
            "id": r.id,
            "farmer_id": r.farmer_id,
            "prediction_id": r.prediction_id,
            "rating": r.rating,
            "helpful": r.helpful,
            "language": r.language,
            "comments": r.comments,
            "created_at": r.created_at,
        }
        for r in rows
    ]


# ---------------- Reports & PDF ----------------
@router.get("/reports")
def list_reports(limit: int = Query(50, ge=1, le=200), db: Session = Depends(get_db)) -> List[Dict[str, Any]]:
    reports = db.query(SoilReport).order_by(SoilReport.id.desc()).limit(limit).all()
    out = []
    for sr in reports:
        pred = db.query(Prediction).filter(Prediction.soil_report_id == sr.id).order_by(Prediction.id.desc()).first()
        adv = db.query(FertilizerAdvisory).filter(FertilizerAdvisory.soil_report_id == sr.id).order_by(FertilizerAdvisory.id.desc()).first()
        shap_row = (
            db.query(ShapExplanation).filter(ShapExplanation.prediction_id == pred.id).first()
            if pred else None
        )
        out.append({
            "soil_report": {
                "id": sr.id,
                "district": sr.district,
                "taluk": sr.taluk,
                "village": sr.village,
                "agro_climatic_zone": sr.agro_climatic_zone,
                "crop_code": sr.crop_code,
                "farm_size_acres": sr.farm_size_acres,
                "P": sr.p,
                "K": sr.k,
                "OC": sr.oc,
                "pH": sr.ph,
                "EC": sr.ec,
                "created_at": sr.created_at,
            },
            "prediction": {
                "id": pred.id,
                "predicted_status": pred.predicted_status,
                "confidence": pred.confidence,
                "probabilities": pred.probabilities_json,
                "model_mode": pred.model_mode,
                "model_name": pred.model_name,
                "low_confidence_warning": pred.low_confidence_warning,
                "confidence_note_en": pred.confidence_note_en,
                "confidence_note_kn": pred.confidence_note_kn,
            } if pred else None,
            "shap_explanation": {
                "top_factors": shap_row.top_factors_json,
                "factors_increasing": shap_row.factors_increasing_json,
                "factors_decreasing": shap_row.factors_decreasing_json,
                "summary_en": shap_row.summary_en,
                "summary_kn": shap_row.summary_kn,
            } if shap_row else None,
            "advisory": {
                "id": adv.id,
                "crop_code": adv.crop_code,
                "nitrogen_status": adv.nitrogen_status,
                "farm_size_acres": adv.farm_size_acres,
                "fertilizer_kg_ha": {"DAP": adv.dap_kg_ha, "Urea": adv.urea_kg_ha, "MOP": adv.mop_kg_ha},
                "fertilizer_kg_acre": {"DAP": adv.dap_kg_acre, "Urea": adv.urea_kg_acre, "MOP": adv.mop_kg_acre},
                "fertilizer_total_farm_kg": {"DAP": adv.dap_total_kg, "Urea": adv.urea_total_kg, "MOP": adv.mop_total_kg},
                "split_schedule_en": adv.split_schedule_en_json,
                "split_schedule_kn": adv.split_schedule_kn_json,
                "soil_alerts": adv.soil_alerts_json,
                "explanation_en": adv.explanation_en,
                "explanation_kn": adv.explanation_kn,
                "guidance_type_en": adv.guidance_type_en,
                "guidance_type_kn": adv.guidance_type_kn,
            } if adv else None,
        })
    return out


@router.get("/reports/{soil_report_id}/pdf")
def download_report_pdf(soil_report_id: int, db: Session = Depends(get_db)):
    sr = db.query(SoilReport).filter(SoilReport.id == soil_report_id).first()
    if not sr:
        raise HTTPException(status_code=404, detail="Soil report not found.")
    pred = db.query(Prediction).filter(Prediction.soil_report_id == sr.id).order_by(Prediction.id.desc()).first()
    adv = db.query(FertilizerAdvisory).filter(FertilizerAdvisory.soil_report_id == sr.id).order_by(FertilizerAdvisory.id.desc()).first()
    if not pred or not adv:
        raise HTTPException(status_code=404, detail="Prediction or advisory not found for this report.")
    shap_row = db.query(ShapExplanation).filter(ShapExplanation.prediction_id == pred.id).first()
    crop = db.query(CropRDF).filter(CropRDF.crop_code == adv.crop_code).first()

    pdf_bytes = generate_advisory_pdf(
        report_data={
            "district": sr.district,
            "taluk": sr.taluk or "-",
            "village": sr.village or "-",
            "agro_climatic_zone": sr.agro_climatic_zone,
        },
        prediction_data={
            "predicted_status": pred.predicted_status,
            "confidence": pred.confidence,
            "model_name": pred.model_name,
            "model_mode": pred.model_mode,
        },
        advisory_data={
            "crop_name_en": crop.crop_name_en if crop else adv.crop_code,
            "farm_size_acres": adv.farm_size_acres,
            "fertilizer_kg_ha": {"DAP": adv.dap_kg_ha, "Urea": adv.urea_kg_ha, "MOP": adv.mop_kg_ha},
            "fertilizer_kg_acre": {"DAP": adv.dap_kg_acre, "Urea": adv.urea_kg_acre, "MOP": adv.mop_kg_acre},
            "fertilizer_total_farm_kg": {"DAP": adv.dap_total_kg, "Urea": adv.urea_total_kg, "MOP": adv.mop_total_kg},
            "split_schedule_en": adv.split_schedule_en_json,
            "soil_alerts": adv.soil_alerts_json,
            "explanation_en": adv.explanation_en,
            "source": crop.source if crop else "UAS Bengaluru Package of Practices",
            "guidance_type_en": adv.guidance_type_en,
        },
        shap_data={
            "top_factors": shap_row.top_factors_json,
            "summary_en": shap_row.summary_en,
        } if shap_row else None,
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="soilsense_advisory_{soil_report_id}.pdf"'},
    )


# ---------------- TTS Audio Fallback ----------------
@router.post("/tts")
def text_to_speech(payload: TTSRequest):
    """Synthesize Kannada or English MP3 speech via gTTS as a server fallback."""
    try:
        audio = synthesize_speech_mp3(payload.text, payload.language)
        return Response(content=audio, media_type="audio/mpeg")
    except Exception as exc:
        logger.warning("gTTS synthesis failed (possibly offline): %s", exc)
        raise HTTPException(
            status_code=503,
            detail="Voice synthesis unavailable offline; please use device Web Speech voices.",
        ) from exc
