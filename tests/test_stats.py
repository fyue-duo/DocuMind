from fastapi.testclient import TestClient

from app import main, usage


def test_stats_endpoint():
    usage.reset()
    client = TestClient(main.app)

    response = client.get("/api/stats")

    assert response.status_code == 200
    assert response.json()["chat_requests"] == 0
    assert "cost_estimate" in response.json()