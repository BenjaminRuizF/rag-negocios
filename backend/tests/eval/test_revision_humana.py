import importlib.util
from pathlib import Path

_PATH = Path(__file__).resolve().parents[3] / "eval" / "revision_humana.py"
_spec = importlib.util.spec_from_file_location("revision_humana", _PATH)
rh = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rh)


def _questions() -> list[dict]:
    counts = {"simple": 22, "combinada": 13, "sin_respuesta": 15}
    return [
        {"id": f"{tipo[:3]}-{i:02d}", "tipo": tipo, "workspace": "gimnasio-demo"}
        for tipo, n in counts.items()
        for i in range(n)
    ]


def test_sample_is_stratified_and_reproducible():
    first = rh.stratified_sample(_questions(), 20, seed=2026)
    second = rh.stratified_sample(_questions(), 20, seed=2026)

    assert first == second
    assert len(first) == 20
    assert {t: sum(q["tipo"] == t for q in first) for t in rh.TIPOS} == {"simple": 9, "combinada": 5, "sin_respuesta": 6}


def test_different_seed_gives_a_different_sample():
    assert rh.stratified_sample(_questions(), 20, seed=1) != rh.stratified_sample(_questions(), 20, seed=2)


def test_review_row_hides_nothing_needed_and_never_includes_judge_verdict():
    question = {"id": "gym-c01", "workspace": "gimnasio-demo", "tipo": "combinada", "pregunta": "P?", "respuesta_esperada": "31,92 €"}
    result = {
        "respuesta": "Son 31,92 €.",
        "afirmaciones": [{"texto": "Son 31,92 €.", "fuentes": ["chunk-001", "chunk-099"]}],
        "fragmentos": [{"id": "chunk-001", "fichero": "tarifas.pdf", "texto": "Cuota   Completo:\n39,90 €"}],
        "exactitud": "correcta",
    }

    row = rh.review_row(question, result)

    assert row["respuesta_asistente"] == "Son 31,92 €."
    assert "[chunk-001 · tarifas.pdf] Cuota Completo: 39,90 €" in row["afirmaciones_y_fuentes"]
    assert "chunk-099" not in row["afirmaciones_y_fuentes"]
    assert row["humano_exactitud"] == ""
    assert "correcta" not in " ".join(row.values())


def test_unanswerable_rows_are_prefilled_as_not_applicable():
    question = {"id": "gym-n01", "workspace": "gimnasio-demo", "tipo": "sin_respuesta", "pregunta": "P?", "respuesta_esperada": None}

    row = rh.review_row(question, {"respuesta": "No consta.", "afirmaciones": [], "fragmentos": []})

    assert row["humano_exactitud"] == "no_aplica"
    assert "no contienen la respuesta" in row["respuesta_esperada"]


def test_sheet_round_trips_through_csv(tmp_path):
    row = {c: "" for c in rh.COLUMNS} | {"id": "q1", "pregunta": "¿Cuánto; cuesta?\nLínea 2"}
    path = tmp_path / "muestra.csv"

    rh.write_sheet([row], path)

    assert rh.read_sheet(path) == [row]


def test_agreement_counts_only_real_judge_verdicts():
    sheet = [
        {"id": "a", "workspace": "w", "tipo": "simple", "humano_exactitud": "correcta", "humano_inventa_dato": "no"},
        {"id": "b", "workspace": "w", "tipo": "combinada", "humano_exactitud": "parcial", "humano_inventa_dato": "sí"},
        {"id": "c", "workspace": "w", "tipo": "simple", "humano_exactitud": "correcta", "humano_inventa_dato": "no"},
        {"id": "d", "workspace": "w", "tipo": "simple", "humano_exactitud": "", "humano_inventa_dato": ""},
        # Unanswerable: accuracy does not apply, even if the judge wrote a label.
        {"id": "e", "workspace": "w", "tipo": "sin_respuesta", "humano_exactitud": "no_aplica", "humano_inventa_dato": "no"},
    ]
    judged = [
        {"id": "a", "workspace_id": "w", "juez": "m", "exactitud": "correcta", "inventa_dato": False},
        {"id": "b", "workspace_id": "w", "juez": "m", "exactitud": "correcta", "inventa_dato": True},
        {"id": "c", "workspace_id": "w", "juez": "determinista", "exactitud": "incorrecta", "inventa_dato": False},
        {"id": "d", "workspace_id": "w", "juez": "m", "exactitud": "correcta", "inventa_dato": False},
        {"id": "e", "workspace_id": "w", "juez": "m", "exactitud": "correcta", "inventa_dato": False},
    ]

    result = rh.agreement(sheet, judged)

    assert result["n_exactitud"] == 2
    assert result["acuerdo_exactitud"] == 0.5
    assert result["n_inventa_dato"] == 3
    assert result["acuerdo_inventa_dato"] == 1.0
    assert result["desacuerdos_exactitud"] == [{"id": "b", "humano": "parcial", "juez": "correcta"}]
