# SoilSense Deployment & Database Backup Guide

## 1. Environment Variables
Copy `.env.example` to `.env` and configure:
- `DATABASE_URL`: Defaults to `sqlite:///./soilsense.db`. For PostgreSQL in production:
  `postgresql+psycopg2://user:password@host:5432/soilsense`
- `CORS_ORIGINS`: Comma-separated or JSON list of allowed frontend origins.

## 2. Production Build
1. Build frontend static PWA bundle:
   ```powershell
   cd frontend
   npm run build
   ```
   The `frontend/dist/` folder contains `sw.js`, `manifest.webmanifest`, and hashed assets ready to serve via Nginx, Caddy, or Cloudflare Pages.

2. Run FastAPI with Uvicorn workers:
   ```powershell
   cd backend
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
   ```

## 3. Database Backup
- **SQLite**: Back up `soilsense.db` safely using SQLite's online backup API:
  ```powershell
  python -c "import sqlite3; src=sqlite3.connect('soilsense.db'); dst=sqlite3.connect('soilsense_backup.db'); src.backup(dst); dst.close(); src.close()"
  ```
- **PostgreSQL**: Schedule `pg_dump -Fc soilsense > soilsense_$(date +%F).dump`.
