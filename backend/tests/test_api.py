"""API smoke tests via FastAPI TestClient (includes the async job flow)."""
import io
import time

from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

CUSTOMERS = b"""customer_id,full_name,email,phone_number,city,signup_date
251212,Shanaya Madan,a@b.com,7332867654,Chennai,2023-04-21
251212,Dup,c@d.com,9876543210,Mumbai,2024-01-01
9,Bad Phone,x@y.com,123,Delhi,2024-13-40
"""


def test_health():
    with TestClient(app) as c:
        r = c.get("/api/health")
        assert r.status_code == 200 and r.json()["status"] == "ok"


def test_config_endpoints():
    with TestClient(app) as c:
        assert {t["key"] for t in c.get("/api/config/templates").json()} >= {
            "customers", "orders", "products", "payments"}
        assert len(c.get("/api/config/countries").json()) >= 5
        assert c.get("/api/config/sample/orders").text.startswith("order_id")


def test_upload_process_and_download():
    with TestClient(app) as c:
        r = c.post(
            "/api/uploads",
            files={"file": ("customers.csv", io.BytesIO(CUSTOMERS), "text/csv")},
            data={"dataset_type": "customers", "default_country": "IN", "chunk_size": "1000"},
        )
        assert r.status_code == 201
        job_id = r.json()["id"]

        job = {}
        for _ in range(50):
            job = c.get(f"/api/jobs/{job_id}").json()
            if job["status"] in ("completed", "failed"):
                break
            time.sleep(0.1)

        assert job["status"] == "completed"
        assert job["total_rows"] == 3
        assert job["valid_rows"] == 1          # row 1 valid; dup + bad phone rejected
        assert job["invalid_rows"] == 2

        cleaned = c.get(f"/api/jobs/{job_id}/download/cleaned")
        assert cleaned.status_code == 200
        assert "+917332867654" in cleaned.text

        assert c.get(f"/api/jobs/{job_id}/download/bundle").status_code == 200
        assert c.get(f"/api/jobs/{job_id}/preview").json()["rows"]


def test_unknown_dataset_rejected():
    with TestClient(app) as c:
        r = c.post(
            "/api/uploads",
            files={"file": ("x.csv", io.BytesIO(b"a,b\n1,2\n"), "text/csv")},
            data={"dataset_type": "nope"},
        )
        assert r.status_code == 400


def test_upload_size_limit_is_enforced(monkeypatch):
    monkeypatch.setattr(settings, "max_upload_mb", 0, raising=False)
    with TestClient(app) as c:
        r = c.post(
            "/api/uploads",
            files={"file": ("customers.csv", io.BytesIO(CUSTOMERS), "text/csv")},
            data={"dataset_type": "customers", "default_country": "IN", "chunk_size": "1000"},
        )
        assert r.status_code == 413
