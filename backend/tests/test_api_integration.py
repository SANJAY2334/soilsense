"""End-to-end API and database integration tests for SoilSense."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.init_db import init_db_and_seed
from app.database.session import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_soilsense.db"
    engine = create_engine(f"sqlite:///{db_file.as_posix()}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    init_db_and_seed(db)
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def test_end_to_end_farmer_prediction_advisory_pdf_feedback(client):
    # 1. Health check
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"
    assert h.json()["crops_seeded"] == 6

    # 2. Create farmer
    f_res = client.post(
        "/api/v1/farmers",
        json={
            "name": "Ramesh Gowda",
            "phone": "9876543210",
            "village": "Chikkamadure",
            "taluk": "Challakere",
            "district": "Chitradurga",
            "preferred_language": "kn",
            "farm_size_acres": 2.0,
            "primary_crop_code": "ragi",
        },
    )
    assert f_res.status_code == 201
    farmer_id = f_res.json()["id"]

    # 3. Predict + SHAP + Advisory + Persist
    p_res = client.post(
        "/api/v1/predictions",
        json={
            "farmer_id": farmer_id,
            "district": "Chitradurga",
            "taluk": "Hosadurga",
            "village": "Mathodu",
            "crop_code": "ragi",
            "farm_size_acres": 2.0,
            "P": 18.0,
            "K": 160.0,
            "OC": 0.39,
            "pH": 6.1,
            "EC": 2.4,
            "mode": "auto",
            "save_to_db": True,
        },
    )
    assert p_res.status_code == 200
    body = p_res.json()
    pred_id = body["prediction_id"]
    report_id = body["soil_report_id"]
    assert body["prediction"]["predicted_status"] in {"LOW", "MEDIUM", "HIGH"}
    assert len(body["advisory"]["soil_alerts"]) == 2  # pH < 6.5 and EC > 2.0

    # 4. SHAP explanation endpoint
    exp_res = client.get(f"/api/v1/predictions/{pred_id}/explanation")
    assert exp_res.status_code == 200
    assert len(exp_res.json()["top_factors"]) > 0

    # 5. PDF report download
    pdf_res = client.get(f"/api/v1/reports/{report_id}/pdf")
    assert pdf_res.status_code == 200
    assert pdf_res.headers["content-type"] == "application/pdf"
    assert pdf_res.content[:4] == b"%PDF"

    # 6. Feedback submission & retrieval
    fb_res = client.post(
        "/api/v1/feedback",
        json={
            "farmer_id": farmer_id,
            "prediction_id": pred_id,
            "rating": 5,
            "helpful": True,
            "language": "kn",
            "comments": "ತುಂಬಾ ಉಪಯುಕ್ತ ಮಾಹಿತಿ",
        },
    )
    assert fb_res.status_code == 201
    assert len(client.get("/api/v1/feedback").json()) == 1

    # 7. Crops & editable RDF
    crops = client.get("/api/v1/crops").json()
    assert len(crops) == 6

    # 8. Auth Register, Login & Me
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Lakshmi Devi",
            "phone": "9988776655",
            "password": "pass1234",
            "district": "Chitradurga",
            "taluk": "Challakere",
            "village": "Doddaullarthy",
            "preferred_language": "kn",
            "farm_size_acres": 1.5,
            "primary_crop_code": "groundnut",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    assert reg.json()["farmer"]["name"] == "Lakshmi Devi"

    login = client.post(
        "/api/v1/auth/login",
        json={"phone": "9988776655", "password": "pass1234"},
    )
    assert login.status_code == 200
    assert login.json()["farmer"]["phone"] == "9988776655"

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["name"] == "Lakshmi Devi"
