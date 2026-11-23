"""Entry point: generate the synthetic documents for gimnasio-demo and academia-demo."""

from pathlib import Path

import fitzone
import linguaviva

REPO_ROOT = Path(__file__).resolve().parents[3]


def main() -> None:
    fitzone.build(REPO_ROOT / "workspaces" / "gimnasio-demo")
    linguaviva.build(REPO_ROOT / "workspaces" / "academia-demo")
    print("Documentos sintéticos generados en workspaces/gimnasio-demo y workspaces/academia-demo.")


if __name__ == "__main__":
    main()
