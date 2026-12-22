from fastapi.testclient import TestClient
from app import app


def test_home_and_empty_data_api():
    client = TestClient(app)
    home = client.get("/")
    assert home.status_code == 200
    assert "Competitive Analysis AI Assistant" in home.text
    data = client.get("/api/data")
    assert data.status_code == 200
    assert data.json()["metrics"]["insurers"] == 0
