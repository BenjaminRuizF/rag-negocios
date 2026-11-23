import pytest

from app.core.config import Settings, WorkspaceNotFoundError, load_workspace_config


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


def test_settings_reads_from_environment(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "fake-key")
    monkeypatch.setenv("GEMINI_MODEL", "fake-model")
    monkeypatch.setenv("GEMINI_JUDGE_MODEL", "fake-judge-model")

    settings = Settings(_env_file=None)

    assert settings.gemini_api_key == "fake-key"
    assert settings.gemini_model == "fake-model"
    assert settings.gemini_judge_model == "fake-judge-model"
    assert settings.embeddings_model == "intfloat/multilingual-e5-base"
