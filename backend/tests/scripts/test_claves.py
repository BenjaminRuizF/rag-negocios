import pytest

from app.core.config import WorkspaceNotFoundError
from app.services.access_keys import verify_workspace_key
from app.services.db import connect
from scripts import claves


@pytest.fixture
def workspaces_root(tmp_path, monkeypatch):
    for workspace_id in ("alfa-demo", "beta-demo"):
        (tmp_path / workspace_id).mkdir()
        (tmp_path / workspace_id / "config.yaml").write_text(f"workspace: {workspace_id}\n", encoding="utf-8")
    monkeypatch.setattr("app.core.config._workspaces_root", lambda: tmp_path)
    return tmp_path


def test_generate_keys_stores_hashes_that_verify(workspaces_root):
    conn = connect(":memory:")

    keys = claves.generate_keys(conn, ["alfa-demo", "beta-demo"])

    assert keys["alfa-demo"] != keys["beta-demo"]
    assert verify_workspace_key(conn, "alfa-demo", keys["alfa-demo"])
    assert not verify_workspace_key(conn, "alfa-demo", keys["beta-demo"])
    stored = [row["hash"] for row in conn.execute("SELECT hash FROM claves_acceso")]
    assert all(key not in stored for key in keys.values())


def test_invalid_workspace_rotates_nothing(workspaces_root):
    conn = connect(":memory:")

    with pytest.raises(WorkspaceNotFoundError):
        claves.generate_keys(conn, ["alfa-demo", "no-existe"])

    assert conn.execute("SELECT COUNT(*) FROM claves_acceso").fetchone()[0] == 0


def test_main_requires_exactly_one_target():
    with pytest.raises(SystemExit):
        claves.main([])
