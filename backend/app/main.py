"""FastAPI application entry point for SoilSense."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.core.config import settings
from app.database.init_db import init_db_and_seed
from app.database.session import SessionLocal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = SessionLocal()
    try:
        init_db_and_seed(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "SoilSense: Machine Learning-Based Soil Nitrogen Status Prediction, "
        "SHAP Explainability, and Bilingual Fertilizer Advisory API."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount under /api/v1 (versioned) and /api (convenience alias)
app.include_router(api_router, prefix=settings.API_V1_PREFIX, tags=["SoilSense v1"])
app.include_router(api_router, prefix="/api", tags=["SoilSense"])
