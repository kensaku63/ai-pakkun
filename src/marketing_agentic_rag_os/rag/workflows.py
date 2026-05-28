"""Fixture-backed marketing analysis workflows built on the single RAG core."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.models import Chunk, Insight
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.brief import MarketingBriefRequest, get_marketing_brief, strategy_seed_insight_is_usable
from marketing_agentic_rag_os.rag.evidence import chunk_evidence
from marketing_agentic_rag_os.rag.insights import CreateInsightsRequest, create_insights
from marketing_agentic_rag_os.rag.missing_info import MissingInfoRequest, identify_missing_info


@dataclass(frozen=True)
class ProductAnalysisRequest:
    project_id: str
    product_id: str
    auto_create_insights: bool = True


@dataclass(frozen=True)
class ProductAnalysisBrief:
    project_id: str
    product_id: str
    product_truth: dict[str, Any]
    usp: dict[str, Any]
    core_competence: dict[str, Any]
    proof_points: list[dict[str, Any]]
    objections: list[dict[str, Any]]
    belief_shift: dict[str, Any]
    usable_information: list[dict[str, Any]]
    missing_information: list[dict[str, Any]]
    owner_questions: list[str]
    recommended_next_actions: list[str]
    evidence: list[dict[str, Any]]
    confidence: float


@dataclass(frozen=True)
class LPAnalysisRequest:
    project_id: str
    product_id: str
    domain: str = "lp"
    max_sections: int = 20
    auto_create_insights: bool = True


@dataclass(frozen=True)
class LPAnalysisBrief:
    project_id: str
    product_id: str
    domain: str
    structure_sequence: list[dict[str, Any]]
    hooks: list[dict[str, Any]]
    proof_sections: list[dict[str, Any]]
    ctas: list[dict[str, Any]]
    reusable_patterns: list[dict[str, Any]]
    belief_shift: dict[str, Any]
    missing_information: list[dict[str, Any]]
    owner_questions: list[str]
    recommended_next_actions: list[str]
    media_coverage_report: dict[str, Any]
    owned_asset_recommendations: list[dict[str, Any]]
    image2_brief: dict[str, Any]
    evidence: list[dict[str, Any]]
    confidence: float


@dataclass(frozen=True)
class DemandSTPRequest:
    project_id: str
    product_id: str
    auto_create_insights: bool = True


@dataclass(frozen=True)
class DemandSTPBrief:
    project_id: str
    product_id: str
    segmentation: list[dict[str, Any]]
    targeting: dict[str, Any]
    positioning: dict[str, Any]
    n1_profile: dict[str, Any]
    existing_belief: dict[str, Any]
    buying_barrier: dict[str, Any]
    new_belief: dict[str, Any]
    demand_score: dict[str, Any]
    missing_information: list[dict[str, Any]]
    owner_questions: list[str]
    recommended_next_actions: list[str]
    evidence: list[dict[str, Any]]
    confidence: float


def generate_product_analysis_brief(
    request: ProductAnalysisRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> ProductAnalysisBrief:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        brief = get_marketing_brief(
            MarketingBriefRequest(
                project_id=request.project_id,
                product_id=request.product_id,
                output_type="product_analysis",
                auto_create_insights=request.auto_create_insights,
            ),
            config=runtime_config,
            store=metadata_store,
            log_tool_call=False,
        )
        insights = metadata_store.insights.list_all(request.project_id, request.product_id)
        missing = identify_missing_info(
            MissingInfoRequest(request.project_id, request.product_id, target_output="product_analysis"),
            store=metadata_store,
            log_tool_call=False,
        )
        proof_points = [_insight_summary(insight) for insight in insights if insight.insight_type == "proof"]
        objections = [_insight_summary(insight) for insight in insights if insight.insight_type in {"objection", "buying_barrier"}]
        usable_information = [
            brief.product_understanding,
            brief.usp,
            brief.core_competence,
            *proof_points,
            brief.new_belief,
        ]
        return ProductAnalysisBrief(
            project_id=request.project_id,
            product_id=request.product_id,
            product_truth=brief.product_understanding,
            usp=brief.usp,
            core_competence=brief.core_competence,
            proof_points=proof_points,
            objections=objections,
            belief_shift={
                "existing_belief": brief.existing_belief,
                "buying_barrier": brief.buying_barrier,
                "new_belief": brief.new_belief,
            },
            usable_information=usable_information,
            missing_information=[*missing.missing_info, *missing.missing_evidence, *missing.missing_assets, *missing.weak_hypotheses],
            owner_questions=missing.owner_questions,
            recommended_next_actions=[
                "Run market-analysis-rag-builder with DPro 300+ CR after product analysis to find STP, positioning, and good demand.",
                *missing.recommended_next_actions,
            ],
            evidence=brief.evidence,
            confidence=brief.confidence,
        )
    finally:
        if close_store:
            metadata_store.close()


def generate_lp_analysis_brief(
    request: LPAnalysisRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> LPAnalysisBrief:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        if request.auto_create_insights:
            create_insights(
                CreateInsightsRequest(
                    project_id=request.project_id,
                    product_id=request.product_id,
                    insight_type="auto",
                    domain=request.domain,
                    max_insights=30,
                ),
                config=runtime_config,
                store=metadata_store,
                log_tool_call=False,
            )
        chunks = [
            chunk
            for chunk in metadata_store.chunks.list_all(request.project_id, request.product_id)
            if chunk.domain == request.domain
        ]
        insights = metadata_store.insights.list_all(request.project_id, request.product_id)
        reusable_patterns = [
            _insight_summary(insight)
            for insight in insights
            if insight.insight_type == "lp_pattern" and _insight_touches_domain(insight, request.domain, metadata_store)
        ]
        brief = get_marketing_brief(
            MarketingBriefRequest(
                project_id=request.project_id,
                product_id=request.product_id,
                output_type=f"{request.domain}_analysis",
                auto_create_insights=request.auto_create_insights,
            ),
            config=runtime_config,
            store=metadata_store,
            log_tool_call=False,
        )
        missing = identify_missing_info(
            MissingInfoRequest(request.project_id, request.product_id, target_output=f"{request.domain}_analysis", domain=request.domain),
            store=metadata_store,
            log_tool_call=False,
        )
        sequence = [_chunk_summary(chunk, metadata_store) for chunk in chunks[: request.max_sections]]
        return LPAnalysisBrief(
            project_id=request.project_id,
            product_id=request.product_id,
            domain=request.domain,
            structure_sequence=sequence,
            hooks=[item for item in sequence if item["chunk_type"] == "hook"],
            proof_sections=[item for item in sequence if item["chunk_type"] == "proof"],
            ctas=[item for item in sequence if item["chunk_type"] == "cta"],
            reusable_patterns=reusable_patterns,
            belief_shift={
                "existing_belief": brief.existing_belief,
                "buying_barrier": brief.buying_barrier,
                "new_belief": brief.new_belief,
            },
            missing_information=[*missing.missing_info, *missing.missing_evidence, *missing.missing_assets, *missing.weak_hypotheses],
            owner_questions=missing.owner_questions,
            recommended_next_actions=missing.recommended_next_actions,
            media_coverage_report=brief.media_coverage_report,
            owned_asset_recommendations=brief.owned_asset_recommendations,
            image2_brief=brief.image2_brief,
            evidence=[chunk_evidence(chunk, metadata_store) for chunk in chunks[: request.max_sections]],
            confidence=_section_confidence(sequence, reusable_patterns),
        )
    finally:
        if close_store:
            metadata_store.close()


def generate_demand_stp_brief(
    request: DemandSTPRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> DemandSTPBrief:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        brief = get_marketing_brief(
            MarketingBriefRequest(
                project_id=request.project_id,
                product_id=request.product_id,
                output_type="demand_stp",
                auto_create_insights=request.auto_create_insights,
            ),
            config=runtime_config,
            store=metadata_store,
            log_tool_call=False,
        )
        insights = metadata_store.insights.list_all(request.project_id, request.product_id)
        demand_segments = [
            _insight_summary(insight)
            for insight in insights
            if insight.insight_type == "demand_segment" and strategy_seed_insight_is_usable(insight, metadata_store)
        ]
        if not demand_segments:
            demand_segments = [brief.priority_demand]
        missing = identify_missing_info(
            MissingInfoRequest(request.project_id, request.product_id, target_output="demand_stp"),
            store=metadata_store,
            log_tool_call=False,
        )
        positioning = _positioning_statement(brief)
        return DemandSTPBrief(
            project_id=request.project_id,
            product_id=request.product_id,
            segmentation=demand_segments,
            targeting=brief.priority_demand,
            positioning=positioning,
            n1_profile=brief.n1_profile,
            existing_belief=brief.existing_belief,
            buying_barrier=brief.buying_barrier,
            new_belief=brief.new_belief,
            demand_score=brief.demand_score,
            missing_information=[*missing.missing_info, *missing.missing_evidence, *missing.missing_assets, *missing.weak_hypotheses],
            owner_questions=missing.owner_questions,
            recommended_next_actions=[
                "Validate the selected segment with owner/customer evidence.",
                "Use the new belief as the next creative hypothesis only if rejected/weakened hypotheses do not contradict it.",
                *missing.recommended_next_actions,
            ],
            evidence=brief.evidence,
            confidence=brief.confidence,
        )
    finally:
        if close_store:
            metadata_store.close()


def _chunk_summary(chunk: Chunk, store: SQLiteMetadataStore) -> dict[str, Any]:
    source = store.sources.get(chunk.source_id)
    return {
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "domain": chunk.domain,
        "chunk_type": chunk.chunk_type,
        "text": chunk.text,
        "source_locator": source.locator if source is not None else "",
        "raw_path": source.raw_path if source is not None else "",
    }


def _insight_summary(insight: Insight) -> dict[str, Any]:
    return {
        "insight_id": insight.insight_id,
        "insight_type": insight.insight_type,
        "insight_text": insight.insight_text,
        "supporting_chunk_ids": insight.supporting_chunk_ids,
        "supporting_insight_ids": insight.supporting_insight_ids,
        "related_hypothesis_ids": insight.related_hypothesis_ids,
        "related_creative_outcome_ids": insight.related_creative_outcome_ids,
        "related_reflection_ids": insight.related_reflection_ids,
        "assumptions": insight.assumptions,
        "confidence": insight.confidence,
    }


def _insight_touches_domain(insight: Insight, domain: str, store: SQLiteMetadataStore) -> bool:
    if not insight.supporting_chunk_ids:
        return bool(insight.assumptions)
    return any((chunk := store.chunks.get(chunk_id)) is not None and chunk.domain == domain for chunk_id in insight.supporting_chunk_ids)


def _section_confidence(sequence: list[dict[str, Any]], reusable_patterns: list[dict[str, Any]]) -> float:
    if not sequence:
        return 0.0
    chunk_types = {item["chunk_type"] for item in sequence}
    score = 0.45
    if "hook" in chunk_types:
        score += 0.12
    if "proof" in chunk_types:
        score += 0.12
    if "cta" in chunk_types:
        score += 0.1
    if reusable_patterns:
        score += 0.1
    return round(min(1.0, score), 4)


def _positioning_statement(brief: Any) -> dict[str, Any]:
    support_fields = [brief.priority_demand, brief.core_competence, brief.mental_competition, brief.new_belief]
    supporting_chunk_ids = sorted({chunk_id for field in support_fields for chunk_id in field.get("supporting_chunk_ids", [])})
    supporting_insight_ids = sorted({field.get("insight_id") for field in support_fields if field.get("insight_id")})
    text = (
        "Position the product as the recovery-design alternative for the priority demand, "
        "against generic habit tools and willpower-first beliefs."
    )
    assumptions = [] if supporting_chunk_ids else ["Positioning is rule-based until competitor and customer interview evidence is added."]
    confidence_values = [float(field["confidence"]) for field in support_fields if field.get("confidence") is not None]
    confidence = round(sum(confidence_values) / len(confidence_values), 4) if confidence_values else 0.3
    return {
        "text": text,
        "supporting_chunk_ids": supporting_chunk_ids,
        "supporting_insight_ids": supporting_insight_ids,
        "assumptions": assumptions,
        "confidence": confidence,
    }
