from fastapi.testclient import TestClient

from app import main


def test_token_required(monkeypatch):
    monkeypatch.setattr(main, "API_TOKEN", "secret")
    client = TestClient(main.app)

    assert client.get("/api/documents").status_code == 401
    assert client.get(
        "/api/documents",
        headers={"Authorization": "Bearer wrong"},
    ).status_code == 401
    assert client.get(
        "/api/documents",
        headers={"Authorization": "Bearer secret"},
    ).status_code == 200
    assert client.post(
        "/api/chat",
        json={"question": "测试"},
    ).status_code == 401


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(main, "API_TOKEN", "")
    monkeypatch.setattr(main, "RATE_LIMIT_PER_MINUTE", 1)
    main._rate_hits.clear()

    client = TestClient(main.app)

    assert client.get("/api/documents").status_code == 200
    assert client.get("/api/documents").status_code == 429

    main._rate_hits.clear()


def test_security_headers():
    client = TestClient(main.app)
    response = client.get("/api/health")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"


def test_cors_rejects_unknown_origin():
    client = TestClient(main.app)
    response = client.get(
        "/api/health",
        headers={"Origin": "http://evil.example"},
    )

    assert "access-control-allow-origin" not in response.headers