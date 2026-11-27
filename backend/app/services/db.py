import sqlite3
from pathlib import Path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
    id TEXT PRIMARY KEY,
    nombre TEXT NOT NULL,
    ruta_configuracion TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS documentos (
    id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    nombre TEXT NOT NULL,
    hash TEXT NOT NULL,
    paginas INTEGER,
    estado TEXT NOT NULL,
    fecha TEXT NOT NULL,
    detalle_error TEXT,
    PRIMARY KEY (workspace_id, id)
);

CREATE TABLE IF NOT EXISTS claves_acceso (
    workspace_id TEXT PRIMARY KEY,
    hash TEXT NOT NULL,
    creada TEXT NOT NULL
);
"""


def connect(db_path: str | Path) -> sqlite3.Connection:
    path_str = str(db_path)
    if path_str != ":memory:":
        Path(path_str).parent.mkdir(parents=True, exist_ok=True)
    # check_same_thread=False: en la API, la conexion (un singleton via
    # lru_cache en api/deps.py) se usa desde el hilo que atiende cada
    # peticion, que FastAPI despacha en un threadpool para dependencias
    # sincronas, nunca el hilo donde se creo la conexion.
    conn = sqlite3.connect(path_str, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    _init_schema(conn)
    return conn


def _init_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()
