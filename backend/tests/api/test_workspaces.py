import pytest
from fastapi.testclient import TestClient

from app.main import app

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
