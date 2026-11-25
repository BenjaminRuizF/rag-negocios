from dataclasses import dataclass
from typing import Literal

from app.core.config import WorkspaceConfig
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.llm import LLMProvider
from app.core.interfaces.vectorstore import VectorStore
from app.rag.prompting import build_messages
from app.rag.retrieval import retrieve
from app.rag.verification import parse_structured_response, verify_citations
from app.schemas.llm import GenerationOptions
from app.schemas.response import Claim
from app.schemas.retrieval import RetrievedFragment


@dataclass
class ChatResult:
    status: Literal["ok", "sin_informacion"]
    respuesta: str
    afirmaciones: list[Claim]
    fragments: list[RetrievedFragment]
    provider: str | None
    model: str | None
    latency_ms: float | None


def run_chat(
    workspace_id: str,
    question: str,
    config: WorkspaceConfig,
    embedder: Embedder,
    vector_store: VectorStore,
    llm_provider: LLMProvider,
) -> ChatResult:
    if config.workspace != workspace_id:
        raise ValueError(f"config.workspace '{config.workspace}' does not match workspace_id '{workspace_id}'")

    fragments = retrieve(workspace_id, question, config, embedder, vector_store)
    if not fragments:
        return ChatResult("sin_informacion", config.mensaje_sin_respuesta, [], [], None, None, None)

    messages = build_messages(question, config, fragments)
    options = GenerationOptions(
        temperature=config.modelo.temperatura,
        max_output_tokens=config.modelo.max_tokens,
        timeout_seconds=config.modelo.timeout_segundos,
    )
    llm_response = llm_provider.generate(messages, options)
    answer = verify_citations(parse_structured_response(llm_response.text), fragments)

    if answer.sin_informacion:
        # The model's own text is discarded: the client always gets the
        # configured message, and no claims are shown as if supported.
        return ChatResult(
            "sin_informacion",
            config.mensaje_sin_respuesta,
            [],
            fragments,
            llm_response.provider,
            llm_response.model,
            llm_response.latency_ms,
        )

    return ChatResult(
        "ok",
        answer.respuesta,
        answer.afirmaciones,
        fragments,
        llm_response.provider,
        llm_response.model,
        llm_response.latency_ms,
    )
