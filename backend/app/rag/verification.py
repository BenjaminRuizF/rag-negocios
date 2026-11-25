import re

from pydantic import ValidationError

from app.core.interfaces.llm import LLMError, LLMErrorKind
from app.schemas.response import Claim, StructuredAnswer
from app.schemas.retrieval import RetrievedFragment

_CODE_FENCE = re.compile(r"^```(?:json)?\s*(.*?)\s*```$", re.DOTALL)


def _strip_code_fence(text: str) -> str:
    """Strips a Markdown code fence some providers wrap JSON in despite instructions not to."""
    match = _CODE_FENCE.match(text.strip())
    return match.group(1) if match else text


def parse_structured_response(raw_text: str) -> StructuredAnswer:
    try:
        return StructuredAnswer.model_validate_json(_strip_code_fence(raw_text))
    except ValidationError as exc:
        raise LLMError(LLMErrorKind.FORMAT, f"Invalid structured response: {exc}") from exc


def verify_citations(answer: StructuredAnswer, fragments: list[RetrievedFragment]) -> StructuredAnswer:
    valid_ids = {fragment.id for fragment in fragments}
    return StructuredAnswer(
        respuesta=answer.respuesta,
        sin_informacion=answer.sin_informacion,
        afirmaciones=[
            Claim(texto=claim.texto, fuentes=[source_id for source_id in claim.fuentes if source_id in valid_ids])
            for claim in answer.afirmaciones
        ],
    )
