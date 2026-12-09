# SoilSense

**Machine Learning-Based Soil Nitrogen Status Prediction and Fertilizer Advisory for Small and Marginal Farmers**

Developed for the KSCST 50th Series Student Project Programme (2026–2027).

## Architecture

1. **Data Pipeline** (`backend/app/ml/preprocessing/pipeline.py`):
   - Ingests Karnataka Soil Health Card CSV/Excel datasets (`data/raw/karnataka_nfsm_shc.csv`, 16,002 real APMC Chitradurga NFSM records).
   - Deduplicates, removes zero/missing nitrogen records, validates physical bounds, computes IQR outlier diagnostics, labels `LOW` (<280 kg/ha), `MEDIUM` (280–560 kg/ha), `HIGH` (>560 kg/ha), and engineers chemical ratios and agro-climatic zone features.
2. **ML Training & SHAP** (`backend/app/ml/training/train.py`, `backend/app/ml/explainability/shap_explainer.py`):
   - Compares OC-rating rule baseline, Logistic Regression, Random Forest, and XGBoost on a geographic split (held-out taluk/district) and stratified split, plus imbalance study (`none`, `class_weight`, `smote`).
   - Trains both **Full-feature** and **Minimal-input** (`pH`, `EC`, `OC`, agro-climatic zone) models.
   - Generates real per-prediction SHAP explanations in English and Kannada.
3. **Fertilizer Advisory Engine** (`backend/app/advisory/engine.py`, `crops_rdf.json`):
   - Supports 6 Karnataka crops (Paddy, Maize, Ragi, Jowar, Groundnut, Red gram) using UAS Bengaluru Package of Practices RDFs.
   - Applies cereal N adjustments (±25%) and distinct legume starter-dose rules, converts nutrients to DAP (18-46-0), Urea (46% N), and MOP (60% K2O) per acre (÷ 2.471) without double-counting DAP nitrogen, and triggers pH (<6.5 lime, >8.5 gypsum) and EC (>2.0 salinity) alerts.
4. **FastAPI + SQLite/PostgreSQL** (`backend/app/main.py`):
   - Versioned REST API (`/api/v1/*`) with OpenAPI docs at `/docs`, ReportLab PDF advisory cards, and gTTS Kannada/English voice fallback.
5. **Offline-First Bilingual React PWA** (`frontend/`):
   - React + TypeScript + Tailwind CSS + Vite PWA (`vite-plugin-pwa` Service Worker + IndexedDB `idb` caching & offline sync queue) with full English & Kannada UI and Web Speech API voice readout.

## Quick Start

### 1. Backend Setup
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r backend/requirements.txt
python scripts/train_models.py
cd backend
uvicorn app.main:app --reload --port 8000
```
API docs: http://127.0.0.1:8000/docs

### 2. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
App URL: http://localhost:5173

### 3. Run Tests
```powershell
$env:PYTHONPATH="backend"
.\.venv\Scripts\pytest.exe backend/tests -v
```
