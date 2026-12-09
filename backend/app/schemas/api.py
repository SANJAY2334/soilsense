"""Pydantic v2 request and response schemas for SoilSense API."""

from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class FarmerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    phone: Optional[str] = Field(default=None, max_length=20)
    village: Optional[str] = Field(default=None, max_length=120)
    taluk: Optional[str] = Field(default=None, max_length=120)
    district: str = Field(default="Chitradurga", min_length=2, max_length=120)
    preferred_language: str = Field(default="en", pattern="^(en|kn)$")
    farm_size_acres: float = Field(default=1.0, gt=0, le=500)
    primary_crop_code: str = Field(default="ragi", max_length=40)


class RegisterRequest(FarmerCreate):
    phone: str = Field(..., min_length=6, max_length=20)
    password: str = Field(..., min_length=4, max_length=100)


class LoginRequest(BaseModel):
    phone: str = Field(..., min_length=4, max_length=20)
    password: str = Field(..., min_length=4, max_length=100)


class FarmerOut(BaseModel):
    id: int
    name: str
    phone: Optional[str]
    village: Optional[str]
    taluk: Optional[str]
    district: str
    preferred_language: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SoilReportCreate(BaseModel):
    farmer_id: Optional[int] = None
    sample_id: Optional[str] = Field(default=None, max_length=100)
    district: str = Field(default="Chitradurga", min_length=2, max_length=120)
    taluk: Optional[str] = Field(default=None, max_length=120)
    village: Optional[str] = Field(default=None, max_length=120)
    latitude: Optional[float] = Field(default=None, ge=-90, le=90)
    longitude: Optional[float] = Field(default=None, ge=-180, le=180)
    crop_code: str = Field(default="ragi", min_length=2, max_length=40)
    farm_size_acres: float = Field(default=1.0, gt=0, le=500)

    measured_n: Optional[float] = Field(default=None, ge=0, le=2000)
    P: Optional[float] = Field(default=None, ge=0, le=500)
    K: Optional[float] = Field(default=None, ge=0, le=2000)
    OC: float = Field(..., gt=0, le=10)
    pH: float = Field(..., ge=3.0, le=11.0)
    EC: float = Field(..., ge=0.0, le=20.0)
    S: Optional[float] = Field(default=None, ge=0, le=500)
    Zn: Optional[float] = Field(default=None, ge=0, le=100)
    Fe: Optional[float] = Field(default=None, ge=0, le=500)
    B: Optional[float] = Field(default=None, ge=0, le=50)
    Cu: Optional[float] = Field(default=None, ge=0, le=100)
    Mn: Optional[float] = Field(default=None, ge=0, le=500)
    source: str = Field(default="manual", max_length=50)


class PredictRequest(SoilReportCreate):
    farmer_id: Optional[int] = None
    mode: str = Field(default="auto", pattern="^(auto|full|minimal)$")
    save_to_db: bool = True
    include_chart: bool = False


class AdvisoryRequest(BaseModel):
    crop_code: str = Field(..., min_length=2, max_length=40)
    nitrogen_status: str = Field(..., pattern="^(LOW|MEDIUM|HIGH|low|medium|high)$")
    P: Optional[float] = Field(default=None, ge=0, le=500)
    K: Optional[float] = Field(default=None, ge=0, le=2000)
    pH: Optional[float] = Field(default=None, ge=3.0, le=11.0)
    EC: Optional[float] = Field(default=None, ge=0.0, le=20.0)
    farm_size_acres: float = Field(default=1.0, gt=0, le=500)
    is_lab_confirmed_n: bool = False


class CropRDFUpdate(BaseModel):
    rdf_n_kg_ha: Optional[float] = Field(default=None, ge=0, le=500)
    rdf_p2o5_kg_ha: Optional[float] = Field(default=None, ge=0, le=500)
    rdf_k2o_kg_ha: Optional[float] = Field(default=None, ge=0, le=500)
    source: Optional[str] = Field(default=None, max_length=255)


class FeedbackCreate(BaseModel):
    farmer_id: Optional[int] = None
    prediction_id: Optional[int] = None
    rating: int = Field(..., ge=1, le=5)
    helpful: bool = True
    language: str = Field(default="en", pattern="^(en|kn)$")
    comments: Optional[str] = Field(default=None, max_length=1000)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", pattern="^(en|kn)$")
