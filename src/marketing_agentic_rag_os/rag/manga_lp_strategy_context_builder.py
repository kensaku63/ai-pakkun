"""Build manga LP script context from strategy and know-how RAG layers."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.models import Chunk, Insight
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.manga_lp_learning import MANGA_LP_LEARNING_DOMAINS
from marketing_agentic_rag_os.rag.manga_lp_stage_brief import stage_brief_from_retrieval_result
from marketing_agentic_rag_os.rag.manga_lp_stage_retrieval import (
    DEFAULT_LEARNING_PRODUCT_ID,
    DEFAULT_LEARNING_PROJECT_ID,
    SCRIPT_PREBRIEF_STAGE,
    MangaLPStageRetrievalRequest,
    retrieve_manga_lp_stage_context,
)


STRATEGY_CONTEXT_DOMAINS = (
    "product",
    "marketing_strategy",
    "marketing_knowhow",
    "market",
    "article_lp",
    "creative_asset",
    "manga_script_pattern",
    "manga_lp_script_excellence",
    "manga_lp_belief_shift",
    "manga_lp_page_turn_hooks",
    "manga_lp_psychology_patterns",
    "manga_lp_sales_writing_patterns",
    "manga_lp_page_craft",
    "manga_lp_qa_patterns",
)

MARKET_OBSERVATION_DISCLAIMER = (
    "DPro and competitor-market signals are market_observation only. "
    "They may shape hypotheses, hooks, structures, and objections, but they are not CVR, sales, revenue, No.1, or outcome proof."
)

GEMINI_SCRIPT_REQUIREMENTS = (
    "Write as CMO + direct-response sales writer + psychology-aware manga screenwriter.",
    "Structure the reader journey in Golden Circle order: WHY -> HOW -> WHAT.",
    "Create an N1 paradigm shift before asking for the CTA.",
    "Use ethical psychology: self-projection, cognitive dissonance, loss aversion, proof need, Zeigarnik/open loops, contrast, and peak-end memory.",
    "Use sales writing techniques without hard-selling: PAS, AIDA, QUEST, objection handling, benefit ladder, risk reversal, and CTA confidence.",
    "Every non-final page needs an open loop or next-page reason.",
    "Keep script_text and visible_text separated for Image2 handoff.",
    "Do not copy competitor lines, scenes, offers, CTA wording, or raw scripts.",
)


@dataclass(frozen=True)
class MangaLPStrategyContextRequest:
    project_id: str
    product_id: str
    output_type: str = "manga_lp"
    n1_profile: dict[str, Any] = field(default_factory=dict)
    max_items_per_layer: int = 6
    stage: str = SCRIPT_PREBRIEF_STAGE
    learning_project_id: str = DEFAULT_LEARNING_PROJECT_ID
    learning_product_id: str = DEFAULT_LEARNING_PRODUCT_ID
    include_stage_retrieval: bool = True


@dataclass(frozen=True)
class MangaLPStrategyContext:
    project_id: str
    product_id: str
    output_type: str
    strategy_layers: dict[str, list[dict[str, Any]]]
    n1_belief_shift_strategy: dict[str, Any]
    gemini_script_requirements: list[str]
    evidence_state_policy: dict[str, Any]
    blocked_items: list[str]
    missing_layers: list[str]
    stage_retrieval_context: dict[str, Any] = field(default_factory=dict)
    stage_brief_context: dict[str, Any] = field(default_factory=dict)
    retrieval_audit: dict[str, Any] = field(default_factory=dict)


def build_manga_lp_strategy_context(
    request: MangaLPStrategyContextRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> MangaLPStrategyContext:
    """Assemble the script-before context without running production ingest/search."""

    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        chunks = metadata_store.chunks.list_all(request.project_id, request.product_id)
        insights = metadata_store.insights.list_all(request.project_id, request.product_id)
        layers = _strategy_layers(chunks, insights, request.max_items_per_layer)
        missing_layers = [
            layer
            for layer in ("product", "marketing_strategy", "marketing_knowhow", "article_lp", "creative_asset")
            if not layers.get(layer)
        ]
        stage_retrieval_context: dict[str, Any] = {}
        stage_brief_context: dict[str, Any] = {}
        retrieval_audit: dict[str, Any] = {}
        if request.include_stage_retrieval:
            stage_result = retrieve_manga_lp_stage_context(
                MangaLPStageRetrievalRequest(
                    project_id=request.project_id,
                    product_id=request.product_id,
                    stage=request.stage,
                    learning_project_id=request.learning_project_id,
                    learning_product_id=request.learning_product_id,
                ),
                config=runtime_config,
                store=metadata_store,
            )
            stage_retrieval_context = {request.stage: stage_result.items}
            stage_brief_context = {request.stage: asdict(stage_brief_from_retrieval_result(stage_result))}
            retrieval_audit = {request.stage: stage_result.audit}
        blocked_items = _blocked_items(request.n1_profile, missing_layers)
        return MangaLPStrategyContext(
            project_id=request.project_id,
            product_id=request.product_id,
            output_type=request.output_type,
            strategy_layers=layers,
            n1_belief_shift_strategy=_n1_belief_shift_strategy(request.n1_profile, layers),
            gemini_script_requirements=list(GEMINI_SCRIPT_REQUIREMENTS),
            evidence_state_policy={
                "market_observation_disclaimer": MARKET_OBSERVATION_DISCLAIMER,
                "dpro_metrics_are_not_outcome_proof": True,
                "promoted_learning_requires_promote_hold_reject": True,
                "single_rag_core": True,
                "recognized_learning_domains": sorted(MANGA_LP_LEARNING_DOMAINS),
            },
            blocked_items=blocked_items,
            missing_layers=missing_layers,
            stage_retrieval_context=stage_retrieval_context,
            stage_brief_context=stage_brief_context,
            retrieval_audit=retrieval_audit,
        )
    finally:
        if close_store:
            metadata_store.close()


def _strategy_layers(
    chunks: list[Chunk],
    insights: list[Insight],
    max_items_per_layer: int,
) -> dict[str, list[dict[str, Any]]]:
    layers: dict[str, list[dict[str, Any]]] = {domain: [] for domain in STRATEGY_CONTEXT_DOMAINS}
    for chunk in chunks:
        if chunk.domain not in layers:
            continue
        if len(layers[chunk.domain]) >= max_items_per_layer:
            continue
        layers[chunk.domain].append(_chunk_summary(chunk))

    insight_layers = {
        "marketing_strategy": {"demand_segment", "n1_hint", "existing_belief", "new_belief", "concept_hypothesis"},
        "marketing_knowhow": {"sales_writing_principle", "creative_principle", "avoidance_rule"},
        "manga_lp_belief_shift": {"belief_shift_learning", "n1_learning"},
        "manga_lp_script_excellence": {"manga_lp_promoted_learning"},
    }
    for insight in insights:
        for layer, insight_types in insight_layers.items():
            if insight.insight_type not in insight_types:
                continue
            if len(layers[layer]) >= max_items_per_layer:
                continue
            layers[layer].append(_insight_summary(insight))
    return {key: value for key, value in layers.items() if value}


def _chunk_summary(chunk: Chunk) -> dict[str, Any]:
    metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}
    evidence_state = metadata.get("evidence_state")
    if chunk.domain == "market":
        evidence_state = "market_observation"
    return {
        "record_type": "chunk",
        "chunk_id": chunk.chunk_id,
        "domain": chunk.domain,
        "modality": chunk.modality,
        "chunk_type": chunk.chunk_type,
        "text": _excerpt(chunk.text),
        "evidence_state": evidence_state or "creative_hypothesis",
        "not_outcome_proof": chunk.domain == "market" or metadata.get("not_direct_cvr_proof") is True,
    }


def _insight_summary(insight: Insight) -> dict[str, Any]:
    return {
        "record_type": "insight",
        "insight_id": insight.insight_id,
        "insight_type": insight.insight_type,
        "text": _excerpt(insight.insight_text),
        "supporting_chunk_ids": insight.supporting_chunk_ids,
        "confidence": insight.confidence,
    }


def _n1_belief_shift_strategy(n1_profile: dict[str, Any], layers: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    return {
        "active_n1": n1_profile.get("active_n1", "unknown"),
        "current_belief": n1_profile.get("current_belief", "unknown"),
        "belief_gap": n1_profile.get("belief_gap", "unknown"),
        "brain_competitor": n1_profile.get("brain_competitor", "unknown"),
        "desired_new_cognition": n1_profile.get("desired_new_cognition", "unknown"),
        "final_resistance": n1_profile.get("final_resistance", "unknown"),
        "golden_circle": {
            "why": "Start from the N1's inner conflict, belief hole, and reason the problem matters now.",
            "how": "Show the mechanism, proof scene, and path that makes the new cognition feel safe.",
            "what": "Present the concrete offer, CTA, or next confirmation action only after the shift.",
        },
        "paradigm_shift": {
            "before": n1_profile.get("current_belief", "unknown"),
            "after": n1_profile.get("desired_new_cognition", "unknown"),
            "trigger_sources": _trigger_sources(layers),
        },
    }


def _trigger_sources(layers: dict[str, list[dict[str, Any]]]) -> list[str]:
    candidates: list[str] = []
    for layer in ("product", "marketing_strategy", "marketing_knowhow", "article_lp", "manga_lp_belief_shift"):
        for item in layers.get(layer, [])[:2]:
            if item.get("chunk_id"):
                candidates.append(str(item["chunk_id"]))
            elif item.get("insight_id"):
                candidates.append(str(item["insight_id"]))
    return candidates


def _blocked_items(n1_profile: dict[str, Any], missing_layers: list[str]) -> list[str]:
    blocked = [f"missing_rag_layer:{layer}" for layer in missing_layers]
    for key in ("active_n1", "current_belief", "desired_new_cognition", "final_resistance"):
        if not str(n1_profile.get(key) or "").strip() or str(n1_profile.get(key)).strip() == "unknown":
            blocked.append(f"missing_n1_field:{key}")
    return blocked


def _excerpt(text: str, max_chars: int = 280) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= max_chars:
        return normalized
    return normalized[: max_chars - 1].rstrip() + "..."
