"""Tool wrapper for source ingestion."""

from __future__ import annotations

from pathlib import Path

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.rag.market_scoring import DProIngestionResult, ingest_dpro_creatives_file
from marketing_agentic_rag_os.rag.ingest import IngestionResult, ingest_local_file


def ingest_sources(
    *,
    project_id: str,
    product_id: str,
    path: str | Path,
    domain: str | None = None,
    ownership: str = "owned",
    modality: str | None = None,
    asset_type: str | None = None,
    usage_hint: str | None = None,
    reuse_permission: str | None = None,
    metadata_path: str | Path | None = None,
    ingest_kind: str | None = None,
    config: RuntimeConfig | None = None,
) -> IngestionResult | DProIngestionResult:
    if ingest_kind in {"dpro_mcp_json", "dpro_mcp", "dpro"}:
        return ingest_dpro_creatives_file(
            project_id=project_id,
            product_id=product_id,
            path=path,
            config=config,
        )
    return ingest_local_file(
        project_id=project_id,
        product_id=product_id,
        path=path,
        domain=domain,
        ownership=ownership,
        modality=modality,
        asset_type=asset_type,
        usage_hint=usage_hint,
        reuse_permission=reuse_permission,
        metadata_path=metadata_path,
        config=config,
    )
