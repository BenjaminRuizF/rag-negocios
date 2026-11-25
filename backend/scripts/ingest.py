"""Builds (or updates) the index of one or more workspaces from their docs/.

Usage (from any directory):
    python backend/scripts/ingest.py --workspace gimnasio-demo
    python backend/scripts/ingest.py --all
    python backend/scripts/ingest.py --all --force   # reindex even unchanged files

Chunking parameters come from each workspace's config.yaml. The index
lives in DATA_DIR (relative paths resolve against backend/), the same
one the API and eval/run_eval.py read. Exits with code 1 if any file
fails to ingest.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.chunkers.paragraph import ParagraphChunker  # noqa: E402
from app.core.config import (  # noqa: E402
    WorkspaceNotFoundError,
    list_workspace_ids,
    load_workspace_config,
    workspace_config_path,
    workspace_docs_dir,
)
from app.core.interfaces.embedder import Embedder  # noqa: E402
from app.core.interfaces.vectorstore import VectorStore  # noqa: E402
from app.rag.ingestion import FileIngestionResult, ingest_workspace  # noqa: E402
from app.services.workspaces import sync_workspace  # noqa: E402


@dataclass
class WorkspaceIngestion:
    workspace_id: str
    results: list[FileIngestionResult]


def run_ingestion(
    workspace_ids: list[str],
    embedder: Embedder,
    vector_store: VectorStore,
    conn,
    force: bool = False,
) -> list[WorkspaceIngestion]:
    """Ingests each workspace with its own chunking config.

    Every id is validated before anything is indexed, so a typo in the
    second id never leaves the first one half-processed.
    """
    configs = {workspace_id: load_workspace_config(workspace_id) for workspace_id in workspace_ids}

    summary: list[WorkspaceIngestion] = []
    for workspace_id, config in configs.items():
        sync_workspace(conn, workspace_id, workspace_config_path(workspace_id), config.nombre)
        chunker = ParagraphChunker(config.recuperacion.tamano_fragmento, config.recuperacion.solape)
        results = ingest_workspace(
            workspace_id, workspace_docs_dir(workspace_id), chunker, embedder, vector_store, conn, force
        )
        summary.append(WorkspaceIngestion(workspace_id, results))
    return summary


def _describe(result: FileIngestionResult) -> str:
    if result.error is not None:
        return f"ERROR: {result.error}"
    if result.chunks_indexed == 0:
        return "sin cambios (omitido)"
    return f"{result.chunks_indexed} fragmentos"


def has_errors(summary: list[WorkspaceIngestion]) -> bool:
    return any(result.error is not None for item in summary for result in item.results)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Indexa los documentos de uno o varios workspaces")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--workspace", action="append", help="Workspace a indexar (repetible)")
    target.add_argument("--all", action="store_true", help="Indexar todos los workspaces con config.yaml")
    parser.add_argument("--force", action="store_true", help="Reindexar aunque el fichero no haya cambiado")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    workspace_ids = list_workspace_ids() if args.all else args.workspace
    try:
        for workspace_id in workspace_ids:
            workspace_config_path(workspace_id)
    except WorkspaceNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    # Heavy imports (torch, chromadb client) only once the workspaces are valid.
    from app.core.config import Settings, resolve_data_dir
    from app.embeddings.local import LocalEmbedder
    from app.services.db import connect
    from app.stores.chroma import ChromaVectorStore

    settings = Settings()
    data_dir = resolve_data_dir(settings.data_dir)
    conn = connect(data_dir / "app.db")
    try:
        summary = run_ingestion(
            workspace_ids,
            LocalEmbedder(settings.embeddings_model),
            ChromaVectorStore(data_dir / "chroma"),
            conn,
            force=args.force,
        )
    finally:
        conn.close()

    print(f"Indice: {data_dir}")
    for item in summary:
        print(f"\n[{item.workspace_id}]")
        for result in item.results:
            print(f"  {result.file_name}: {_describe(result)}")
    return 1 if has_errors(summary) else 0


if __name__ == "__main__":
    sys.exit(main())
