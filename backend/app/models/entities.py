"""Relational database models for SoilSense."""

from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Farmer(Base):
    __tablename__ = "farmers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), nullable=False)
    phone = Column(String(20), nullable=True, index=True)
    password_hash = Column(String(255), nullable=True)
    village = Column(String(120), nullable=True)
    taluk = Column(String(120), nullable=True)
    district = Column(String(120), nullable=False, default="Chitradurga")
    preferred_language = Column(String(10), nullable=False, default="en")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    farms = relationship("Farm", back_populates="farmer", cascade="all, delete-orphan")
    soil_reports = relationship("SoilReport", back_populates="farmer")


class Farm(Base):
    __tablename__ = "farms"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="CASCADE"), nullable=False)
    farm_name = Column(String(120), nullable=False, default="Main Plot")
    size_acres = Column(Float, nullable=False, default=1.0)
    primary_crop_code = Column(String(40), nullable=False, default="ragi")
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    farmer = relationship("Farmer", back_populates="farms")


class SoilReport(Base):
    __tablename__ = "soil_reports"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True)
    farm_id = Column(Integer, ForeignKey("farms.id", ondelete="SET NULL"), nullable=True)
    sample_id = Column(String(100), nullable=True, index=True)
    district = Column(String(120), nullable=False, default="Chitradurga")
    taluk = Column(String(120), nullable=True)
    village = Column(String(120), nullable=True)
    agro_climatic_zone = Column(String(120), nullable=False, default="Central Dry Zone")
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)
    crop_code = Column(String(40), nullable=False, default="ragi")
    farm_size_acres = Column(Float, nullable=False, default=1.0)

    measured_n = Column(Float, nullable=True)
    p = Column(Float, nullable=True)
    k = Column(Float, nullable=True)
    oc = Column(Float, nullable=False)
    ph = Column(Float, nullable=False)
    ec = Column(Float, nullable=False)
    s = Column(Float, nullable=True)
    zn = Column(Float, nullable=True)
    fe = Column(Float, nullable=True)
    b = Column(Float, nullable=True)
    cu = Column(Float, nullable=True)
    mn = Column(Float, nullable=True)

    source = Column(String(50), nullable=False, default="manual")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    farmer = relationship("Farmer", back_populates="soil_reports")
    predictions = relationship("Prediction", back_populates="soil_report", cascade="all, delete-orphan")
    advisories = relationship("FertilizerAdvisory", back_populates="soil_report", cascade="all, delete-orphan")


class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, index=True)
    mode = Column(String(20), nullable=False)  # full | minimal
    model_name = Column(String(60), nullable=False)
    version = Column(String(30), nullable=False, default="1.0.0")
    accuracy = Column(Float, nullable=True)
    macro_f1 = Column(Float, nullable=True)
    low_recall = Column(Float, nullable=True)
    metrics_json = Column(JSON, nullable=True)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class Prediction(Base):
    __tablename__ = "predictions"

    id = Column(Integer, primary_key=True, index=True)
    soil_report_id = Column(Integer, ForeignKey("soil_reports.id", ondelete="CASCADE"), nullable=False)
    model_version_id = Column(Integer, ForeignKey("model_versions.id", ondelete="SET NULL"), nullable=True)
    predicted_status = Column(String(20), nullable=False)  # LOW | MEDIUM | HIGH
    confidence = Column(Float, nullable=False)
    probabilities_json = Column(JSON, nullable=False)
    model_mode = Column(String(20), nullable=False)
    model_name = Column(String(60), nullable=False)
    low_confidence_warning = Column(Boolean, default=False)
    confidence_note_en = Column(Text, nullable=True)
    confidence_note_kn = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    soil_report = relationship("SoilReport", back_populates="predictions")
    shap_explanation = relationship(
        "ShapExplanation", back_populates="prediction", uselist=False, cascade="all, delete-orphan"
    )


class ShapExplanation(Base):
    __tablename__ = "shap_explanations"

    id = Column(Integer, primary_key=True, index=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="CASCADE"), nullable=False, unique=True)
    top_factors_json = Column(JSON, nullable=False)
    factors_increasing_json = Column(JSON, nullable=False)
    factors_decreasing_json = Column(JSON, nullable=False)
    summary_en = Column(Text, nullable=False)
    summary_kn = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    prediction = relationship("Prediction", back_populates="shap_explanation")


class CropRDF(Base):
    __tablename__ = "crop_rdfs"

    id = Column(Integer, primary_key=True, index=True)
    crop_code = Column(String(40), unique=True, nullable=False, index=True)
    crop_name_en = Column(String(100), nullable=False)
    crop_name_kn = Column(String(100), nullable=False)
    crop_type = Column(String(30), nullable=False)  # cereal | legume
    is_legume = Column(Boolean, nullable=False, default=False)
    rdf_n_kg_ha = Column(Float, nullable=False)
    rdf_p2o5_kg_ha = Column(Float, nullable=False)
    rdf_k2o_kg_ha = Column(Float, nullable=False)
    source = Column(String(255), nullable=False)
    split_schedule_en_json = Column(JSON, nullable=False)
    split_schedule_kn_json = Column(JSON, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class FertilizerAdvisory(Base):
    __tablename__ = "fertilizer_advisories"

    id = Column(Integer, primary_key=True, index=True)
    soil_report_id = Column(Integer, ForeignKey("soil_reports.id", ondelete="CASCADE"), nullable=False)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="SET NULL"), nullable=True)
    crop_code = Column(String(40), nullable=False)
    nitrogen_status = Column(String(20), nullable=False)
    farm_size_acres = Column(Float, nullable=False, default=1.0)

    dap_kg_ha = Column(Float, nullable=False)
    urea_kg_ha = Column(Float, nullable=False)
    mop_kg_ha = Column(Float, nullable=False)
    dap_kg_acre = Column(Float, nullable=False)
    urea_kg_acre = Column(Float, nullable=False)
    mop_kg_acre = Column(Float, nullable=False)
    dap_total_kg = Column(Float, nullable=False)
    urea_total_kg = Column(Float, nullable=False)
    mop_total_kg = Column(Float, nullable=False)

    split_schedule_en_json = Column(JSON, nullable=False)
    split_schedule_kn_json = Column(JSON, nullable=False)
    soil_alerts_json = Column(JSON, nullable=False)
    explanation_en = Column(Text, nullable=False)
    explanation_kn = Column(Text, nullable=False)
    guidance_type_en = Column(String(255), nullable=False)
    guidance_type_kn = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    soil_report = relationship("SoilReport", back_populates="advisories")


class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(Integer, primary_key=True, index=True)
    farmer_id = Column(Integer, ForeignKey("farmers.id", ondelete="SET NULL"), nullable=True)
    prediction_id = Column(Integer, ForeignKey("predictions.id", ondelete="SET NULL"), nullable=True)
    rating = Column(Integer, nullable=False)
    helpful = Column(Boolean, nullable=False, default=True)
    language = Column(String(10), nullable=False, default="en")
    comments = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class DatasetMetadata(Base):
    __tablename__ = "dataset_metadata"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    source_url = Column(String(500), nullable=True)
    file_name = Column(String(200), nullable=False)
    raw_rows = Column(Integer, nullable=False)
    cleaned_rows = Column(Integer, nullable=False)
    quality_report_json = Column(JSON, nullable=True)
    imported_at = Column(DateTime(timezone=True), default=utcnow)
