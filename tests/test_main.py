import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../')))

from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_read_root():
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {
        "project": "RevPilot",
        "status": "running"
    }

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy"
    }


def test_production_access_is_fail_closed(monkeypatch):
    monkeypatch.setenv("ENVIRONMENT", "production")
    monkeypatch.delenv("LEDGERHEART_API_TOKEN", raising=False)
    assert client.get("/overview").status_code == 503
    monkeypatch.setenv("LEDGERHEART_API_TOKEN", "test-only")
    for path in ["/overview", "/dashboard?year=2023", "/intelligence?year=2023"]:
        assert client.get(path).status_code == 401
    assert client.post("/query", json={"question": "Revenue?"}).status_code == 401
    headers = {"Authorization": "Bearer test-only"}
    assert client.get("/dashboard?year=2040", headers=headers).status_code == 200
    assert client.get("/dashboard?year=2040&workspace=other", headers=headers).status_code == 422
    assert client.post("/intelligence/ask", headers=headers, json={
        "workspace": "other", "year": 2023, "quarter": 1, "question": "Revenue?"
    }).status_code == 422
    assert client.post("/query", headers=headers, json={"question": "   "}).status_code == 422
