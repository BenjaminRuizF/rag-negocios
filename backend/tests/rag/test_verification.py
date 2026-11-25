import pytest

from app.core.interfaces.llm import LLMError, LLMErrorKind
from app.rag.verification import parse_structured_response, verify_citations
from app.schemas.ingestion import Chunk
from app.schemas.response import Claim, StructuredAnswer
from app.schemas.retrieval import RetrievedFragment


def _fragment(fragment_id: str) -> RetrievedFragment:
    return RetrievedFragment(id=fragment_id, chunk=Chunk(text="texto", file_name="a.pdf", position=0), distance=0.1)


def test_parse_structured_response_valid_json():
    raw = (
        '{"respuesta": "La cuota es 30 euros.", '
        '"afirmaciones": [{"texto": "La cuota es 30 euros.", "fuentes": ["chunk-001"]}]}'
    )

    answer = parse_structured_response(raw)

    assert answer.respuesta == "La cuota es 30 euros."
    assert answer.afirmaciones[0].fuentes == ["chunk-001"]


def test_parse_structured_response_defaults_sin_informacion_to_false():
    answer = parse_structured_response('{"respuesta": "texto", "afirmaciones": []}')

    assert answer.sin_informacion is False


def test_parse_structured_response_reads_sin_informacion():
    answer = parse_structured_response('{"sin_informacion": true, "respuesta": "No consta.", "afirmaciones": []}')

    assert answer.sin_informacion is True


def test_verify_citations_preserves_sin_informacion():
    answer = StructuredAnswer(respuesta="No consta.", afirmaciones=[], sin_informacion=True)

    assert verify_citations(answer, [_fragment("chunk-001")]).sin_informacion is True


def test_parse_structured_response_strips_markdown_code_fence():
    raw = (
        '```json\n'
        '{"respuesta": "La cuota es 30 euros.", '
        '"afirmaciones": [{"texto": "La cuota es 30 euros.", "fuentes": ["chunk-001"]}]}\n'
        '```'
    )

    answer = parse_structured_response(raw)

    assert answer.respuesta == "La cuota es 30 euros."
    assert answer.afirmaciones[0].fuentes == ["chunk-001"]


def test_parse_structured_response_invalid_json_raises_format_error():
    with pytest.raises(LLMError) as exc_info:
        parse_structured_response("esto no es json")

    assert exc_info.value.kind == LLMErrorKind.FORMAT


def test_parse_structured_response_missing_field_raises_format_error():
    with pytest.raises(LLMError) as exc_info:
        parse_structured_response('{"respuesta": "texto"}')

    assert exc_info.value.kind == LLMErrorKind.FORMAT


def test_verify_citations_filters_unknown_sources():
    answer = StructuredAnswer(
        respuesta="La cuota es 30 euros.",
        afirmaciones=[Claim(texto="La cuota es 30 euros.", fuentes=["chunk-001", "chunk-099"])],
    )

    verified = verify_citations(answer, [_fragment("chunk-001")])

    assert verified.afirmaciones[0].fuentes == ["chunk-001"]


def test_verify_citations_claim_with_no_valid_sources_keeps_text_with_empty_fuentes():
    answer = StructuredAnswer(
        respuesta="Dato inventado.",
        afirmaciones=[Claim(texto="Dato inventado.", fuentes=["chunk-099"])],
    )

    verified = verify_citations(answer, [_fragment("chunk-001")])

    assert verified.afirmaciones[0].texto == "Dato inventado."
    assert verified.afirmaciones[0].fuentes == []
