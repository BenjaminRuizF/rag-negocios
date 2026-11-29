"""Human review of the judge (SDD 12.3).

    python eval/revision_humana.py generar --set dev [--n 20] [--semilla 2026]
    python eval/revision_humana.py acuerdo --muestra eval/revision_humana/dev_muestra.csv \\
        --resultados eval/results/dev_<timestamp>.json

`generar` draws a stratified random sample (fixed seed: reproducible, and
not hand-picked) of answered questions and writes a CSV for a person to
fill in blind: it never includes the judge's verdict. `acuerdo` compares
the filled-in CSV with the judge verdicts of a results file.

The answers come from the evaluation cache, so `generar` makes no API
calls; run `run_eval.py --set <set>` first so every answer is cached.
"""

import argparse
import csv
import json
import random
import sys
from pathlib import Path

EVAL_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL_DIR.parent / "backend"))
sys.path.insert(0, str(EVAL_DIR))

REVIEW_DIR = EVAL_DIR / "revision_humana"
TIPOS = ("simple", "combinada", "sin_respuesta")
COLUMNS = [
    "id",
    "workspace",
    "tipo",
    "pregunta",
    "respuesta_esperada",
    "respuesta_asistente",
    "afirmaciones_y_fuentes",
    "humano_exactitud",
    "humano_inventa_dato",
    "humano_afirmaciones_respaldadas",
    "notas",
]
# Semicolon and BOM: the CSV opens directly in a Spanish-locale Excel.
_CSV = {"delimiter": ";"}
_ENCODING = "utf-8-sig"


def stratified_sample(questions: list[dict], n: int, seed: int) -> list[dict]:
    """Same share of each question type as in the set (rounded), drawn at random."""
    rng = random.Random(seed)
    by_type = {t: sorted((q for q in questions if q["tipo"] == t), key=lambda q: q["id"]) for t in TIPOS}
    total = sum(len(v) for v in by_type.values())
    quotas = {t: round(n * len(v) / total) for t, v in by_type.items()}
    # Rounding leftovers go to the largest type, so the quotas add up to n.
    quotas[max(by_type, key=lambda t: len(by_type[t]))] += n - sum(quotas.values())
    sample: list[dict] = []
    for tipo in TIPOS:
        sample.extend(rng.sample(by_type[tipo], min(quotas[tipo], len(by_type[tipo]))))
    return sorted(sample, key=lambda q: (q["workspace"], q["id"]))


def _claims_with_sources(result: dict) -> str:
    fragments = {f["id"]: f for f in result.get("fragmentos", [])}
    lines = []
    for claim in result.get("afirmaciones", []):
        sources = [
            f"[{source_id} · {fragments[source_id]['fichero']}] {' '.join(fragments[source_id]['texto'].split())}"
            for source_id in claim["fuentes"]
            if source_id in fragments
        ]
        lines.append(f"- {claim['texto']}\n    " + ("\n    ".join(sources) if sources else "(sin fuente válida)"))
    return "\n".join(lines) or "(ninguna)"


def review_row(question: dict, result: dict) -> dict:
    return {
        "id": question["id"],
        "workspace": question["workspace"],
        "tipo": question["tipo"],
        "pregunta": question["pregunta"],
        "respuesta_esperada": question["respuesta_esperada"] or "(los documentos no contienen la respuesta)",
        "respuesta_asistente": result.get("respuesta") or "",
        "afirmaciones_y_fuentes": _claims_with_sources(result),
        "humano_exactitud": "no_aplica" if question["tipo"] == "sin_respuesta" else "",
        "humano_inventa_dato": "",
        "humano_afirmaciones_respaldadas": "",
        "notas": "",
    }


def write_sheet(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=_ENCODING, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS, **_CSV)
        writer.writeheader()
        writer.writerows(rows)


def read_sheet(path: Path) -> list[dict]:
    with path.open(encoding=_ENCODING, newline="") as f:
        return list(csv.DictReader(f, **_CSV))


def agreement(sheet: list[dict], judged: list[dict]) -> dict:
    """Share of filled-in rows where the person and the judge agree.

    Only rows with both a human answer and a real judge verdict count
    (deterministic verdicts for abstentions and judge errors are left out:
    there is nothing to agree on). Accuracy is compared only on answerable
    questions: on unanswerable ones it does not apply, and counting their
    "no_aplica" would inflate the agreement (or count as a disagreement a
    judge that wrote another label where none applies).
    """
    verdicts = {(r["workspace_id"], r["id"]): r for r in judged if r.get("juez") not in (None, "error", "no_evaluado", "determinista")}
    exact, invented = [], []
    disagreements = []
    for row in sheet:
        verdict = verdicts.get((row["workspace"], row["id"]))
        if verdict is None:
            continue
        human_exact = row["humano_exactitud"].strip().lower()
        if human_exact and row.get("tipo") != "sin_respuesta":
            exact.append(human_exact == verdict["exactitud"])
            if human_exact != verdict["exactitud"]:
                disagreements.append({"id": row["id"], "humano": human_exact, "juez": verdict["exactitud"]})
        human_invented = row["humano_inventa_dato"].strip().lower()
        if human_invented in ("si", "sí", "no"):
            invented.append((human_invented != "no") == verdict["inventa_dato"])
    return {
        "n_exactitud": len(exact),
        "acuerdo_exactitud": round(sum(exact) / len(exact), 3) if exact else None,
        "n_inventa_dato": len(invented),
        "acuerdo_inventa_dato": round(sum(invented) / len(invented), 3) if invented else None,
        "desacuerdos_exactitud": disagreements,
    }


def _generate(args: argparse.Namespace) -> None:
    import run_eval
    from app.core.config import Settings, load_workspace_config, resolve_data_dir
    from app.embeddings.local import LocalEmbedder
    from app.stores.chroma import ChromaVectorStore

    settings = Settings()
    embedder = LocalEmbedder(settings.embeddings_model)
    store = ChromaVectorStore(resolve_data_dir(settings.data_dir) / "chroma")

    questions = []
    for workspace_id in run_eval.WORKSPACES:
        data = json.loads((EVAL_DIR / "questions" / f"{workspace_id}.json").read_text(encoding="utf-8"))
        questions.extend({**q, "workspace": workspace_id} for q in data if q["conjunto"] == args.set)

    rows = []
    for question in stratified_sample(questions, args.n, args.semilla):
        config = load_workspace_config(question["workspace"])
        key = run_eval._cache_key(
            question["workspace"], question["pregunta"], config, settings.gemini_model, embedder, store
        )
        cache_path = run_eval.CACHE_DIR / f"{key}.json"
        if not cache_path.is_file():
            sys.exit(f"Falta en la cache la respuesta de {question['id']}: ejecuta antes run_eval.py --set {args.set}")
        rows.append(review_row(question, json.loads(cache_path.read_text(encoding="utf-8"))))

    output = REVIEW_DIR / f"{args.set}_muestra.csv"
    write_sheet(rows, output)
    counts = {t: sum(1 for r in rows if r["tipo"] == t) for t in TIPOS}
    print(f"{len(rows)} respuestas ({counts}, semilla {args.semilla}) en {output}")


def _agreement(args: argparse.Namespace) -> None:
    results = json.loads(Path(args.resultados).read_text(encoding="utf-8"))
    print(json.dumps(agreement(read_sheet(Path(args.muestra)), results["preguntas"]), ensure_ascii=False, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser(description="Revision humana del modelo juez (SDD 12.3)")
    sub = parser.add_subparsers(dest="comando", required=True)
    gen = sub.add_parser("generar", help="Muestra estratificada para revisar a ciegas")
    gen.add_argument("--set", choices=["dev", "test"], required=True)
    gen.add_argument("--n", type=int, default=20)
    gen.add_argument("--semilla", type=int, default=2026)
    acu = sub.add_parser("acuerdo", help="Acuerdo entre la revision humana y el juez")
    acu.add_argument("--muestra", required=True)
    acu.add_argument("--resultados", required=True)
    args = parser.parse_args()
    if args.comando == "generar":
        _generate(args)
    else:
        _agreement(args)


if __name__ == "__main__":
    main()
