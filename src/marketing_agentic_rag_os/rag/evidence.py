"""Evidence retrieval helpers."""

from __future__ import annotations

import time
from dataclasses import asdict
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import AgentRun, Chunk, ToolCallLog
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.outcome_policy import (
    OWNED_OUTCOME_VALIDATED,
    VALIDATED_OUTCOME_SOURCES,
    evidence_profile_for_ids,
    learning_insight_evidence_status,
    learning_insight_record_id,
    learning_insight_validation_source,
    outcome_validation_source,
)
from marketing_agentic_rag_os.rag.dpro_spend_weighting import redact_internal_dpro_fields


def get_evidence(
    target_id: str,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    log_tool_call: bool = True,
) -> dict[str, Any]:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)

    try:
        result = _get_evidence(target_id, metadata_store)
        if log_tool_call:
            _log_tool_call(metadata_store, "get_evidence", {"id": target_id}, _summary(result), "success")
        return result
    except Exception as exc:
        if log_tool_call:
            _log_tool_call(metadata_store, "get_evidence", {"id": target_id}, {"error": str(exc)}, "error")
        raise
    finally:
        if close_store:
            metadata_store.close()


def chunk_evidence(chunk: Chunk, store: SQLiteMetadataStore) -> dict[str, Any]:
    source = store.sources.get(chunk.source_id)
    evidence = {
        "target_type": "chunk",
        "target_id": chunk.chunk_id,
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "project_id": chunk.project_id,
        "product_id": chunk.product_id,
        "domain": chunk.domain,
        "chunk_type": chunk.chunk_type,
        "text": chunk.text,
        "content_hash": chunk.content_hash,
        "created_at": chunk.created_at,
        "embedding_provider": chunk.embedding_provider,
        "embedding_model": chunk.embedding_model,
        "embedding_dim": chunk.embedding_dim,
        "schema_version": chunk.schema_version,
    }
    if chunk.score:
        evidence["score"] = chunk.score
    if chunk.metadata:
        metadata = redact_internal_dpro_fields(chunk.metadata)
        evidence["metadata"] = metadata
        if isinstance(metadata.get("canonical_embedding_space"), dict):
            evidence["canonical_embedding_space"] = metadata["canonical_embedding_space"]
        if isinstance(metadata.get("previous_embedding_space"), dict):
            evidence["previous_embedding_space"] = metadata["previous_embedding_space"]
    if chunk.evidence_metadata:
        evidence_metadata = redact_internal_dpro_fields(chunk.evidence_metadata)
        evidence["evidence_metadata"] = evidence_metadata
        for key in (
            "evidence_origin",
            "evidence_kind",
            "trust_tier",
            "performance_proxy_strength",
            "commercial_signal_tier",
            "dpro_spend_tier_code",
            "dpro_reference_weight",
            "strategy_priority_weight",
            "public_safe_label",
            "claim_policy",
            "reuse_permission",
            "usage_policy",
            "not_direct_cvr_proof",
        ):
            if key in evidence_metadata:
                evidence[key] = evidence_metadata[key]
    if chunk.evidence_refs:
        evidence["evidence_refs"] = chunk.evidence_refs
    if source is not None:
        evidence.update(
            {
                "source_type": source.source_type,
                "ownership": source.ownership,
                "locator": source.locator,
                "raw_path": source.raw_path,
                "source_content_hash": source.content_hash,
            }
        )
        if source.evidence_metadata:
            evidence["source_evidence_metadata"] = source.evidence_metadata
    return evidence


def _get_evidence(target_id: str, store: SQLiteMetadataStore) -> dict[str, Any]:
    source = store.sources.get(target_id)
    if source is not None:
        return {"found": True, "target_type": "source", "target_id": target_id, "source": asdict(source)}

    chunk = store.chunks.get(target_id)
    if chunk is not None:
        evidence = chunk_evidence(chunk, store)
        evidence["found"] = True
        return evidence

    insight = store.insights.get(target_id)
    if insight is not None:
        supporting_chunks = [_chunk_evidence_by_id(chunk_id, store) for chunk_id in insight.supporting_chunk_ids]
        result = {
            "found": True,
            "target_type": "insight",
            "target_id": target_id,
            "insight": asdict(insight),
            "supporting_chunk_ids": insight.supporting_chunk_ids,
            "supporting_insight_ids": insight.supporting_insight_ids,
            "related_hypothesis_ids": insight.related_hypothesis_ids,
            "related_creative_outcome_ids": insight.related_creative_outcome_ids,
            "related_reflection_ids": insight.related_reflection_ids,
            "assumptions": insight.assumptions,
            "supporting_chunks": [item for item in supporting_chunks if item is not None],
        }
        if insight.metadata:
            result["metadata"] = insight.metadata
        if "learning" in insight.insight_type.lower():
            status = learning_insight_evidence_status(insight, store)
            validation_source = learning_insight_validation_source(insight, store)
            result.update(
                {
                    "learning_evidence_status": status,
                    "outcome_validation_source": validation_source,
                    "owned_outcome_validated": status == OWNED_OUTCOME_VALIDATED and validation_source in VALIDATED_OUTCOME_SOURCES,
                }
            )
            if learning_record_id := learning_insight_record_id(insight):
                result["learning_record_id"] = learning_record_id
        return result

    hypothesis = store.hypotheses.get(target_id)
    if hypothesis is not None:
        supporting_chunks = [_chunk_evidence_by_id(chunk_id, store) for chunk_id in hypothesis.supporting_chunk_ids]
        contradicting_chunks = [_chunk_evidence_by_id(chunk_id, store) for chunk_id in hypothesis.contradicting_chunk_ids]
        return {
            "found": True,
            "target_type": "hypothesis",
            "target_id": target_id,
            "hypothesis": asdict(hypothesis),
            "supporting_chunk_ids": hypothesis.supporting_chunk_ids,
            "supporting_insight_ids": hypothesis.supporting_insight_ids,
            "contradicting_chunk_ids": hypothesis.contradicting_chunk_ids,
            "assumptions": hypothesis.assumptions,
            "supporting_chunks": [item for item in supporting_chunks if item is not None],
            "contradicting_chunks": [item for item in contradicting_chunks if item is not None],
        }

    reflection = store.reflections.get(target_id)
    if reflection is not None:
        supporting_chunks = [_chunk_evidence_by_id(chunk_id, store) for chunk_id in reflection.supporting_chunk_ids]
        return {
            "found": True,
            "target_type": "reflection",
            "target_id": target_id,
            "reflection": asdict(reflection),
            "related_hypothesis_ids": reflection.related_hypothesis_ids,
            "related_creative_outcome_ids": reflection.related_creative_outcome_ids,
            "supporting_chunk_ids": reflection.supporting_chunk_ids,
            "supporting_insight_ids": reflection.supporting_insight_ids,
            "assumptions": reflection.assumptions,
            "supporting_chunks": [item for item in supporting_chunks if item is not None],
        }

    outcome = store.creative_outcomes.get(target_id)
    if outcome is not None:
        supporting_chunks = [_chunk_evidence_by_id(chunk_id, store) for chunk_id in outcome.supporting_chunk_ids]
        validation_source = outcome_validation_source(
            outcome.metrics,
            profile=evidence_profile_for_ids(store, outcome.supporting_chunk_ids),
        )
        return {
            "found": True,
            "target_type": "creative_outcome",
            "target_id": target_id,
            "creative_outcome": asdict(outcome),
            "outcome_validation_source": validation_source,
            "owned_outcome_validated": validation_source in VALIDATED_OUTCOME_SOURCES,
            "hypothesis_ids": outcome.hypothesis_ids,
            "self_refine_run_ids": outcome.self_refine_run_ids,
            "reflection_ids": outcome.reflection_ids,
            "learning_insight_ids": _learning_insight_ids_for_outcome(outcome.creative_outcome_id, store),
            "supporting_chunks": [item for item in supporting_chunks if item is not None],
        }

    return {
        "found": False,
        "target_type": "unknown",
        "target_id": target_id,
        "message": f"Evidence target not found: {target_id}",
    }


def _chunk_evidence_by_id(chunk_id: str, store: SQLiteMetadataStore) -> dict[str, Any] | None:
    chunk = store.chunks.get(chunk_id)
    if chunk is None:
        return None
    return chunk_evidence(chunk, store)


def _learning_insight_ids_for_outcome(outcome_id: str, store: SQLiteMetadataStore) -> list[str]:
    return [
        insight.insight_id
        for insight in store.insights.list_all()
        if "learning" in insight.insight_type.lower()
        and outcome_id in insight.related_creative_outcome_ids
    ]


def _log_tool_call(
    store: SQLiteMetadataStore,
    tool_name: str,
    request_json: dict[str, Any],
    response_json: dict[str, Any],
    status: str,
) -> None:
    project_id = str(request_json.get("project_id") or "")
    product_id = str(request_json.get("product_id") or "")
    nonce = str(time.time_ns())
    agent_run = store.agent_runs.create(
        AgentRun(
            agent_run_id=stable_id("agr", tool_name, status, nonce),
            project_id=project_id,
            product_id=product_id,
            agent_name="marag",
            task=tool_name,
            status=status,
        )
    )
    store.tool_call_logs.create(
        ToolCallLog(
            tool_call_log_id=stable_id("tcl", tool_name, status, nonce),
            project_id=project_id,
            product_id=product_id,
            agent_run_id=agent_run.agent_run_id,
            tool_name=tool_name,
            request_json=request_json,
            response_json=response_json,
            status=status,
        )
    )


def _summary(result: dict[str, Any]) -> dict[str, Any]:
    return {
        "found": result.get("found"),
        "target_type": result.get("target_type"),
        "target_id": result.get("target_id"),
    }
