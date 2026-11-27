import asyncio
import json
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from app.chunkers.paragraph import ParagraphChunker
from app.core.config import WorkspaceConfig, WorkspaceNotFoundError, load_workspace_config
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.llm import LLMError, LLMErrorKind, LLMProvider
from app.core.interfaces.vectorstore import VectorStore
from app.api.auth import require_workspace_access
from app.api.deps import get_chunker, get_embedder, get_llm_provider, get_vector_store
from app.rag.pipeline import ChatResult, run_chat

router = APIRouter()

_WORDS_PER_TOKEN_EVENT = 4

_ERROR_MESSAGES: dict[LLMErrorKind, tuple[str, str]] = {
    LLMErrorKind.AUTH: ("proveedor_no_disponible", "El proveedor de IA no esta disponible en este momento."),
    LLMErrorKind.RATE_LIMIT: ("limite_de_uso", "Se ha alcanzado el limite de uso del proveedor. Intentalo mas tarde."),
    LLMErrorKind.TIMEOUT: ("timeout", "La respuesta del proveedor ha tardado demasiado."),
    LLMErrorKind.UNAVAILABLE: ("proveedor_no_disponible", "El proveedor de IA no esta disponible en este momento."),
    LLMErrorKind.FORMAT: ("error_interno", "No se pudo procesar la respuesta del asistente."),
}


class ChatRequest(BaseModel):
    pregunta: str


def _error_payload(exc: LLMError) -> dict[str, str]:
    code, message = _ERROR_MESSAGES.get(exc.kind, ("error_interno", "Ha ocurrido un error interno."))
    return {"code": code, "message": message}


def _chunk_words(text: str) -> list[str]:
    words = text.split(" ")
    return [
        " ".join(words[i : i + _WORDS_PER_TOKEN_EVENT])
        for i in range(0, len(words), _WORDS_PER_TOKEN_EVENT)
    ]


def _sources_payload(result: ChatResult) -> dict:
    return {
        "afirmaciones": [{"texto": a.texto, "fuentes": a.fuentes} for a in result.afirmaciones],
        "fragmentos": [
            {
                "id": fragment.id,
                "fichero": fragment.chunk.file_name,
                "pagina": fragment.chunk.page_number,
                "apartado": fragment.chunk.section,
                "texto": fragment.chunk.text,
            }
            for fragment in result.fragments
        ],
    }


async def _chat_events(
    workspace_id: str,
    pregunta: str,
    config: WorkspaceConfig,
    chunker: ParagraphChunker,
    embedder: Embedder,
    vector_store: VectorStore,
    llm_provider: LLMProvider,
) -> AsyncIterator[dict[str, str]]:
    try:
        result = await asyncio.to_thread(
            run_chat, workspace_id, pregunta, config, embedder, vector_store, llm_provider
        )
    except LLMError as exc:
        yield {"event": "error", "data": json.dumps(_error_payload(exc))}
        yield {"event": "done", "data": json.dumps({"status": "error"})}
        return
    except Exception:
        # Nunca se deja una excepcion sin traducir escapar al stream SSE: el
        # contrato exige terminar siempre en "done", y el mensaje nunca debe
        # incluir el texto de la excepcion (puede contener contenido de
        # documentos o del LLM).
        yield {"event": "error", "data": json.dumps({"code": "error_interno", "message": "Ha ocurrido un error interno."})}
        yield {"event": "done", "data": json.dumps({"status": "error"})}
        return

    if result.status == "sin_informacion":
        yield {"event": "result", "data": json.dumps({"status": "sin_informacion", "message": result.respuesta})}
        yield {"event": "done", "data": json.dumps({"status": "sin_informacion"})}
        return

    for piece in _chunk_words(result.respuesta):
        yield {"event": "token", "data": json.dumps({"text": piece})}

    yield {"event": "sources", "data": json.dumps(_sources_payload(result))}
    yield {
        "event": "metrics",
        "data": json.dumps({"provider": result.provider, "model": result.model, "latency_ms": result.latency_ms}),
    }
    yield {"event": "done", "data": json.dumps({"status": "ok"})}


@router.post("/workspaces/{workspace_id}/chat", dependencies=[Depends(require_workspace_access)])
async def chat(
    workspace_id: str,
    body: ChatRequest,
    chunker: ParagraphChunker = Depends(get_chunker),
    embedder: Embedder = Depends(get_embedder),
    vector_store: VectorStore = Depends(get_vector_store),
    llm_provider: LLMProvider = Depends(get_llm_provider),
) -> EventSourceResponse:
    try:
        config = load_workspace_config(workspace_id)
    except WorkspaceNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Workspace no encontrado") from exc

    return EventSourceResponse(
        _chat_events(workspace_id, body.pregunta, config, chunker, embedder, vector_store, llm_provider)
    )
