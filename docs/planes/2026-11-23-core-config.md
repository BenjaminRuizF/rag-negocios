# `core/config.py`: settings y config.yaml por workspace

- **Fecha de aprobación:** 2026-11-23
- **Commit:** (pendiente)

## Contexto

Primera pieza del bloque "API y SSE" (que he partido en 4 sub-bloques:
config, pipeline RAG de consulta, SQLite, y la API/SSE en sí). Sin esto,
nada puede saber qué workspaces existen ni con qué parámetros — ni la API,
ni un futuro script de consulta por terminal.

Dos responsabilidades, ambas en `backend/app/core/config.py` como fija la
estructura del SDD (sección 16):

1. **`Settings`** (pydantic-settings): las variables de `.env`
   (`GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_JUDGE_MODEL`,
   `EMBEDDINGS_MODEL`, `DATA_DIR` — ya existen en `.env`/`.env.example`,
   confirmado). Es el único sitio que lee `.env`; de aquí en adelante, lo
   que construya los adaptadores (`LocalEmbedder`, `GeminiProvider`,
   `ChromaVectorStore`) les pasa los valores ya resueltos, igual que hace
   ahora mismo cada test o demo manual a mano.
2. **`WorkspaceConfig`**: modelo pydantic que valida
   `workspaces/<id>/config.yaml` contra el esquema exacto de la sección 6
   del SDD, y una función `load_workspace_config(workspace_id)` que lo
   carga.

**Validación de workspace — la parte que más importa aquí**: "el
workspace se valida en backend; el identificador del cliente no es
autorización" es una regla que no se rompe. `load_workspace_config` por
tanto:
- Resuelve `workspaces/<id>/config.yaml` y comprueba que la ruta
  resultante sigue dentro de `workspaces/` tras resolver symlinks/`..` —
  evita que un `workspace_id` como `"../../etc"` escape del directorio
  (hoy nadie lo llama con input de cliente, pero es la función que la API
  usará para eso, así que el guardado se hace aquí, no se aplaza).
- Si no existe o escapa del directorio, lanza `WorkspaceNotFoundError`
  (tipo propio, para que la futura capa de API la distinga de otros
  errores y devuelva 404 sin filtrar detalles).

Este bloque **no incluye**: SQLite (sub-bloque aparte), `rag/pipeline.py`
(usa esto pero es el siguiente sub-bloque), ni los propios
`config.yaml` de un tercer negocio (solo gimnasio-demo y academia-demo,
que ya existen como workspaces).

## Diseño

### `backend/app/core/config.py`

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[3] / ".env",
        env_file_encoding="utf-8",
    )

    gemini_api_key: str
    gemini_model: str
    gemini_judge_model: str
    embeddings_model: str = "intfloat/multilingual-e5-base"
    data_dir: Path = Path("./data")
```

`env_file` como ruta absoluta calculada desde `__file__` (no `"../.env"`
relativo al cwd): así `Settings()` funciona igual se invoque desde
`backend/` (como ya hacen `uvicorn`/`pytest` según los comandos del
`CLAUDE.md`) o desde cualquier otro sitio.

```python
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
    return Path(__file__).resolve().parents[3] / "workspaces"


def load_workspace_config(workspace_id: str) -> WorkspaceConfig:
    root = _workspaces_root().resolve()
    config_path = (root / workspace_id / "config.yaml").resolve()
    if root not in config_path.parents or not config_path.is_file():
        raise WorkspaceNotFoundError(f"Workspace '{workspace_id}' not found")
    data = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    return WorkspaceConfig.model_validate(data)
```

- Claves en español, tal como las define el SDD (convención de
  `CLAUDE.md`); nombres de clase/función en inglés salvo los campos del
  propio esquema del `config.yaml`.
- Sin caché de `WorkspaceConfig`: se relee cada vez. Es un fichero
  pequeño en disco local; cachear ahora sería optimización prematura sin
  un caso de uso que lo necesite todavía.

### `workspaces/gimnasio-demo/config.yaml` y `workspaces/academia-demo/config.yaml`

Siguiendo el ejemplo exacto de la sección 6 del SDD (que ya usa
`gimnasio-demo`), con el modelo real elegido
(`docs/proveedores.md`: `gemini-3.5-flash-lite`):

```yaml
workspace: gimnasio-demo
idioma: es
tono: cercano y profesional

modelo:
  proveedor: gemini
  nombre: gemini-3.5-flash-lite
  temperatura: 0.1
  max_tokens: 1000
  timeout_segundos: 30

embeddings:
  proveedor: local
  nombre: intfloat/multilingual-e5-base

recuperacion:
  fragmentos: 5
  metrica: cosine
  umbral: null
  tamano_fragmento: 800
  solape: 100
  reranking: false

reglas_extra:
  - No dar precios que no aparezcan en los documentos.

mensaje_sin_respuesta: >
  No tengo esa información en los documentos disponibles.
```

(`academia-demo/config.yaml` es igual salvo `workspace: academia-demo`.)

### Tests — `backend/tests/core/test_config.py`

- `load_workspace_config("gimnasio-demo")` carga el fichero real recién
  creado: `workspace == "gimnasio-demo"`, `modelo.proveedor == "gemini"`,
  `modelo.nombre == "gemini-3.5-flash-lite"`.
- Workspace inexistente → `WorkspaceNotFoundError`.
- Intento de escape (`workspace_id="../../../etc"` o con `/` embebido) →
  `WorkspaceNotFoundError`, nunca una ruta fuera de `workspaces/`.
- Un `config.yaml` mínimo en `tmp_path` (solo campos obligatorios) carga
  bien y aplica los valores por defecto (`idioma="es"`,
  `recuperacion.fragmentos == 5`, etc.) — para esto, el test construye su
  propio árbol de ficheros y apunta `_workspaces_root` a él via
  `monkeypatch`.
- `Settings`: con variables de entorno falsas inyectadas por
  `monkeypatch.setenv` y `_env_file=None` (para no depender del `.env`
  real ni imprimir nunca la clave real), comprueba que los campos
  obligatorios se leen y que `embeddings_model` tiene el valor por
  defecto correcto.

## Verificación

```bash
cd backend
../.venv/Scripts/python.exe -m pytest tests/core/test_config.py -v
../.venv/Scripts/python.exe -m pytest -q   # suite completa
```

Demo manual: `load_workspace_config("gimnasio-demo")` y
`load_workspace_config("academia-demo")` reales, imprimiendo el modelo y
los parámetros de recuperación de cada uno; y `Settings()` real (sin
imprimir `gemini_api_key`) para confirmar que lee el `.env` real de la
raíz del repo sin que importe desde dónde se ejecute el script.

### Archivos críticos
- `backend/app/core/config.py`
- `workspaces/gimnasio-demo/config.yaml`
- `workspaces/academia-demo/config.yaml`
- `backend/tests/core/test_config.py`
