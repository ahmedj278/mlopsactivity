from fastapi.testclient import TestClient
from nvda.api import app

def test_health():
    r=TestClient(app).get("/health")
    assert r.status_code==200 and r.json()["status"]=="ok"

def test_metrics_exposed(): assert TestClient(app).get("/metrics").status_code==200
