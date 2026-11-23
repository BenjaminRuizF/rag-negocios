from app.services.db import connect


def test_connect_creates_schema_in_memory():
    conn = connect(":memory:")

    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}

    assert {"workspaces", "documentos"} <= tables


def test_connect_creates_parent_directory(tmp_path):
    db_path = tmp_path / "nested" / "app.db"

    connect(db_path)

    assert db_path.exists()


def test_connect_is_idempotent(tmp_path):
    db_path = tmp_path / "app.db"

    connect(db_path)
    conn = connect(db_path)

    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"workspaces", "documentos"} <= tables
