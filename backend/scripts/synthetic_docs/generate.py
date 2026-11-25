"""Entry point: generate the synthetic documents of every demo workspace.

Regenerating rewrites the files (PDF/DOCX bytes change), so their hashes
change and ingest.py reindexes them. To add a single workspace without
touching the others, call its module's build() directly.
"""

from pathlib import Path

import fisiovida
import fitzone
import linguaviva

REPO_ROOT = Path(__file__).resolve().parents[3]


def main() -> None:
    fitzone.build(REPO_ROOT / "workspaces" / "gimnasio-demo")
    linguaviva.build(REPO_ROOT / "workspaces" / "academia-demo")
    fisiovida.build(REPO_ROOT / "workspaces" / "fisioterapia-demo")
    print("Documentos sintéticos generados en workspaces/{gimnasio,academia,fisioterapia}-demo.")


if __name__ == "__main__":
    main()
