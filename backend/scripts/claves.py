"""Generates (or regenerates) the access key of existing workspaces.

Usage (from any directory):
    python backend/scripts/claves.py --workspace gimnasio-demo
    python backend/scripts/claves.py --all

Each key is printed once, here, and only its hash is stored (in the same
SQLite database the API uses). Generating a new key invalidates the
previous one. Workspaces created through POST /workspaces already get
their key in that response.
"""

import argparse
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import (  # noqa: E402
    WorkspaceNotFoundError,
    list_workspace_ids,
    resolve_data_dir,
    workspace_config_path,
)
from app.services.access_keys import set_workspace_key  # noqa: E402
from app.services.db import connect  # noqa: E402


def generate_keys(conn, workspace_ids: list[str]) -> dict[str, str]:
    """Validates every id first, so a typo never leaves some keys rotated."""
    for workspace_id in workspace_ids:
        workspace_config_path(workspace_id)
    return {workspace_id: set_workspace_key(conn, workspace_id) for workspace_id in workspace_ids}


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Genera la clave de acceso de uno o varios negocios")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--workspace", action="append", help="Negocio (repetible)")
    target.add_argument("--all", action="store_true", help="Todos los negocios con config.yaml")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    workspace_ids = list_workspace_ids() if args.all else args.workspace

    # Only DATA_DIR is needed: no API keys are read here.
    from app.core.config import Settings

    data_dir = resolve_data_dir(Settings().data_dir)
    conn = connect(data_dir / "app.db")
    try:
        keys = generate_keys(conn, workspace_ids)
    except WorkspaceNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()

    print("Claves nuevas (se muestran solo ahora; las anteriores dejan de valer):\n")
    for workspace_id, key in keys.items():
        print(f"  {workspace_id}: {key}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
