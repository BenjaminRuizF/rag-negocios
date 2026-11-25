from pathlib import Path

from app.services.db import connect
from app.services.workspaces import get_workspace, sync_workspace


def test_sync_and_get_workspace():
    conn = connect(":memory:")

    sync_workspace(conn, "gimnasio-demo", Path("workspaces/gimnasio-demo/config.yaml"))

    record = get_workspace(conn, "gimnasio-demo")
    assert record is not None
    assert record.id == "gimnasio-demo"
    assert record.nombre == "gimnasio-demo"
    assert Path(record.ruta_configuracion).name == "config.yaml"


def test_sync_workspace_stores_display_name_when_given():
    conn = connect(":memory:")

    sync_workspace(conn, "gimnasio-demo", Path("a/config.yaml"), "FitZone (gimnasio)")

    assert get_workspace(conn, "gimnasio-demo").nombre == "FitZone (gimnasio)"


def test_sync_workspace_updates_existing_record():
    conn = connect(":memory:")
    sync_workspace(conn, "gimnasio-demo", Path("a/config.yaml"))

    sync_workspace(conn, "gimnasio-demo", Path("b/config.yaml"))

    record = get_workspace(conn, "gimnasio-demo")
    assert Path(record.ruta_configuracion).parent.name == "b"


def test_get_workspace_returns_none_when_missing():
    conn = connect(":memory:")

    assert get_workspace(conn, "no-existe") is None
