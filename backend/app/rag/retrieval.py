from app.core.config import WorkspaceConfig
from app.core.interfaces.embedder import Embedder
from app.core.interfaces.vectorstore import VectorStore
from app.schemas.retrieval import RetrievedFragment


def retrieve(
    workspace_id: str,
    question: str,
    config: WorkspaceConfig,
    embedder: Embedder,
    vector_store: VectorStore,
) -> list[RetrievedFragment]:
    query_vector = embedder.embed_query(question)
    results = vector_store.search(workspace_id, query_vector, top_k=config.recuperacion.fragmentos)

    umbral = config.recuperacion.umbral
    if umbral is not None:
        results = [(chunk, distance) for chunk, distance in results if distance <= umbral]

    return [
        RetrievedFragment(id=f"chunk-{index + 1:03d}", chunk=chunk, distance=distance)
        for index, (chunk, distance) in enumerate(results)
    ]
