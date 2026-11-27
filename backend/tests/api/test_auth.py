"""Real access control (no stand-ins): per-workspace keys and the
administration key, SDD 13."""

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.api.auth import require_admin, require_workspace_access
from app.api.deps import get_db_connection, get_settings
from app.core.config import Settings
from app.main import app
from app.services.access_keys import hash_key, set_workspace_key, verify_workspace_key
from app.services.db import connect

pytestmark = pytest.mark.auth_real

_ADMIN_KEY = "clave-admin-de-prueba"
_CONFIG = """
workspace: {id}
modelo:
  proveedor: gemini
  nombre: gemini-test
embeddings:
  proveedor: local
  nombre: modelo-test
recuperacion: {{}}
mensaje_sin_respuesta: Sin informacion.
"""


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    for workspace_id in ("alfa-demo", "beta-demo"):
        (tmp_path / workspace_id / "docs").mkdir(parents=True)
        (tmp_path / workspace_id / "config.yaml").write_text(_CONFIG.format(id=workspace_id), encoding="utf-8")
    conn = connect(":memory:")
    keys = {ws: set_workspace_key(conn, ws) for ws in ("alfa-demo", "beta-demo")}
    settings = Settings(
        _env_file=None, gemini_api_key="fake", gemini_model="m", gemini_judge_model="j", admin_api_key=_ADMIN_KEY
    )
    app.dependency_overrides[get_db_connection] = lambda: conn
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app), keys, conn, settings
    app.dependency_overrides.clear()


def _bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


@pytest.mark.parametrize(
    "method,path",
    [
        ("get", "/workspaces/alfa-demo/config"),
        ("get", "/workspaces/alfa-demo/documents"),
        ("get", "/workspaces/alfa-demo/documents/faq/contenido"),
        ("delete", "/workspaces/alfa-demo/documents/faq"),
        ("post", "/workspaces/alfa-demo/chat"),
    ],
)
def test_workspace_endpoints_reject_missing_wrong_and_foreign_keys(setup, method, path):
    client, keys, *_ = setup

    for headers in ({}, _bearer("clave-inventada"), _bearer(keys["beta-demo"])):
        response = client.request(method, path, headers=headers, json={"pregunta": "p"})
        assert response.status_code == 401, (path, headers)
        assert response.json()["detail"] == "Clave de acceso no valida"


def _api_routes(routes) -> list[APIRoute]:
    """All API routes, flattening included routers (this FastAPI version
    keeps them nested instead of copying their routes into app.routes)."""
    flat: list[APIRoute] = []
    for route in routes:
        if hasattr(route, "original_router"):
            flat.extend(_api_routes(route.original_router.routes))
        elif isinstance(route, APIRoute):
            flat.append(route)
    return flat


def _route_dependencies(route: APIRoute) -> set:
    return {dep.call for dep in route.dependant.dependencies}


def test_every_workspace_route_requires_its_key():
    """Structural guard: a new /workspaces/{workspace_id}/... route without
    the access check makes this fail, even if nobody writes a test for it."""
    workspace_routes = [r for r in _api_routes(app.routes) if "{workspace_id}" in r.path]

    assert len(workspace_routes) >= 5
    for route in workspace_routes:
        assert require_workspace_access in _route_dependencies(route), route.path


def test_create_workspace_route_requires_admin():
    create = next(r for r in _api_routes(app.routes) if r.path == "/workspaces" and "POST" in r.methods)

    assert require_admin in _route_dependencies(create)


def test_document_upload_rejects_foreign_key(setup):
    client, keys, *_ = setup

    response = client.post(
        "/workspaces/alfa-demo/documents",
        headers=_bearer(keys["beta-demo"]),
        files={"file": ("nota.txt", b"texto", "text/plain")},
    )

    assert response.status_code == 401


def test_own_key_grants_access(setup):
    client, keys, *_ = setup

    response = client.get("/workspaces/alfa-demo/config", headers=_bearer(keys["alfa-demo"]))

    assert response.status_code == 200
    assert response.json()["workspace"] == "alfa-demo"


def test_unknown_workspace_is_404_before_checking_the_key(setup):
    client, keys, *_ = setup

    assert client.get("/workspaces/no-existe/config", headers=_bearer(keys["alfa-demo"])).status_code == 404


def test_invalid_config_does_not_break_authentication(setup, tmp_path):
    client, *_ = setup
    (tmp_path / "alfa-demo" / "config.yaml").write_text("workspace: [roto\n", encoding="utf-8")

    assert client.get("/workspaces/alfa-demo/documents").status_code == 401


def test_admin_key_is_not_a_workspace_key(setup):
    client, *_ = setup

    assert client.get("/workspaces/alfa-demo/config", headers=_bearer(_ADMIN_KEY)).status_code == 401


def test_workspace_list_and_health_stay_public(setup):
    client, *_ = setup

    assert client.get("/health").status_code == 200
    assert [w["id"] for w in client.get("/workspaces").json()] == ["alfa-demo", "beta-demo"]


def test_create_workspace_requires_admin_key(setup):
    client, keys, *_ = setup
    payload = {"id": "gamma-demo", "nombre": "Gamma"}

    assert client.post("/workspaces", json=payload).status_code == 401
    assert client.post("/workspaces", json=payload, headers=_bearer(keys["alfa-demo"])).status_code == 401


def test_admin_creates_workspace_and_its_key_works(setup):
    client, _keys, conn, _settings = setup

    response = client.post("/workspaces", json={"id": "gamma-demo", "nombre": "Gamma"}, headers=_bearer(_ADMIN_KEY))

    assert response.status_code == 201
    clave = response.json()["clave"]
    assert client.get("/workspaces/gamma-demo/config", headers=_bearer(clave)).status_code == 200
    stored = conn.execute("SELECT hash FROM claves_acceso WHERE workspace_id = 'gamma-demo'").fetchone()["hash"]
    assert stored == hash_key(clave)
    assert clave not in stored


def test_administration_disabled_without_admin_key(setup):
    client, _keys, _conn, settings = setup
    app.dependency_overrides[get_settings] = lambda: settings.model_copy(update={"admin_api_key": None})

    response = client.post("/workspaces", json={"id": "gamma-demo", "nombre": "Gamma"}, headers=_bearer(""))

    assert response.status_code == 403


def test_regenerating_a_key_invalidates_the_previous_one():
    conn = connect(":memory:")
    old = set_workspace_key(conn, "alfa-demo")
    new = set_workspace_key(conn, "alfa-demo")

    assert old != new
    assert not verify_workspace_key(conn, "alfa-demo", old)
    assert verify_workspace_key(conn, "alfa-demo", new)
    assert not verify_workspace_key(conn, "beta-demo", new)
