"""Tool wrapper for RAG search."""

from __future__ import annotations

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.search import SearchRequest, SearchResponse, search_rag as _search_rag


def search_rag(
    *,
    query: str,
    project_id: str | None = None,
    product_id: str | None = None,
    domain: str | None = None,
    source_type: str | None = None,
    ownership: str | None = None,
    modality: str | None = None,
    chunk_type: str | None = None,
    target_types: list[str] | None = None,
    top_k: int = 5,
    include_logs: bool = False,
    allow_keyword_fallback: bool = False,
    config: RuntimeConfig | None = None,
) -> SearchResponse:
    return _search_rag(
        SearchRequest(
            query=query,
            project_id=project_id,
            product_id=product_id,
            domain=domain,
            source_type=source_type,
            ownership=ownership,
            modality=modality,
            chunk_type=chunk_type,
            target_types=target_types,
            top_k=top_k,
            include_logs=include_logs,
            allow_keyword_fallback=allow_keyword_fallback,
        ),
        config=config,
    )
