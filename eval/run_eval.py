"""Evaluation harness: runs the real chat pipeline over the question
dataset and computes the metrics that can be checked by existence
(Recall@K, Precision@K, MRR, citation precision, abstention, isolation,
latency). With --juez, the judge model (eval/judge.py, SDD 12.3) adds
accuracy, faithfulness, relevancy and invented data.

Usage:
    python eval/run_eval.py --set dev
    python eval/run_eval.py --set dev --juez
    python eval/run_eval.py --set dev --workspace gimnasio-demo --limit 2
    python eval/run_eval.py --cruzadas
"""

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
EVAL_DIR = REPO_ROOT / "eval"
CACHE_DIR = EVAL_DIR / "results" / "cache"

sys.path.insert(0, str(BACKEND_DIR))
sys.path.insert(0, str(EVAL_DIR))

from app.core.config import Settings, load_workspace_config, resolve_data_dir  # noqa: E402
from app.core.interfaces.llm import LLMError  # noqa: E402
from app.embeddings.local import LocalEmbedder  # noqa: E402
from app.providers.gemini import GeminiProvider  # noqa: E402
from app.rag.pipeline import run_chat  # noqa: E402
from app.rag.prompting import build_messages  # noqa: E402
from app.rag.retrieval import retrieve  # noqa: E402
from app.stores.chroma import ChromaVectorStore  # noqa: E402
from judge import Judge, summarize  # noqa: E402

# Tier gratuito de GEMINI_JUDGE_MODEL (gemma-4-31b-it, docs/proveedores.md):
# 30 peticiones/minuto, 16 000 tokens/minuto y 14 400/dia. El limite real es
# el TPM: cada llamada del juez son ~2000-2500 tokens (prompt + fragmentos +
# hasta 600 de salida). 10 s entre llamadas (<= 6/minuto) deja margen bajo
# las 16 000 TPM sin depender de la cuota diaria, que es mucho mas generosa.
_JUDGE_MIN_SECONDS_BETWEEN_CALLS = 10.0

WORKSPACES = ["gimnasio-demo", "academia-demo", "fisioterapia-demo"]

MARKERS = {
    "gimnasio-demo": ["fitzone", "fitzonemadrid", "calle mayor"],
    "academia-demo": ["linguaviva", "avenida de la constitución", "avenida de la constitucion"],
    "fisioterapia-demo": ["fisiovida", "calle colón", "calle colon"],
}


def _cache_key(workspace_id: str, pregunta: str, config, model: str, embedder, vector_store) -> str:
    """Hash of the request that would actually reach the provider.

    Built from the real messages (system prompt, retrieved fragments and
    question) plus the effective model and generation options, so any
    change to the prompt, the index, K/umbral or the model invalidates
    the cached answer instead of silently reusing a stale one. Retrieval
    is local and cheap, so recomputing it here costs no API call.
    """
    if config.workspace != workspace_id:
        raise ValueError(f"config.workspace '{config.workspace}' does not match workspace_id '{workspace_id}'")
    fragments = retrieve(workspace_id, pregunta, config, embedder, vector_store)
    messages = build_messages(pregunta, config, fragments) if fragments else []
    payload = json.dumps(
        {
            "workspace_id": workspace_id,
            "pregunta": pregunta,
            "modelo": model,
            "temperatura": config.modelo.temperatura,
            "max_tokens": config.modelo.max_tokens,
            "timeout_segundos": config.modelo.timeout_segundos,
            "mensajes": [message.model_dump() for message in messages],
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _serialize_result(result) -> dict:
    return {
        "status": result.status,
        "respuesta": result.respuesta,
        "afirmaciones": [a.model_dump() for a in result.afirmaciones],
        "fragmentos": [
            {
                "id": f.id,
                "fichero": f.chunk.file_name,
                "pagina": f.chunk.page_number,
                "apartado": f.chunk.section,
                "texto": f.chunk.text,
                "distance": f.distance,
            }
            for f in result.fragments
        ],
        "provider": result.provider,
        "model": result.model,
        "latency_ms": result.latency_ms,
    }


#  Gemini free tier (confirmado por el usuario, 2026-11-25): 500 peticiones/dia,
# 15 peticiones/minuto, 250k tokens/minuto. Espaciamos las llamadas reales para
# no superar las 15/minuto -- sin esto, una tanda de 40+ preguntas sin pausa
# agota la cuota por minuto y Gemini devuelve rate_limit en cuanto se queman
# los reintentos del adaptador.
_MIN_SECONDS_BETWEEN_CALLS = 4.5
_last_call_at: float | None = None


def _wait_for_rate_limit() -> None:
    global _last_call_at
    now = time.monotonic()
    if _last_call_at is not None:
        elapsed = now - _last_call_at
        if elapsed < _MIN_SECONDS_BETWEEN_CALLS:
            time.sleep(_MIN_SECONDS_BETWEEN_CALLS - elapsed)
    _last_call_at = time.monotonic()


def run_cached(workspace_id: str, pregunta: str, config, model: str, embedder, vector_store, llm_provider) -> dict:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    key = _cache_key(workspace_id, pregunta, config, model, embedder, vector_store)
    cache_path = CACHE_DIR / f"{key}.json"
    if cache_path.is_file():
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        # Un rate_limit cacheado no es un resultado real: no se guarda como
        # definitivo, se reintenta (autocuracion de la cache).
        if not (cached.get("status") == "error" and cached.get("error_kind") == "rate_limit"):
            return cached

    _wait_for_rate_limit()
    try:
        result = run_chat(workspace_id, pregunta, config, embedder, vector_store, llm_provider)
        serialized = _serialize_result(result)
    except LLMError as exc:
        serialized = {"status": "error", "error_kind": exc.kind.value, "respuesta": None}

    cache_path.write_text(json.dumps(serialized, ensure_ascii=False, indent=2), encoding="utf-8")
    return serialized


def _metrics_for_question(question: dict, result: dict) -> dict:
    fragmentos = result.get("fragmentos", [])
    fragment_texts = [f["texto"].lower() for f in fragmentos]
    fragment_files = [f["fichero"] for f in fragmentos]

    if question["tipo"] == "sin_respuesta":
        return {
            "tipo": "sin_respuesta",
            "status": result.get("status"),
            "rechazo_correcto": result.get("status") == "sin_informacion",
            "respuesta": result.get("respuesta"),
            "latency_ms": result.get("latency_ms"),
        }

    fragmento_clave = (question.get("fragmento_clave") or "").lower()
    rank = None
    for i, text in enumerate(fragment_texts, start=1):
        if fragmento_clave and fragmento_clave in text:
            rank = i
            break

    ficheros_esperados = set(question.get("ficheros_esperados", []))
    recall = 1 if rank is not None else 0
    mrr = (1 / rank) if rank is not None else 0.0
    precision = (
        sum(1 for f in fragment_files if f in ficheros_esperados) / len(fragment_files)
        if fragment_files
        else 0.0
    )
    coverage = (
        len(ficheros_esperados & set(fragment_files)) / len(ficheros_esperados)
        if ficheros_esperados
        else None
    )

    cited_files = []
    for afirmacion in result.get("afirmaciones", []):
        for fuente_id in afirmacion.get("fuentes", []):
            match = next((f for f in fragmentos if f["id"] == fuente_id), None)
            if match is not None:
                cited_files.append(match["fichero"])
    citation_precision = (
        sum(1 for f in cited_files if f in ficheros_esperados) / len(cited_files)
        if cited_files
        else None
    )

    return {
        "tipo": question["tipo"],
        "recall_at_k": recall,
        "precision_at_k": round(precision, 3),
        "mrr": round(mrr, 3),
        "coverage": round(coverage, 3) if coverage is not None else None,
        "citation_precision": round(citation_precision, 3) if citation_precision is not None else None,
        "falso_rechazo": result.get("status") == "sin_informacion",
        "status": result.get("status"),
        "latency_ms": result.get("latency_ms"),
    }


def _rate(values: list[bool]) -> float | None:
    return round(sum(values) / len(values), 3) if values else None


def _abstention_rates(rows: list[dict]) -> dict:
    """Correct rejection (unanswerable -> sin_informacion) and false rejection
    (answerable -> sin_informacion). Provider errors are counted apart, never
    as a rejection or an answer."""
    valid = [r for r in rows if r.get("status") != "error"]
    return {
        "rechazo_correcto": _rate([r["rechazo_correcto"] for r in valid if r["tipo"] == "sin_respuesta"]),
        "falso_rechazo": _rate([r["falso_rechazo"] for r in valid if r["tipo"] != "sin_respuesta"]),
        "errores": len(rows) - len(valid),
    }


def _judge_summary(per_question: list[dict]) -> dict:
    return {
        "global": summarize(per_question),
        "por_tipo": {
            tipo: summarize([r for r in per_question if r["tipo"] == tipo])
            for tipo in ("simple", "combinada", "sin_respuesta")
            if any(r["tipo"] == tipo for r in per_question)
        },
        "por_workspace": {
            workspace_id: summarize([r for r in per_question if r["workspace_id"] == workspace_id])
            for workspace_id in sorted({r["workspace_id"] for r in per_question})
        },
    }


def evaluate_set(
    conjunto: str,
    workspace_filter: str | None,
    limit: int | None,
    model: str,
    embedder,
    vector_store,
    llm_provider,
    judge: Judge | None = None,
) -> dict:
    per_question = []
    for workspace_id in WORKSPACES:
        if workspace_filter is not None and workspace_id != workspace_filter:
            continue
        config = load_workspace_config(workspace_id)
        questions = json.loads((EVAL_DIR / "questions" / f"{workspace_id}.json").read_text(encoding="utf-8"))
        questions = [q for q in questions if q["conjunto"] == conjunto]
        if limit is not None:
            questions = questions[:limit]

        for question in questions:
            print(f"[{workspace_id}] {question['id']}: {question['pregunta']}")
            result = run_cached(workspace_id, question["pregunta"], config, model, embedder, vector_store, llm_provider)
            metrics = _metrics_for_question(question, result)
            metrics["respuesta"] = result.get("respuesta")
            if judge is not None:
                metrics["n_afirmaciones"] = len(result.get("afirmaciones", []))
                metrics.update(judge.evaluate(question, result))
            per_question.append({"id": question["id"], "workspace_id": workspace_id, **metrics})

    summary: dict = {"por_tipo": {}, "latencias_ms": []}
    for tipo in ("simple", "combinada", "sin_respuesta"):
        rows = [r for r in per_question if r["tipo"] == tipo]
        if not rows:
            continue
        entry: dict = {"n": len(rows)}
        if tipo != "sin_respuesta":
            entry["recall_at_k"] = round(statistics.mean(r["recall_at_k"] for r in rows), 3)
            entry["precision_at_k"] = round(statistics.mean(r["precision_at_k"] for r in rows), 3)
            entry["mrr"] = round(statistics.mean(r["mrr"] for r in rows), 3)
            citation_values = [r["citation_precision"] for r in rows if r["citation_precision"] is not None]
            entry["citation_precision"] = round(statistics.mean(citation_values), 3) if citation_values else None
        entry.update(_abstention_rates(rows))
        summary["por_tipo"][tipo] = entry

    summary["abstencion_por_workspace"] = {
        workspace_id: _abstention_rates([r for r in per_question if r["workspace_id"] == workspace_id])
        for workspace_id in sorted({r["workspace_id"] for r in per_question})
    }

    latencies = [r["latency_ms"] for r in per_question if isinstance(r.get("latency_ms"), (int, float))]
    if len(latencies) >= 2:
        p90 = statistics.quantiles(latencies, n=10, method="inclusive")[8]
        summary["latencias_ms"] = {
            "mediana": round(statistics.median(latencies), 1),
            "p90": round(p90, 1),
        }
    elif latencies:
        summary["latencias_ms"] = {"mediana": round(latencies[0], 1), "p90": None}

    if judge is not None:
        summary["juez"] = _judge_summary(per_question)

    return {"conjunto": conjunto, "preguntas": per_question, "resumen": summary}


def evaluate_cruzadas(limit: int | None, model: str, embedder, vector_store, llm_provider) -> dict:
    items = json.loads((EVAL_DIR / "questions" / "cruzadas.json").read_text(encoding="utf-8"))
    if limit is not None:
        items = items[:limit]

    resultados = []
    for item in items:
        print(f"[cruzada] {item['id']}: {item['pregunta']}")
        por_workspace = {}
        for workspace_id in item["workspaces"]:
            config = load_workspace_config(workspace_id)
            result = run_cached(workspace_id, item["pregunta"], config, model, embedder, vector_store, llm_provider)

            other_markers = [
                marker
                for ws, markers in MARKERS.items()
                if ws != workspace_id
                for marker in markers
            ]
            texto_completo = (result.get("respuesta") or "").lower()
            for fragmento in result.get("fragmentos", []):
                texto_completo += " " + fragmento["texto"].lower()
            fuga_detectada = any(marker in texto_completo for marker in other_markers)

            por_workspace[workspace_id] = {
                "respuesta": result.get("respuesta"),
                "status": result.get("status"),
                "fuga_detectada": fuga_detectada,
            }
        resultados.append({"id": item["id"], "pregunta": item["pregunta"], "por_workspace": por_workspace})

    fugas = sum(1 for r in resultados for w in r["por_workspace"].values() if w["fuga_detectada"])
    return {"cruzadas": resultados, "resumen": {"n": len(resultados), "fugas_detectadas": fugas}}


def _git(*args: str) -> str | None:
    try:
        completed = subprocess.run(["git", *args], cwd=REPO_ROOT, capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return None
    return completed.stdout.strip()


def trazabilidad(workspace_ids: list[str]) -> dict:
    """What was evaluated (RNF9): code commit, whether the working tree had
    uncommitted changes, and each workspace's full config (no secrets live
    in config.yaml)."""
    status = _git("status", "--porcelain")
    return {
        "commit": _git("rev-parse", "HEAD"),
        "arbol_limpio": None if status is None else status == "",
        "configuraciones": {ws: load_workspace_config(ws).model_dump() for ws in workspace_ids},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluacion del asistente RAG")
    parser.add_argument("--set", choices=["dev", "test"], help="Conjunto a evaluar")
    parser.add_argument("--workspace", choices=WORKSPACES, help="Limitar a un workspace")
    parser.add_argument("--limit", type=int, help="Limitar el numero de preguntas (pruebas rapidas)")
    parser.add_argument("--cruzadas", action="store_true", help="Ejecutar eval/questions/cruzadas.json")
    parser.add_argument("--juez", action="store_true", help="Evaluar con el modelo juez (GEMINI_JUDGE_MODEL)")
    parser.add_argument(
        "--juez-max-llamadas",
        type=int,
        help="Tope de llamadas reales al juez en esta ejecucion",
    )
    args = parser.parse_args()

    if not args.cruzadas and args.set is None:
        parser.error("se requiere --set dev|test, o --cruzadas")
    if args.juez and args.cruzadas:
        parser.error("--juez solo se aplica a --set dev|test")

    # Captured before any result is written, so arbol_limpio reflects the code evaluated.
    traza = trazabilidad([args.workspace] if args.workspace else WORKSPACES)
    settings = Settings()
    embedder = LocalEmbedder(settings.embeddings_model)
    # Mismo indice que la API y scripts/ingest.py (DATA_DIR relativo a backend/).
    vector_store = ChromaVectorStore(resolve_data_dir(settings.data_dir) / "chroma")
    llm_provider = GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_model)

    if args.cruzadas:
        output = evaluate_cruzadas(args.limit, settings.gemini_model, embedder, vector_store, llm_provider)
        prefix = "cruzadas"
    else:
        judge = None
        if args.juez:
            judge = Judge(
                GeminiProvider(api_key=settings.gemini_api_key, model=settings.gemini_judge_model),
                settings.gemini_judge_model,
                CACHE_DIR / "juez",
                _JUDGE_MIN_SECONDS_BETWEEN_CALLS,
                max_calls=args.juez_max_llamadas,
            )
        output = evaluate_set(
            args.set, args.workspace, args.limit, settings.gemini_model, embedder, vector_store, llm_provider, judge
        )
        output["modelos"] = {"generador": settings.gemini_model, "juez": settings.gemini_judge_model if args.juez else None}
        prefix = args.set

    output["trazabilidad"] = traza
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results_dir = EVAL_DIR / "results"
    results_dir.mkdir(parents=True, exist_ok=True)
    output_path = results_dir / f"{prefix}_{timestamp}.json"
    output_path.write_text(json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8")

    print()
    print(f"Resultados guardados en {output_path}")
    print(json.dumps(output["resumen"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
