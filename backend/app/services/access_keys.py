"""Per-workspace access keys (SDD 13: "una clave de API por espacio").

Keys are random 256-bit tokens. Only their SHA-256 is stored: they have
far too much entropy for a slow password hash to add anything, and the
plain key is shown once, when it is generated, and never again.
"""

import hashlib
import hmac
import secrets
import sqlite3
from datetime import datetime, timezone


def generate_key() -> str:
    return secrets.token_urlsafe(32)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def set_workspace_key(conn: sqlite3.Connection, workspace_id: str) -> str:
    """Generates a new key for the workspace, replacing any previous one,
    and returns it in plain text (the only time it is available)."""
    key = generate_key()
    conn.execute(
        """
        INSERT INTO claves_acceso (workspace_id, hash, creada) VALUES (?, ?, ?)
        ON CONFLICT(workspace_id) DO UPDATE SET hash = excluded.hash, creada = excluded.creada
        """,
        (workspace_id, hash_key(key), datetime.now(timezone.utc).isoformat()),
    )
    conn.commit()
    return key


def verify_workspace_key(conn: sqlite3.Connection, workspace_id: str, key: str) -> bool:
    """True only if `key` is the current key of `workspace_id`: a valid key
    of another workspace never matches."""
    row = conn.execute("SELECT hash FROM claves_acceso WHERE workspace_id = ?", (workspace_id,)).fetchone()
    if row is None:
        return False
    return hmac.compare_digest(row["hash"], hash_key(key))


def verify_admin_key(configured: str | None, key: str) -> bool:
    if not configured:
        return False
    return hmac.compare_digest(configured.encode("utf-8"), key.encode("utf-8"))
