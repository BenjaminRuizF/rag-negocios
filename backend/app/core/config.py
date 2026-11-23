from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=_REPO_ROOT / ".env", env_file_encoding="utf-8")

    gemini_api_key: str
    gemini_model: str
    gemini_judge_model: str
    embeddings_model: str = "intfloat/multilingual-e5-base"
    data_dir: Path = Path("./data")


class ModeloConfig(BaseModel):
    proveedor: str
    nombre: str
    temperatura: float = 0.1
    max_tokens: int = 1000
    timeout_segundos: float = 30


class EmbeddingsConfig(BaseModel):
    proveedor: str
    nombre: str


class RecuperacionConfig(BaseModel):
    fragmentos: int = 5
    metrica: str = "cosine"
    umbral: float | None = None
    tamano_fragmento: int = 800
    solape: int = 100
    reranking: bool = False


class WorkspaceConfig(BaseModel):
    workspace: str
    idioma: str = "es"
    tono: str | None = None
    modelo: ModeloConfig
    embeddings: EmbeddingsConfig
    recuperacion: RecuperacionConfig
    reglas_extra: list[str] = []
    mensaje_sin_respuesta: str


class WorkspaceNotFoundError(Exception):
    pass


def _workspaces_root() -> Path:
    return _REPO_ROOT / "workspaces"


def load_workspace_config(workspace_id: str) -> WorkspaceConfig:
    root = _workspaces_root().resolve()
    config_path = (root / workspace_id / "config.yaml").resolve()
    if root not in config_path.parents or not config_path.is_file():
        raise WorkspaceNotFoundError(f"Workspace '{workspace_id}' not found")
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return WorkspaceConfig.model_validate(data)
