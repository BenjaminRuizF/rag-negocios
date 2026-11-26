import importlib.util
from pathlib import Path

import pytest

from app.core.config import EmbeddingsConfig, ModeloConfig, RecuperacionConfig, WorkspaceConfig
from app.core.interfaces.embedder import Embedder
from app.schemas.ingestion import Chunk
from app.stores.chroma import ChromaVectorStore

_RUN_EVAL = Path(__file__).resolve().parents[3] / "eval" / "run_eval.py"
_spec = importlib.util.spec_from_file_location("run_eval", _RUN_EVAL)
run_eval = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(run_eval)


class _FakeEmbedder(Embedder):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0] for _ in texts]

    def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0]


def _config(reglas_extra=None, temperatura: float = 0.1) -> WorkspaceConfig:
    return WorkspaceConfig(
        workspace="gimnasio-demo",
        modelo=ModeloConfig(proveedor="gemini", nombre="gemini-test", temperatura=temperatura),
        embeddings=EmbeddingsConfig(proveedor="local", nombre="modelo-test"),
        recuperacion=RecuperacionConfig(),
        reglas_extra=reglas_extra or [],
        mensaje_sin_respuesta="Sin informacion.",
    )


@pytest.fixture
def store(tmp_path):
    store = ChromaVectorStore(tmp_path / "chroma")
    store.add("gimnasio-demo", "tarifas", [Chunk(text="La cuota es 30 euros.", file_name="tarifas.pdf", position=0)], [[1.0, 0.0]])
    return store


def _key(store, config=None, model="modelo-a", pregunta="Cuanto cuesta?"):
    return run_eval._cache_key("gimnasio-demo", pregunta, config or _config(), model, _FakeEmbedder(), store)


def test_cache_key_is_stable_for_identical_requests(store):
    assert _key(store) == _key(store)


def test_cache_key_changes_with_prompt(store):
    assert _key(store) != _key(store, config=_config(reglas_extra=["Regla nueva."]))


def test_cache_key_changes_with_effective_model(store):
    assert _key(store, model="modelo-a") != _key(store, model="modelo-b")


def test_cache_key_changes_with_generation_options(store):
    assert _key(store) != _key(store, config=_config(temperatura=0.8))


def test_cache_key_changes_with_retrieved_fragments(store):
    before = _key(store)
    store.add("gimnasio-demo", "faq", [Chunk(text="Abrimos a las 7.", file_name="faq.md", position=0)], [[1.0, 0.0]])

    assert _key(store) != before


def test_cache_key_rejects_config_of_another_workspace(store):
    with pytest.raises(ValueError):
        run_eval._cache_key("academia-demo", "Cuanto cuesta?", _config(), "modelo-a", _FakeEmbedder(), store)


def test_trazabilidad_records_commit_tree_state_and_configs():
    traza = run_eval.trazabilidad(["gimnasio-demo"])

    assert traza["commit"] is None or len(traza["commit"]) == 40
    assert traza["arbol_limpio"] in (True, False, None)
    assert traza["configuraciones"]["gimnasio-demo"]["workspace"] == "gimnasio-demo"
    assert "gemini_api_key" not in str(traza).lower()


def test_trazabilidad_tolerates_missing_git(monkeypatch):
    def _no_git(*args, **kwargs):
        raise OSError("git no instalado")

    monkeypatch.setattr(run_eval.subprocess, "run", _no_git)

    traza = run_eval.trazabilidad([])

    assert traza == {"commit": None, "arbol_limpio": None, "configuraciones": {}}


def test_abstention_rates_count_rejections_and_exclude_errors():
    rows = [
        {"tipo": "sin_respuesta", "status": "sin_informacion", "rechazo_correcto": True},
        {"tipo": "sin_respuesta", "status": "ok", "rechazo_correcto": False},
        {"tipo": "sin_respuesta", "status": "error", "rechazo_correcto": False},
        {"tipo": "simple", "status": "ok", "falso_rechazo": False},
        {"tipo": "combinada", "status": "sin_informacion", "falso_rechazo": True},
        {"tipo": "simple", "status": "ok", "falso_rechazo": False},
        {"tipo": "simple", "status": "ok", "falso_rechazo": False},
    ]

    rates = run_eval._abstention_rates(rows)

    assert rates == {"rechazo_correcto": 0.5, "falso_rechazo": 0.25, "errores": 1}


def test_abstention_rates_are_none_without_rows_of_that_type():
    rates = run_eval._abstention_rates([{"tipo": "simple", "status": "ok", "falso_rechazo": False}])

    assert rates["rechazo_correcto"] is None
    assert rates["falso_rechazo"] == 0.0
