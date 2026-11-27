import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db_connection
from app.main import app
from app.services.db import connect

_CONFIG = """
workspace: {id}
{nombre}
modelo:
  proveedor: gemini
  nombre: gemini-test
embeddings:
  proveedor: local
  nombre: modelo-test
recuperacion: {{}}
mensaje_sin_respuesta: Sin informacion.
"""


def _write(root, workspace_id: str, nombre_line: str = "") -> None:
    (root / workspace_id).mkdir()
    (root / workspace_id / "config.yaml").write_text(
        _CONFIG.format(id=workspace_id, nombre=nombre_line), encoding="utf-8"
    )


@pytest.fixture
def workspaces_root(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def create_client(workspaces_root):
    conn = connect(":memory:")
    app.dependency_overrides[get_db_connection] = lambda: conn
    yield TestClient(app), workspaces_root, conn
    app.dependency_overrides.clear()


def test_create_workspace_writes_config_and_appears_in_list(create_client):
    client, root, conn = create_client

    response = client.post("/workspaces", json={"id": "nuevo-demo", "nombre": "Nuevo Negocio"})

    assert response.status_code == 201
    body = response.json()
    assert {k: body[k] for k in ("id", "nombre")} == {"id": "nuevo-demo", "nombre": "Nuevo Negocio"}
    assert len(body["clave"]) >= 40
    assert (root / "nuevo-demo" / "config.yaml").is_file()
    assert (root / "nuevo-demo" / "docs").is_dir()
    assert conn.execute("SELECT nombre FROM workspaces WHERE id = 'nuevo-demo'").fetchone()["nombre"] == (
        "Nuevo Negocio"
    )

    listado = client.get("/workspaces")
    assert {"id": "nuevo-demo", "nombre": "Nuevo Negocio"} in listado.json()


def test_create_workspace_rejects_invalid_id(create_client):
    client, *_ = create_client

    response = client.post("/workspaces", json={"id": "Negocio Invalido", "nombre": "x"})

    assert response.status_code == 400


def test_create_workspace_conflicts_when_already_exists(create_client):
    client, root, _conn = create_client
    _write(root, "existente-demo")

    response = client.post("/workspaces", json={"id": "existente-demo", "nombre": "x"})

    assert response.status_code == 409


def test_lists_real_workspaces_with_display_names():
    response = TestClient(app).get("/workspaces")

    assert response.status_code == 200
    by_id = {w["id"]: w["nombre"] for w in response.json()}
    assert by_id["gimnasio-demo"] == "FitZone (gimnasio)"
    assert by_id["academia-demo"] == "LinguaViva (academia)"
    assert by_id["fisioterapia-demo"] == "FisioVida (fisioterapia)"


def test_workspaces_are_sorted_and_name_defaults_to_id(workspaces_root):
    _write(workspaces_root, "zeta-demo", "nombre: Zeta")
    _write(workspaces_root, "alfa-demo")

    response = TestClient(app).get("/workspaces")

    assert response.json() == [{"id": "alfa-demo", "nombre": "alfa-demo"}, {"id": "zeta-demo", "nombre": "Zeta"}]


def test_invalid_config_is_skipped_without_breaking_the_list(workspaces_root):
    _write(workspaces_root, "alfa-demo")
    (workspaces_root / "roto-demo").mkdir()
    (workspaces_root / "roto-demo" / "config.yaml").write_text("workspace: roto-demo\n", encoding="utf-8")
    (workspaces_root / "yaml-demo").mkdir()
    (workspaces_root / "yaml-demo" / "config.yaml").write_text("workspace: [sin cerrar\n", encoding="utf-8")

    response = TestClient(app).get("/workspaces")

    assert response.status_code == 200
    assert [w["id"] for w in response.json()] == ["alfa-demo"]


def test_unreadable_config_and_mismatched_workspace_key_are_skipped(workspaces_root):
    _write(workspaces_root, "alfa-demo")
    (workspaces_root / "binario-demo").mkdir()
    (workspaces_root / "binario-demo" / "config.yaml").write_bytes(b"workspace: \xff\xfe\x00 no es utf-8")
    (workspaces_root / "otro-demo").mkdir()
    (workspaces_root / "otro-demo" / "config.yaml").write_text(
        _CONFIG.format(id="alfa-demo", nombre=""), encoding="utf-8"
    )

    response = TestClient(app).get("/workspaces")

    assert response.status_code == 200
    assert [w["id"] for w in response.json()] == ["alfa-demo"]


def test_folder_with_non_canonical_name_is_not_listed(workspaces_root):
    _write(workspaces_root, "alfa-demo")
    (workspaces_root / "Mayusculas").mkdir()
    (workspaces_root / "Mayusculas" / "config.yaml").write_text("workspace: Mayusculas\n", encoding="utf-8")

    response = TestClient(app).get("/workspaces")

    assert [w["id"] for w in response.json()] == ["alfa-demo"]
