from fastapi.testclient import TestClient

from app.main import app


def test_get_workspace_config_returns_real_config():
    client = TestClient(app)

    response = client.get("/workspaces/gimnasio-demo/config")

    assert response.status_code == 200
    body = response.json()
    assert body["workspace"] == "gimnasio-demo"
    assert body["modelo"]["proveedor"] == "gemini"


def test_get_workspace_config_404_for_unknown_workspace():
    client = TestClient(app)

    response = client.get("/workspaces/no-existe/config")

    assert response.status_code == 404
