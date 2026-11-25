import re
from pathlib import Path

import yaml
from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict

_REPO_ROOT = Path(__file__).resolve().parents[3]
_BACKEND_DIR = _REPO_ROOT / "backend"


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
    # Display name (SDD 8.1: workspace = ID, nombre, ruta); defaults to the id.
    nombre: str | None = None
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


def resolve_data_dir(data_dir: Path) -> Path:
    """A relative DATA_DIR always resolves against backend/, never the cwd.

    The API (`cd backend && uvicorn ...`), eval/run_eval.py and
    scripts/ingest.py must all read the same index regardless of the
    directory they are launched from.
    """
    if data_dir.is_absolute():
        return data_dir
    return (_BACKEND_DIR / data_dir).resolve()


_WORKSPACE_ID = re.compile(r"[a-z0-9][a-z0-9-]*")


def workspace_config_path(workspace_id: str) -> Path:
    """Validated path to a workspace's config.yaml; rejects unknown ids and path traversal.

    Only canonical ids are accepted (lowercase letters, digits and
    hyphens). Variants that resolve to the same folder on a
    case-insensitive filesystem, like 'GIMNASIO-DEMO' or
    'gimnasio-demo.', would otherwise create a duplicate Chroma
    collection and duplicate SQLite rows under a different id.
    """
    if not _WORKSPACE_ID.fullmatch(workspace_id):
        raise WorkspaceNotFoundError(f"Workspace '{workspace_id}' not found")
    root = _workspaces_root().resolve()
    config_path = (root / workspace_id / "config.yaml").resolve()
    if root not in config_path.parents or not config_path.is_file():
        raise WorkspaceNotFoundError(f"Workspace '{workspace_id}' not found")
    return config_path


def workspace_docs_dir(workspace_id: str) -> Path:
    return workspace_config_path(workspace_id).parent / "docs"


def list_workspace_ids() -> list[str]:
    root = _workspaces_root()
    return sorted(p.name for p in root.iterdir() if (p / "config.yaml").is_file())


def load_workspace_config(workspace_id: str) -> WorkspaceConfig:
    config_path = workspace_config_path(workspace_id)
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return WorkspaceConfig.model_validate(data)
