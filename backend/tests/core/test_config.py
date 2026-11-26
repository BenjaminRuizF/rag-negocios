import pytest

from pathlib import Path

from app.core.config import (
    Settings,
    WorkspaceAlreadyExistsError,
    WorkspaceNotFoundError,
    create_workspace_config,
    list_workspace_ids,
    load_workspace_config,
    resolve_data_dir,
    workspace_docs_dir,
)

_BACKEND_DIR = Path(__file__).resolve().parents[2]


def test_resolve_data_dir_relative_path_is_anchored_to_backend(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)

    assert resolve_data_dir(Path("./data")) == (_BACKEND_DIR / "data").resolve()


def test_resolve_data_dir_keeps_absolute_path(tmp_path):
    assert resolve_data_dir(tmp_path / "indice") == tmp_path / "indice"


def test_workspace_docs_dir_points_to_docs_folder():
    docs = workspace_docs_dir("gimnasio-demo")

    assert docs.name == "docs"
    assert (docs / "tarifas.pdf").is_file()


def test_workspace_docs_dir_blocks_path_traversal():
    with pytest.raises(WorkspaceNotFoundError):
        workspace_docs_dir("../backend")


@pytest.mark.parametrize(
    "workspace_id", ["GIMNASIO-DEMO", "gimnasio-demo.", "gimnasio-demo/.", "academia-demo/../gimnasio-demo", ""]
)
def test_non_canonical_workspace_ids_are_rejected(workspace_id):
    with pytest.raises(WorkspaceNotFoundError):
        load_workspace_config(workspace_id)


def test_list_workspace_ids_includes_demo_workspaces():
    assert {"gimnasio-demo", "academia-demo"} <= set(list_workspace_ids())


def test_load_workspace_config_reads_gimnasio_demo():
    config = load_workspace_config("gimnasio-demo")

    assert config.workspace == "gimnasio-demo"
    assert config.modelo.proveedor == "gemini"
    assert config.modelo.nombre == "gemini-3.5-flash-lite"
    assert config.embeddings.nombre == "intfloat/multilingual-e5-base"
    assert config.recuperacion.fragmentos == 5


def test_load_workspace_config_raises_for_unknown_workspace():
    with pytest.raises(WorkspaceNotFoundError):
        load_workspace_config("no-existe")


@pytest.mark.parametrize("workspace_id", ["../../../etc", "..", "gimnasio-demo/../../etc"])
def test_load_workspace_config_blocks_path_traversal(workspace_id):
    with pytest.raises(WorkspaceNotFoundError):
        load_workspace_config(workspace_id)


def test_load_workspace_config_applies_defaults(tmp_path, monkeypatch):
    workspace_dir = tmp_path / "minimo-demo"
    workspace_dir.mkdir()
    (workspace_dir / "config.yaml").write_text(
        """
workspace: minimo-demo
modelo:
  proveedor: gemini
  nombre: gemini-test
embeddings:
  proveedor: local
  nombre: modelo-test
recuperacion: {}
mensaje_sin_respuesta: Sin informacion.
""",
        encoding="utf-8",
    )
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)

    config = load_workspace_config("minimo-demo")

    assert config.idioma == "es"
    assert config.tono is None
    assert config.recuperacion.fragmentos == 5
    assert config.recuperacion.metrica == "cosine"
    assert config.reglas_extra == []


def test_create_workspace_config_writes_yaml_and_docs_dir(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    settings = Settings(
        _env_file=None, gemini_api_key="fake", gemini_model="modelo-generador", gemini_judge_model="modelo-juez"
    )

    config_path = create_workspace_config("nuevo-demo", "Nuevo Negocio", settings)

    assert config_path == tmp_path / "nuevo-demo" / "config.yaml"
    assert (tmp_path / "nuevo-demo" / "docs").is_dir()

    config = load_workspace_config("nuevo-demo")
    assert config.nombre == "Nuevo Negocio"
    assert config.modelo.nombre == "modelo-generador"
    assert config.embeddings.nombre == settings.embeddings_model
    assert config.mensaje_sin_respuesta


@pytest.mark.parametrize("workspace_id", ["Negocio-Invalido", "nuevo.", ""])
def test_create_workspace_config_rejects_invalid_id(tmp_path, monkeypatch, workspace_id):
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    settings = Settings(_env_file=None, gemini_api_key="fake", gemini_model="m", gemini_judge_model="j")

    with pytest.raises(ValueError):
        create_workspace_config(workspace_id, "Nombre", settings)


def test_create_workspace_config_conflicts_when_already_exists(tmp_path, monkeypatch):
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    settings = Settings(_env_file=None, gemini_api_key="fake", gemini_model="m", gemini_judge_model="j")
    create_workspace_config("nuevo-demo", "Nombre", settings)

    with pytest.raises(WorkspaceAlreadyExistsError):
        create_workspace_config("nuevo-demo", "Otro nombre", settings)


def test_settings_reads_from_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setenv("GEMINI_MODEL", "fake-model")
    monkeypatch.setenv("GEMINI_JUDGE_MODEL", "fake-judge-model")

    settings = Settings(_env_file=None)

    assert settings.gemini_api_key == "fake-key"
    assert settings.gemini_model == "fake-model"
    assert settings.gemini_judge_model == "fake-judge-model"
    assert settings.embeddings_model == "intfloat/multilingual-e5-base"
