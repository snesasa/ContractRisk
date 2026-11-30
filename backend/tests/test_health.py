import pytest
from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["database"] == "connected"
    assert data["version"] == "1.0.0"

def test_contracts_empty_list():
    response = client.get("/api/contracts")
    assert response.status_code == 200
    assert isinstance(response.json(), list)
