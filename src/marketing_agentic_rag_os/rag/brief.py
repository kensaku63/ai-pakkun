"""Marketing brief assembly over the single local RAG core."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig, validate_embedding_runtime
from marketing_agentic_rag_os.core.models import Asset, Chunk, Hypothesis, Insight
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.rag.outcome_policy import (
    OWNED_OUTCOME_VALIDATED,
    VALIDATED_OUTCOME_SOURCES,
    is_learning_insight_usable_for_brief,
    learning_insight_evidence_status,
    learning_insight_record_id,
    learning_insight_validation_source,
)
from marketing_agentic_rag_os.rag.decision_engine import DecisionEngineRequest, run_marketing_decision_engine
from marketing_agentic_rag_os.rag.dpro_spend_weighting import is_strong_dpro_reference
from marketing_agentic_rag_os.rag.evidence import _log_tool_call, chunk_evidence
from marketing_agentic_rag_os.rag.insights import CreateInsightsRequest, create_insights
from marketing_agentic_rag_os.rag.market_scoring import high_exposure_fit_creatives, is_unscored_dpro_like_market_chunk, market_creative_score_from_chunk
from marketing_agentic_rag_os.rag.missing_info import MissingInfoRequest, identify_missing_info


REJECTED_OR_WEAKENED_STATUSES = {"rejected", "weakened", "invalidated", "losing"}
SUPPORTED_STATUSES = {"approved", "supported", "validated", "winning"}
STRATEGY_SEED_INSIGHT_TYPES = {
    "demand_segment",
    "n1_hint",
    "buying_barrier",
    "objection",
    "existing_belief",
    "new_belief",
    "concept_hypothesis",
}


@dataclass(frozen=True)
class MarketingBriefRequest:
    project_id: str
    product_id: str
    output_type: str = "lp"
    target_audience: str | None = None
    auto_create_insights: bool = True
    run_id: str | None = None
    product_slug: str | None = None
    input_manifest: str | None = None
    export_dir: str | None = None


@dataclass(frozen=True)
class MarketingBriefResponse:
    project_id: str
    product_id: str
    output_type: str
    product_understanding: dict[str, Any]
    usp: dict[str, Any]
    core_competence: dict[str, Any]
    priority_demand: dict[str, Any]
    demand_score: dict[str, Any]
    n1_profile: dict[str, Any]
    existing_belief: dict[str, Any]
    mental_competition: dict[str, Any]
    buying_barrier: dict[str, Any]
    new_belief: dict[str, Any]
    ad_concept: dict[str, Any]
    copy_direction: dict[str, Any]
    key_visual_direction: dict[str, Any]
    sales_writing_direction: dict[str, Any]
    required_proof: list[dict[str, Any]]
    high_exposure_fit_creatives: list[dict[str, Any]]
    dpro_acquisition_winner_proxies: list[dict[str, Any]]
    dpro_high_exposure_market_observations: list[dict[str, Any]]
    dpro_objective_breakdown: dict[str, Any]
    dpro_budget_expansion_patterns: list[dict[str, Any]]
    dpro_performance_backed_angles: list[dict[str, Any]]
    dpro_direct_response_hooks: list[dict[str, Any]]
    dpro_article_lp_winning_structures: list[dict[str, Any]]
    dpro_risk_adjusted_opportunities: list[dict[str, Any]]
    dpro_proxy_disclaimer: str
    market_scan_summary: dict[str, Any]
    dpro_appeal_axis_map: dict[str, Any]
    dpro_reference_article_lps: list[dict[str, Any]]
    dpro_risk_warnings: list[dict[str, Any]]
    usable_owned_assets: list[dict[str, Any]]
    reference_article_patterns: list[dict[str, Any]]
    sales_sequence: list[dict[str, Any]]
    owned_asset_recommendations: list[dict[str, Any]]
    image2_brief: dict[str, Any]
    media_coverage_report: dict[str, Any]
    agent_work_order: dict[str, Any]
    n1_concept_hypothesis: dict[str, Any]
    new_cognition_map: dict[str, Any]
    concept_proof_plan: dict[str, Any]
    what_we_learn: dict[str, Any]
    reference_constraints: dict[str, Any]
    sales_atom_sequence: list[dict[str, Any]]
    image_slot_plan: dict[str, Any]
    qa_gates: list[dict[str, Any]]
    decision_engine: dict[str, Any]
    demand_voice_map: dict[str, Any]
    creative_vector_map: dict[str, Any]
    experiment_matrix: list[dict[str, Any]]
    tracking_plan: dict[str, Any]
    shot_board: list[dict[str, Any]]
    image_prompts: list[dict[str, Any]]
    retrieval_audit_summary: list[dict[str, Any]]
    missing_information: list[dict[str, Any]]
    owner_questions: list[str]
    relevant_hypotheses: list[dict[str, Any]]
    relevant_winning_learnings: list[dict[str, Any]]
    relevant_losing_learnings: list[dict[str, Any]]
    avoidance_rules: list[dict[str, Any]]
    previous_creative_outcomes: list[dict[str, Any]]
    reflection_summary: list[dict[str, Any]]
    supported_hypotheses: list[dict[str, Any]]
    rejected_or_weakened_hypotheses: list[dict[str, Any]]
    evidence: list[dict[str, Any]]
    confidence: float


def get_marketing_brief(
    request: MarketingBriefRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    log_tool_call: bool = True,
) -> MarketingBriefResponse:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)

    try:
        response = _get_marketing_brief(request, runtime_config, metadata_store)
        if log_tool_call:
            _log_tool_call(
                metadata_store,
                "get_marketing_brief",
                asdict(request),
                {
                    "evidence_count": len(response.evidence),
                    "missing_count": len(response.missing_information),
                    "rejected_or_weakened_hypothesis_count": len(response.rejected_or_weakened_hypotheses),
                    "confidence": response.confidence,
                },
                "success",
            )
        return response
    except Exception as exc:
        if log_tool_call:
            _log_tool_call(metadata_store, "get_marketing_brief", asdict(request), {"error": str(exc)}, "error")
        raise
    finally:
        if close_store:
            metadata_store.close()


def _get_marketing_brief(
    request: MarketingBriefRequest,
    config: RuntimeConfig,
    store: SQLiteMetadataStore,
) -> MarketingBriefResponse:
    if not request.project_id.strip():
        raise ValueError("project_id must not be empty")
    if not request.product_id.strip():
        raise ValueError("product_id must not be empty")
    if not request.output_type.strip():
        raise ValueError("output_type must not be empty")

    chunks = store.chunks.list_all(request.project_id, request.product_id)
    if config.vector_space_strict:
        validate_embedding_runtime(config, operation="get_marketing_brief")
        coverage = LanceDBVectorStore(config).audit_chunk_vector_coverage(chunks)
        if not coverage["ok"]:
            raise RuntimeError(
                "canonical vector missing / run reembed-vectors "
                f"(active_vector_table={coverage['active_vector_table']}, "
                f"total_chunks={coverage['total_chunks']}, "
                f"missing_vectors={coverage['missing_vectors']}, "
                f"stale_vectors={coverage['stale_vectors']})"
            )
    if request.auto_create_insights and chunks:
        create_insights(
            CreateInsightsRequest(
                project_id=request.project_id,
                product_id=request.product_id,
                insight_type="auto",
                max_insights=30,
            ),
            config=config,
            store=store,
            log_tool_call=False,
        )

    insights = store.insights.list_all(request.project_id, request.product_id)
    hypotheses = store.hypotheses.list_all(request.project_id, request.product_id)
    outcomes = store.creative_outcomes.list_all(request.project_id, request.product_id)
    reflections = store.reflections.list_all(request.project_id, request.product_id)
    assets = store.assets.list_all(request.project_id, request.product_id)
    high_exposure_creatives = high_exposure_fit_creatives(chunks)
    dpro_sections = _dpro_brief_sections(chunks)
    article_lp_chunks = [chunk for chunk in chunks if chunk.domain == "article_lp"]
    missing = identify_missing_info(
        MissingInfoRequest(
            project_id=request.project_id,
            product_id=request.product_id,
            target_output=request.output_type,
        ),
        store=store,
        log_tool_call=False,
    )

    product_understanding = _best_field(insights, {"product_value"}, "product_understanding", store)
    usp = _best_field(insights, {"usp"}, "usp", store)
    core_competence = _best_field(insights, {"core_competence"}, "core_competence", store)
    priority_demand = _best_field(insights, {"demand_segment"}, "priority_demand", store)
    n1_profile = _best_field(insights, {"n1_hint"}, "n1_profile", store)
    existing_belief = _best_field(insights, {"existing_belief"}, "existing_belief", store)
    buying_barrier = _best_field(insights, {"buying_barrier", "objection"}, "buying_barrier", store)
    concept_hypothesis = _best_field(insights, {"concept_hypothesis"}, "concept_hypothesis", store)
    new_belief = _best_field(insights, {"new_belief"}, "new_belief", store)
    sales_writing_direction = _best_field(insights, {"lp_pattern", "sales_writing_principle"}, "sales_writing_direction", store)
    reference_article_patterns = _reference_article_patterns(insights, article_lp_chunks)
    sales_sequence = [_chunk_summary(chunk, store) for chunk in article_lp_chunks[:24]]
    media_coverage_report = _media_coverage_report(article_lp_chunks, request.output_type)
    owned_asset_recommendations = _owned_asset_recommendations(assets, request.output_type)
    image2_brief = _image2_brief(request.output_type, owned_asset_recommendations, media_coverage_report)
    reference_constraints = _reference_constraints(article_lp_chunks, request.output_type)
    sales_atom_sequence = _sales_atom_sequence(article_lp_chunks, request.output_type)
    image_slot_plan = _image_slot_plan(article_lp_chunks, request.output_type, owned_asset_recommendations)

    mental_competition = _mental_competition(existing_belief, buying_barrier)
    concept_proof_items = [_insight_summary(insight) for insight in insights if insight.insight_type in {"concept_proof", "proof"}]
    n1_concept_hypothesis = _n1_concept_hypothesis(n1_profile, existing_belief, buying_barrier, mental_competition, concept_hypothesis, new_belief, concept_proof_items, request.output_type)
    new_cognition_map = _new_cognition_map(existing_belief, buying_barrier, mental_competition, concept_hypothesis, new_belief, request.output_type)
    ad_concept = _synthesized_direction(
        "ad_concept",
        "Show the target customer that repeated failure is a system-design problem, then offer the product as the recovery-design alternative.",
        [usp, priority_demand, new_belief],
    )
    copy_direction = _synthesized_direction(
        "copy_direction",
        "Lead with the belief shift, prove the recovery mechanism, and move into a concrete reset CTA.",
        [new_belief, sales_writing_direction, usp],
    )
    key_visual_direction = _synthesized_direction(
        "key_visual_direction",
        "Visualize a missed-day recovery plan instead of a generic streak tracker.",
        [core_competence, new_belief, priority_demand],
    )

    learning_insights = [insight for insight in insights if "learning" in insight.insight_type.lower()]
    usable_learning_insights = [insight for insight in learning_insights if is_learning_insight_usable_for_brief(insight, store)]
    winning_learnings = [_learning_summary(insight, store) for insight in usable_learning_insights if "winning" in insight.insight_type.lower()]
    losing_learnings = [_learning_summary(insight, store) for insight in usable_learning_insights if "losing" in insight.insight_type.lower()]
    avoidance_rules = [
        _insight_summary(insight)
        for insight in insights
        if insight.insight_type in {"avoidance_rule", "creative_principle"}
    ]
    avoidance_rules.extend(_avoidance_rules_from_losing_learnings(losing_learnings))

    relevant_hypotheses = [
        _hypothesis_summary(hypothesis)
        for hypothesis in hypotheses
        if hypothesis.status.lower() not in REJECTED_OR_WEAKENED_STATUSES
    ]
    supported_hypotheses = [
        _hypothesis_summary(hypothesis)
        for hypothesis in hypotheses
        if hypothesis.status.lower() in SUPPORTED_STATUSES
    ]
    rejected_or_weakened = [
        {
            **_hypothesis_summary(hypothesis),
            "warning": "Do not reuse this hypothesis uncritically; status requires owner or evidence review.",
        }
        for hypothesis in hypotheses
        if hypothesis.status.lower() in REJECTED_OR_WEAKENED_STATUSES
    ]

    required_proof = [_insight_summary(insight) for insight in insights if insight.insight_type in {"proof", "concept_proof"}]
    missing_information = [
        *missing.missing_info,
        *missing.missing_evidence,
        *missing.missing_assets,
        *missing.weak_hypotheses,
    ]
    concept_proof_plan = _concept_proof_plan(sales_atom_sequence, new_cognition_map, concept_proof_items, request.output_type)
    what_we_learn = _what_we_learn(n1_concept_hypothesis, concept_proof_plan, request.output_type)
    qa_gates = _qa_gates(request.output_type, missing_information, media_coverage_report, reference_constraints, sales_atom_sequence)
    agent_work_order = _agent_work_order(request, reference_constraints, sales_atom_sequence, image_slot_plan, qa_gates)
    owner_questions = sorted(
        {
            *missing.owner_questions,
            *[question for insight in insights for question in insight.owner_questions],
        }
    )

    field_values = [
        product_understanding,
        usp,
        core_competence,
        priority_demand,
        n1_profile,
        existing_belief,
        mental_competition,
        buying_barrier,
        new_belief,
        concept_hypothesis,
        sales_writing_direction,
        ad_concept,
        copy_direction,
        key_visual_direction,
    ]
    evidence = _brief_evidence(field_values, required_proof, winning_learnings, losing_learnings, avoidance_rules, hypotheses, store)
    evidence = _dedupe_evidence(
        [
            *evidence,
            *[
                chunk_evidence(chunk, store)
                for chunk in chunks
                if chunk.chunk_id in {item["chunk_id"] for item in high_exposure_creatives}
            ],
        ]
    )
    if request.output_type == "article_lp":
        evidence = _dedupe_evidence([*evidence, *[chunk_evidence(chunk, store) for chunk in article_lp_chunks[:12]]])
    decision_response = None
    blocked_decision_engine: dict[str, Any] = {}
    if request.output_type == "article_lp" and _has_high_severity_block(qa_gates):
        blocked_decision_engine = _blocked_decision_engine_for_qa_gates(request, qa_gates)
    elif request.output_type == "article_lp":
        decision_response = run_marketing_decision_engine(
            DecisionEngineRequest(
                project_id=request.project_id,
                product_id=request.product_id,
                output_type=request.output_type,
                run_id=request.run_id,
                product_slug=request.product_slug,
                input_manifest=request.input_manifest,
                export_dir=request.export_dir,
            ),
            config=config,
            store=store,
        )
    decision_engine_payload = decision_response.decision_engine if decision_response else blocked_decision_engine
    agent_work_order = _agent_work_order_with_decision_status(agent_work_order, decision_engine_payload)

    return MarketingBriefResponse(
        project_id=request.project_id,
        product_id=request.product_id,
        output_type=request.output_type,
        product_understanding=product_understanding,
        usp=usp,
        core_competence=core_competence,
        priority_demand=priority_demand,
        demand_score=_demand_score(priority_demand, missing_information),
        n1_profile=n1_profile,
        existing_belief=existing_belief,
        mental_competition=mental_competition,
        buying_barrier=buying_barrier,
        new_belief=new_belief,
        ad_concept=ad_concept,
        copy_direction=copy_direction,
        key_visual_direction=key_visual_direction,
        sales_writing_direction=sales_writing_direction,
        required_proof=required_proof,
        high_exposure_fit_creatives=high_exposure_creatives,
        dpro_acquisition_winner_proxies=dpro_sections["dpro_acquisition_winner_proxies"],
        dpro_high_exposure_market_observations=dpro_sections["dpro_high_exposure_market_observations"],
        dpro_objective_breakdown=dpro_sections["dpro_objective_breakdown"],
        dpro_budget_expansion_patterns=dpro_sections["dpro_budget_expansion_patterns"],
        dpro_performance_backed_angles=dpro_sections["dpro_performance_backed_angles"],
        dpro_direct_response_hooks=dpro_sections["dpro_direct_response_hooks"],
        dpro_article_lp_winning_structures=dpro_sections["dpro_article_lp_winning_structures"],
        dpro_risk_adjusted_opportunities=dpro_sections["dpro_risk_adjusted_opportunities"],
        dpro_proxy_disclaimer=dpro_sections["dpro_proxy_disclaimer"],
        market_scan_summary=dpro_sections["market_scan_summary"],
        dpro_appeal_axis_map=dpro_sections["dpro_appeal_axis_map"],
        dpro_reference_article_lps=dpro_sections["dpro_reference_article_lps"],
        dpro_risk_warnings=dpro_sections["dpro_risk_warnings"],
        usable_owned_assets=[asdict(asset) for asset in assets],
        reference_article_patterns=reference_article_patterns,
        sales_sequence=sales_sequence,
        owned_asset_recommendations=owned_asset_recommendations,
        image2_brief=image2_brief,
        media_coverage_report=media_coverage_report,
        agent_work_order=agent_work_order,
        n1_concept_hypothesis=n1_concept_hypothesis,
        new_cognition_map=new_cognition_map,
        concept_proof_plan=concept_proof_plan,
        what_we_learn=what_we_learn,
        reference_constraints=reference_constraints,
        sales_atom_sequence=sales_atom_sequence,
        image_slot_plan=image_slot_plan,
        qa_gates=qa_gates,
        decision_engine=decision_engine_payload,
        demand_voice_map=decision_response.demand_voice_map if decision_response else {},
        creative_vector_map=decision_response.creative_vector_map if decision_response else {},
        experiment_matrix=decision_response.experiment_matrix if decision_response else [],
        tracking_plan=decision_response.tracking_plan if decision_response else {},
        shot_board=decision_response.shot_board if decision_response else [],
        image_prompts=decision_response.image_prompts if decision_response else [],
        retrieval_audit_summary=decision_response.retrieval_audit_summary if decision_response else [],
        missing_information=missing_information,
        owner_questions=owner_questions,
        relevant_hypotheses=relevant_hypotheses,
        relevant_winning_learnings=winning_learnings,
        relevant_losing_learnings=losing_learnings,
        avoidance_rules=avoidance_rules,
        previous_creative_outcomes=[asdict(outcome) for outcome in outcomes],
        reflection_summary=[asdict(reflection) for reflection in reflections],
        supported_hypotheses=supported_hypotheses,
        rejected_or_weakened_hypotheses=rejected_or_weakened,
        evidence=evidence,
        confidence=_brief_confidence(field_values, required_proof, missing_information, rejected_or_weakened),
    )


def _best_field(
    insights: list[Insight],
    insight_types: set[str],
    field_name: str,
    store: SQLiteMetadataStore | None = None,
) -> dict[str, Any]:
    matches = [insight for insight in insights if insight.insight_type in insight_types]
    if store is not None and insight_types.intersection(STRATEGY_SEED_INSIGHT_TYPES):
        matches = [insight for insight in matches if strategy_seed_insight_is_usable(insight, store)]
    if not matches:
        return _assumption_field(field_name, f"No {field_name.replace('_', ' ')} insight is available yet.")
    best = sorted(matches, key=lambda item: (-(item.confidence or 0.0), item.created_at, item.insight_id))[0]
    return {
        "field": field_name,
        "text": best.insight_text,
        "source": "insight",
        "insight_id": best.insight_id,
        "insight_type": best.insight_type,
        "supporting_chunk_ids": best.supporting_chunk_ids,
        "supporting_insight_ids": best.supporting_insight_ids,
        "assumptions": best.assumptions,
        "confidence": best.confidence,
    }


def strategy_seed_insight_is_usable(insight: Insight, store: SQLiteMetadataStore) -> bool:
    if insight.insight_type not in STRATEGY_SEED_INSIGHT_TYPES:
        return True
    if not insight.supporting_chunk_ids:
        return True
    supporting_chunks = [
        chunk
        for chunk_id in insight.supporting_chunk_ids
        if (chunk := store.chunks.get(chunk_id)) is not None
    ]
    if not supporting_chunks:
        return True
    return not all(is_unscored_dpro_like_market_chunk(chunk) for chunk in supporting_chunks)


def _assumption_field(field_name: str, text: str) -> dict[str, Any]:
    return {
        "field": field_name,
        "text": text,
        "source": "assumption",
        "insight_id": "",
        "insight_type": "",
        "supporting_chunk_ids": [],
        "supporting_insight_ids": [],
        "assumptions": [text],
        "confidence": 0.25,
    }


def _mental_competition(existing_belief: dict[str, Any], buying_barrier: dict[str, Any]) -> dict[str, Any]:
    if existing_belief["supporting_chunk_ids"] or buying_barrier["supporting_chunk_ids"]:
        return _synthesized_direction(
            "mental_competition",
            "The customer compares the product against generic habit apps and their past failed attempts.",
            [existing_belief, buying_barrier],
        )
    return _assumption_field(
        "mental_competition",
        "Mental competition is unknown until competitor or customer interview evidence is added.",
    )


def _synthesized_direction(field_name: str, text: str, support_fields: list[dict[str, Any]]) -> dict[str, Any]:
    supporting_chunk_ids = sorted({chunk_id for field in support_fields for chunk_id in field["supporting_chunk_ids"]})
    supporting_insight_ids = sorted({field["insight_id"] for field in support_fields if field.get("insight_id")})
    assumptions = []
    if not supporting_chunk_ids and not supporting_insight_ids:
        assumptions.append("Rule-based brief synthesis without direct supporting evidence.")
    confidences = [float(field["confidence"]) for field in support_fields if field.get("confidence") is not None]
    confidence = round(sum(confidences) / len(confidences), 4) if confidences else 0.35
    return {
        "field": field_name,
        "text": text,
        "source": "synthesis",
        "insight_id": "",
        "insight_type": "",
        "supporting_chunk_ids": supporting_chunk_ids,
        "supporting_insight_ids": supporting_insight_ids,
        "assumptions": assumptions,
        "confidence": confidence,
    }


def _demand_score(priority_demand: dict[str, Any], missing_information: list[dict[str, Any]]) -> dict[str, Any]:
    high_missing = sum(1 for item in missing_information if item.get("severity") == "high")
    base = float(priority_demand.get("confidence") or 0.25)
    score = max(0.1, min(1.0, base - 0.08 * high_missing))
    return {
        "score": round(score, 4),
        "basis": "Demand score is a local heuristic from demand evidence confidence minus high-severity evidence gaps.",
        "supporting_chunk_ids": priority_demand.get("supporting_chunk_ids", []),
        "assumptions": priority_demand.get("assumptions", []),
    }


def _n1_concept_hypothesis(
    n1_profile: dict[str, Any],
    existing_belief: dict[str, Any],
    buying_barrier: dict[str, Any],
    mental_competition: dict[str, Any],
    concept_hypothesis: dict[str, Any],
    new_belief: dict[str, Any],
    proof_items: list[dict[str, Any]],
    output_type: str,
) -> dict[str, Any]:
    if output_type != "article_lp":
        return {}
    supporting_chunk_ids = sorted(
        {
            *n1_profile.get("supporting_chunk_ids", []),
            *existing_belief.get("supporting_chunk_ids", []),
            *buying_barrier.get("supporting_chunk_ids", []),
            *mental_competition.get("supporting_chunk_ids", []),
            *concept_hypothesis.get("supporting_chunk_ids", []),
            *new_belief.get("supporting_chunk_ids", []),
            *[chunk_id for item in proof_items for chunk_id in item.get("supporting_chunk_ids", [])],
        }
    )
    missing = []
    if not n1_profile.get("supporting_chunk_ids"):
        missing.append("primaryN1")
    if not concept_hypothesis.get("supporting_chunk_ids"):
        missing.append("concept.selected")
    if not existing_belief.get("supporting_chunk_ids") or not new_belief.get("supporting_chunk_ids"):
        missing.append("concept.beliefShift")
    if not concept_hypothesis.get("supporting_chunk_ids"):
        missing.append("concept.data_sources")
    return {
        "gate_status": "pass" if not missing else "blocked_missing_" + "_".join(missing),
        "primaryN1": {
            "text": n1_profile["text"],
            "source": n1_profile["source"],
            "supporting_chunk_ids": n1_profile.get("supporting_chunk_ids", []),
            "selection_framework": {
                "formula": "population * probability * amount * brain_competitor_scarcity",
                "status": "requires_rag_or_owner_confirmation" if "primaryN1" in missing else "evidence_backed",
            },
        },
        "concept": {
            "selected": concept_hypothesis["text"],
            "definition": "The one belief that makes the N1's buying barrier disappear if they accept it.",
            "beliefShift": {
                "before": existing_belief["text"],
                "barrier": buying_barrier["text"],
                "after": new_belief["text"],
            },
            "data_sources": supporting_chunk_ids,
        },
        "mental_competition": mental_competition,
        "proof_source_count": len({chunk_id for item in proof_items for chunk_id in item.get("supporting_chunk_ids", [])}),
        "missing_fields": missing,
        "supporting_chunk_ids": supporting_chunk_ids,
    }


def _new_cognition_map(
    existing_belief: dict[str, Any],
    buying_barrier: dict[str, Any],
    mental_competition: dict[str, Any],
    concept_hypothesis: dict[str, Any],
    new_belief: dict[str, Any],
    output_type: str,
) -> dict[str, Any]:
    if output_type != "article_lp":
        return {}
    support = sorted(
        {
            *existing_belief.get("supporting_chunk_ids", []),
            *buying_barrier.get("supporting_chunk_ids", []),
            *mental_competition.get("supporting_chunk_ids", []),
            *concept_hypothesis.get("supporting_chunk_ids", []),
            *new_belief.get("supporting_chunk_ids", []),
        }
    )
    return {
        "current_belief": existing_belief,
        "belief_hole": {
            "field": "belief_hole",
            "text": buying_barrier["text"],
            "supporting_chunk_ids": buying_barrier.get("supporting_chunk_ids", []),
            "confidence": buying_barrier.get("confidence", 0.25),
        },
        "new_belief": new_belief,
        "concept_to_prove": concept_hypothesis,
        "mental_competition": mental_competition,
        "article_lp_role": "Use each section, image, and CTA to move the N1 from current belief to new belief.",
        "supporting_chunk_ids": support,
    }


def _dpro_brief_sections(chunks: list[Chunk]) -> dict[str, Any]:
    dpro_chunks = [chunk for chunk in chunks if chunk.domain == "market" and chunk.modality == "dpro_cr"]
    scored: list[dict[str, Any]] = []
    for chunk in dpro_chunks:
        score = market_creative_score_from_chunk(chunk)
        if not score:
            continue
        metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}
        evidence_metadata = chunk.evidence_metadata if isinstance(chunk.evidence_metadata, dict) else {}
        scored.append(
            {
                "chunk_id": chunk.chunk_id,
                "source_id": chunk.source_id,
                "text": _excerpt_text(chunk.text, 220),
                "advertiser_name": metadata.get("advertiser_name", ""),
                "product_name": metadata.get("product_name", ""),
                "genre_name": metadata.get("genre_name", ""),
                "transition_url": metadata.get("transition_url", ""),
                "transition_type": metadata.get("transition_type", ""),
                "cost": metadata.get("cost"),
                "cost_difference": metadata.get("cost_difference"),
                "dpro_ad_objective_raw": score.get("dpro_ad_objective_raw", metadata.get("ad_objective", "")),
                "canonical_ad_objective": score.get("canonical_ad_objective", metadata.get("canonical_ad_objective", "unknown")),
                "dpro_objective_classification": score.get(
                    "dpro_objective_classification",
                    metadata.get("dpro_objective_classification", {}),
                ),
                "performance_proxy_strength": float(score.get("performance_proxy_strength") or evidence_metadata.get("performance_proxy_strength") or 0.0),
                "commercial_signal_tier": score.get("commercial_signal_tier", evidence_metadata.get("commercial_signal_tier", "D")),
                "dpro_spend_tier_code": score.get("dpro_spend_tier_code", evidence_metadata.get("dpro_spend_tier_code", "")),
                "dpro_reference_weight": float(score.get("dpro_reference_weight") or evidence_metadata.get("dpro_reference_weight") or 0.0),
                "strategy_priority_weight": float(score.get("strategy_priority_weight") or evidence_metadata.get("strategy_priority_weight") or 0.0),
                "public_safe_label": score.get("public_safe_label", evidence_metadata.get("public_safe_label", "high_exposure_market_observation")),
                "claim_policy": score.get("claim_policy", evidence_metadata.get("claim_policy", {})),
                "classifications": list(score.get("classifications", evidence_metadata.get("tags", []))),
                "appeal_axes": list(score.get("appeal_axes", [])),
                "primary_axis": score.get("primary_axis", "unknown"),
                "risk_level": score.get("risk_level", "unknown"),
                "risk_terms": score.get("risk_terms", []),
                "status": score.get("status", "unknown"),
                "not_direct_cvr_proof": True,
                "reuse_permission": evidence_metadata.get("reuse_permission", "reference_only"),
                "usage_policy": evidence_metadata.get("usage_policy", "performance_backed_market_learning"),
                "warning": "Budget and delivery behavior are commercial traction proxies, not direct CVR/CPA/revenue proof. Use structure and market learning only.",
            }
        )

    ranked = sorted(scored, key=lambda item: (-item["strategy_priority_weight"], -item["performance_proxy_strength"], str(item["chunk_id"])))
    high_exposure_observation_candidates = [
        item
        for item in ranked
        if is_strong_dpro_reference(item) and "performance_backed_market_signal" in item["classifications"]
    ]
    high_exposure_observations = high_exposure_observation_candidates[:8]
    winner_proxies = [
        item
        for item in high_exposure_observation_candidates
        if item.get("canonical_ad_objective") == "acquisition"
    ][:8]
    reference_lps = [
        item
        for item in ranked
        if item.get("transition_url") and "reference_structure_signal" in item["classifications"]
    ][:8]
    risk_warnings = [
        {
            "chunk_id": item["chunk_id"],
            "risk_level": item["risk_level"],
            "risk_terms": item["risk_terms"],
            "recommended_action": "Do not reuse this copy. Extract only the funnel role, CTA placement, or proof order after human review.",
        }
        for item in ranked
        if item["risk_level"] in {"medium", "high", "critical"} or "copy_reuse_forbidden" in item["classifications"]
    ][:12]
    axis_map: dict[str, dict[str, Any]] = {}
    for item in ranked:
        axes = item["appeal_axes"] or [item["primary_axis"] or "unknown"]
        for axis in axes:
            bucket = axis_map.setdefault(axis, {"count": 0, "top_chunk_ids": [], "avg_performance_proxy_strength": 0.0})
            bucket["count"] += 1
            bucket["top_chunk_ids"].append(item["chunk_id"])
            bucket["avg_performance_proxy_strength"] += item["performance_proxy_strength"]
    for bucket in axis_map.values():
        bucket["top_chunk_ids"] = bucket["top_chunk_ids"][:5]
        bucket["avg_performance_proxy_strength"] = round(bucket["avg_performance_proxy_strength"] / max(bucket["count"], 1), 4)
    objective_breakdown = _dpro_objective_breakdown(ranked)

    return {
        "dpro_acquisition_winner_proxies": winner_proxies,
        "dpro_high_exposure_market_observations": high_exposure_observations,
        "dpro_objective_breakdown": objective_breakdown,
        "dpro_budget_expansion_patterns": _dpro_budget_patterns(ranked),
        "dpro_performance_backed_angles": [
            {
                "axis": item["primary_axis"],
                "chunk_id": item["chunk_id"],
                "product_name": item["product_name"],
                "dpro_ad_objective_raw": item["dpro_ad_objective_raw"],
                "canonical_ad_objective": item["canonical_ad_objective"],
                "dpro_objective_classification": item["dpro_objective_classification"],
                "strength": item["performance_proxy_strength"],
                "dpro_reference_weight": item["dpro_reference_weight"],
                "strategy_priority_weight": item["strategy_priority_weight"],
                "public_safe_label": item["public_safe_label"],
                "tier": item["commercial_signal_tier"],
                "angle_excerpt": item["text"],
            }
            for item in winner_proxies[:8]
        ],
        "dpro_direct_response_hooks": [
            {
                "chunk_id": item["chunk_id"],
                "advertiser_name": item["advertiser_name"],
                "product_name": item["product_name"],
                "hook_excerpt": item["text"],
                "transition_type": item["transition_type"],
                "dpro_ad_objective_raw": item["dpro_ad_objective_raw"],
                "canonical_ad_objective": item["canonical_ad_objective"],
                "dpro_objective_classification": item["dpro_objective_classification"],
                "warning": item["warning"],
            }
            for item in ranked
            if item.get("canonical_ad_objective") == "acquisition" and "acquisition_funnel_signal" in item["classifications"]
        ][:8],
        "dpro_article_lp_winning_structures": reference_lps,
        "dpro_risk_adjusted_opportunities": [
            item for item in ranked if item["status"] in {"usable", "copy_blocked_caution"}
        ][:8],
        "dpro_proxy_disclaimer": "DPro acquisition creatives are behavioral market proxies inferred from budget/delivery/transition signals. They are not direct CVR, CPA, revenue, or sales proof; competitor copy is reference-only and must not be reused verbatim.",
        "market_scan_summary": {
            "dpro_creative_count": len(dpro_chunks),
            "scored_dpro_creative_count": len(scored),
            "winner_proxy_count": len(winner_proxies),
            "high_exposure_market_observation_count": len(high_exposure_observations),
            "reference_article_lp_count": len(reference_lps),
            "risk_warning_count": len(risk_warnings),
            "commercial_signal_tier_counts": _count_by(ranked, "commercial_signal_tier"),
            "dpro_objective_counts": objective_breakdown["canonical_counts"],
        },
        "dpro_appeal_axis_map": axis_map,
        "dpro_reference_article_lps": reference_lps,
        "dpro_risk_warnings": risk_warnings,
    }


def _dpro_budget_patterns(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in items:
        grouped.setdefault(str(item.get("primary_axis") or "unknown"), []).append(item)
    patterns = []
    for axis, axis_items in grouped.items():
        patterns.append(
            {
                "axis": axis,
                "creative_count": len(axis_items),
                "top_chunk_ids": [item["chunk_id"] for item in axis_items[:5]],
                "avg_performance_proxy_strength": round(sum(item["performance_proxy_strength"] for item in axis_items) / max(len(axis_items), 1), 4),
                "avg_cost_difference": round(sum(float(item.get("cost_difference") or 0.0) for item in axis_items) / max(len(axis_items), 1), 4),
                "policy": "Budget expansion is treated as a market behavior proxy, not as direct sales proof.",
            }
        )
    return sorted(patterns, key=lambda item: (-item["avg_performance_proxy_strength"], item["axis"]))[:8]


def _dpro_objective_breakdown(items: list[dict[str, Any]]) -> dict[str, Any]:
    canonical_counts = {"acquisition": 0, "awareness": 0, "unknown": 0}
    source_counts: dict[str, int] = {}
    override_reason_counts: dict[str, int] = {}
    for item in items:
        canonical = str(item.get("canonical_ad_objective") or "unknown")
        canonical_counts[canonical if canonical in canonical_counts else "unknown"] += 1
        classification = item.get("dpro_objective_classification")
        if not isinstance(classification, dict):
            classification = {}
        source = str(classification.get("source") or "unknown")
        source_counts[source] = source_counts.get(source, 0) + 1
        for reason in classification.get("override_reasons", []) or []:
            reason = str(reason)
            override_reason_counts[reason] = override_reason_counts.get(reason, 0) + 1
    return {
        **canonical_counts,
        "canonical_counts": canonical_counts,
        "source_counts": source_counts,
        "override_reason_counts": override_reason_counts,
        "policy": "DPro ad_objective is the default authority; transition_type, LP shape, CTA, or URL do not auto-convert awareness to acquisition. demo_offer-related items are canonical acquisition by exception.",
    }


def _count_by(items: list[dict[str, Any]], key: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for item in items:
        value = str(item.get(key) or "unknown")
        counts[value] = counts.get(value, 0) + 1
    return counts


def _reference_article_patterns(insights: list[Insight], article_lp_chunks: list[Chunk]) -> list[dict[str, Any]]:
    patterns = [
        _insight_summary(insight)
        for insight in insights
        if insight.insight_type == "lp_pattern" and any(chunk.chunk_id in insight.supporting_chunk_ids for chunk in article_lp_chunks)
    ]
    if patterns:
        return patterns
    if not article_lp_chunks:
        return []

    sequence = []
    supporting_chunk_ids = []
    for chunk in article_lp_chunks[:12]:
        if chunk.chunk_type not in sequence:
            sequence.append(chunk.chunk_type)
        supporting_chunk_ids.append(chunk.chunk_id)
    return [
        {
            "insight_id": "",
            "insight_type": "reference_article_pattern",
            "insight_text": "Reference article LP pattern: " + " -> ".join(sequence),
            "supporting_chunk_ids": supporting_chunk_ids,
            "supporting_insight_ids": [],
            "related_hypothesis_ids": [],
            "related_creative_outcome_ids": [],
            "related_reflection_ids": [],
            "assumptions": ["Generated from article_lp chunk order without a persisted lp_pattern insight."],
            "confidence": 0.55,
        }
    ]


def _chunk_summary(chunk: Chunk, store: SQLiteMetadataStore) -> dict[str, Any]:
    source = store.sources.get(chunk.source_id)
    return {
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "domain": chunk.domain,
        "modality": chunk.modality,
        "chunk_type": chunk.chunk_type,
        "text": chunk.text,
        "source_locator": source.locator if source is not None else "",
        "raw_path": source.raw_path if source is not None else "",
    }


def _owned_asset_recommendations(assets: list[Asset], output_type: str) -> list[dict[str, Any]]:
    if assets:
        return [
            {
                "asset_id": asset.asset_id,
                "asset_type": asset.asset_type,
                "file_path": asset.file_path,
                "usage_hint": asset.usage_hint,
                "reuse_permission": asset.reuse_permission,
                "best_for": asset.best_for,
                "recommended_action": "Use this owned asset when it supports the current proof, authority, brand, or visual explanation block.",
            }
            for asset in assets
        ]
    if output_type in {"article_lp", "article_lp_analysis", "lp", "lp_analysis", "video_ad"}:
        return [
            {
                "asset_id": "",
                "asset_type": "official_asset",
                "file_path": "",
                "usage_hint": "Pull logos, badges, product screenshots, official LP/HP images, or authority assets before drafting final visuals.",
                "reuse_permission": "unknown",
                "best_for": ["brand", "authority", "trust"],
                "recommended_action": "Run owned-asset-rag-builder or ingest official HP/LP assets into creative_asset.",
            },
            {
                "asset_id": "",
                "asset_type": "image2_generated_asset",
                "file_path": "",
                "usage_hint": "Create missing article LP visuals with Image2 using a prompt of 10 items or fewer.",
                "reuse_permission": "generated",
                "best_for": ["first_view", "mechanism", "CTA", "comparison"],
                "recommended_action": "Generate new visuals only after owned assets and official assets are checked.",
            },
        ]
    return []


def _image2_brief(
    output_type: str,
    owned_asset_recommendations: list[dict[str, Any]],
    media_coverage_report: dict[str, Any],
) -> dict[str, Any]:
    if output_type not in {"article_lp", "article_lp_analysis", "lp", "lp_analysis", "video_ad"}:
        return {}
    return {
        "model": "gpt-image-2",
        "max_prompt_items": 10,
        "prompt_items": [
            "intent",
            "reference_material",
            "key_visual_direction",
            "main_text",
            "supporting_text",
            "brand_assets",
            "avoid",
            "usage_block",
        ],
        "rules": [
            "Use owned logos, badges, and official assets when available.",
            "Do not overload one prompt with many objects or scenes.",
            "Optimize generated article LP images with lp-image-optimizer before embedding.",
        ],
        "owned_asset_gate": "available" if owned_asset_recommendations and owned_asset_recommendations[0].get("asset_id") else "missing_or_needs_creation",
        "media_text_gate": media_coverage_report.get("gate_status", "not_applicable"),
    }


def _media_coverage_report(article_lp_chunks: list[Chunk], output_type: str) -> dict[str, Any]:
    counts = {
        "text": sum(1 for chunk in article_lp_chunks if chunk.modality == "text"),
        "image_ocr": sum(1 for chunk in article_lp_chunks if chunk.modality == "image_ocr"),
        "gif_ocr": sum(1 for chunk in article_lp_chunks if chunk.modality == "gif_ocr"),
        "video_ocr": sum(1 for chunk in article_lp_chunks if chunk.modality == "video_ocr"),
        "video_transcript": sum(1 for chunk in article_lp_chunks if chunk.modality == "video_transcript"),
    }
    media_count = counts["image_ocr"] + counts["gif_ocr"] + counts["video_ocr"] + counts["video_transcript"]
    if not output_type.startswith("article_lp"):
        status = "not_applicable"
    elif not article_lp_chunks:
        status = "blocked_no_reference_article_lp"
    elif media_count == 0:
        status = "blocked_no_media_text_chunks"
    else:
        status = "pass"
    return {
        "article_lp_chunk_count": len(article_lp_chunks),
        "modality_counts": counts,
        "gate_status": status,
        "rule": "Article LP production must not rely on text chunks alone; image, GIF, and video text must be OCR/transcribed or explicitly reported as no-text.",
    }


def _reference_constraints(article_lp_chunks: list[Chunk], output_type: str) -> dict[str, Any]:
    if output_type != "article_lp":
        return {}
    if not article_lp_chunks:
        return {
            "gate_status": "blocked_no_reference_article_lp",
            "rule": "A reference article LP must be ingested before article LP production.",
            "tolerances": _style_tolerances(),
        }

    total_chars = sum(len(chunk.text) for chunk in article_lp_chunks)
    modality_counts: dict[str, int] = {}
    chunk_type_counts: dict[str, int] = {}
    cta_positions: list[float] = []
    emphasis_chunks = 0
    max_index = max(len(article_lp_chunks) - 1, 1)
    for index, chunk in enumerate(article_lp_chunks):
        modality_counts[chunk.modality] = modality_counts.get(chunk.modality, 0) + 1
        chunk_type_counts[chunk.chunk_type] = chunk_type_counts.get(chunk.chunk_type, 0) + 1
        if chunk.chunk_type == "cta":
            cta_positions.append(round(index / max_index, 4))
        if _looks_emphasized(chunk.text):
            emphasis_chunks += 1

    media_count = sum(count for modality, count in modality_counts.items() if modality != "text")
    return {
        "gate_status": "pass" if media_count else "blocked_no_media_text_chunks",
        "chunk_count": len(article_lp_chunks),
        "minimum_chunk_target": 50,
        "minimum_chunk_status": "pass" if len(article_lp_chunks) >= 50 else "needs_more_chunks_or_owner_exception",
        "total_chars": total_chars,
        "chunk_type_counts": chunk_type_counts,
        "modality_counts": modality_counts,
        "media_ratio": round(media_count / len(article_lp_chunks), 4),
        "cta_positions": cta_positions,
        "emphasis_density": round(emphasis_chunks / len(article_lp_chunks), 4),
        "html_css_style_profile": {
            "status": "derived_from_chunks",
            "required_artifacts": ["html_css_style_profile.json", "style_diff_report.json"],
            "track": ["font_scale", "emphasis_patterns", "spacing", "background_blocks", "cta_styles"],
        },
        "tolerances": _style_tolerances(),
    }


def _style_tolerances() -> dict[str, Any]:
    return {
        "section_count_delta": 1,
        "total_chars_ratio_delta": 0.15,
        "image_ratio_delta": 0.15,
        "cta_position_delta": 0.1,
        "emphasis_density_delta": 0.2,
    }


def _sales_atom_sequence(article_lp_chunks: list[Chunk], output_type: str) -> list[dict[str, Any]]:
    if output_type != "article_lp":
        return []
    max_index = max(len(article_lp_chunks) - 1, 1)
    atoms: list[dict[str, Any]] = []
    for index, chunk in enumerate(article_lp_chunks):
        atoms.append(
            {
                "atom_id": f"atom_{index + 1:03d}",
                "chunk_id": chunk.chunk_id,
                "chunk_type": chunk.chunk_type,
                "sales_role": _sales_role(chunk.chunk_type, chunk.modality),
                "emotion_role": _emotion_role(chunk.chunk_type),
                "belief_shift_role": _belief_shift_role(chunk.chunk_type),
                "media_role": _media_role(chunk.modality),
                "modality": chunk.modality,
                "position_ratio": round(index / max_index, 4),
                "text_excerpt": _excerpt_text(chunk.text, 180),
            }
        )
    return atoms


def _image_slot_plan(
    article_lp_chunks: list[Chunk],
    output_type: str,
    owned_asset_recommendations: list[dict[str, Any]],
) -> dict[str, Any]:
    if output_type != "article_lp":
        return {}
    media_chunks = [chunk for chunk in article_lp_chunks if chunk.modality != "text"]
    if media_chunks:
        slots = [
            {
                "slot_id": f"image_slot_{index + 1:02d}",
                "source_chunk_id": chunk.chunk_id,
                "reference_modality": chunk.modality,
                "intended_role": _sales_role(chunk.chunk_type, chunk.modality),
                "copy_role": _excerpt_text(chunk.text, 120),
                "preferred_source": "owned_asset_rag_then_image2",
            }
            for index, chunk in enumerate(media_chunks[:12])
        ]
    else:
        slots = [
            {
                "slot_id": "image_slot_01",
                "source_chunk_id": "",
                "reference_modality": "missing",
                "intended_role": "first_view_or_problem_visual",
                "copy_role": "Create a visual slot after reference media OCR is available.",
                "preferred_source": "blocked_until_reference_media_text",
            }
        ]
    return {
        "gate_status": "ready" if media_chunks else "blocked_no_reference_media",
        "owned_asset_gate": "available" if owned_asset_recommendations and owned_asset_recommendations[0].get("asset_id") else "missing_or_needs_image2",
        "slots": slots,
        "image2_rule": "Use Image2 for missing article LP visuals after owned assets and official assets are checked. Keep each prompt to 10 items or fewer.",
    }


def _concept_proof_plan(
    sales_atom_sequence: list[dict[str, Any]],
    new_cognition_map: dict[str, Any],
    proof_items: list[dict[str, Any]],
    output_type: str,
) -> dict[str, Any]:
    if output_type != "article_lp":
        return {}
    belief_stages = [
        "surface_old_belief",
        "install_new_belief",
        "commit_new_belief",
    ]
    section_plan = []
    for stage in belief_stages:
        atoms = [atom for atom in sales_atom_sequence if atom.get("belief_shift_role") == stage]
        section_plan.append(
            {
                "belief_shift_role": stage,
                "new_cognition_role": _new_cognition_role(stage),
                "reference_constraint_link": [atom["atom_id"] for atom in atoms[:6]],
                "proof_requirement": _proof_requirement(stage),
            }
        )
    return {
        "gate_status": "ready" if new_cognition_map.get("supporting_chunk_ids") and proof_items else "needs_concept_or_proof_evidence",
        "concept_to_prove": new_cognition_map.get("concept_to_prove", {}),
        "section_plan": section_plan,
        "proof_items": proof_items,
        "architect_instruction": "Article Architect must translate the N1-concept hypothesis into reference-constrained sections, not merely replace product names.",
    }


def _what_we_learn(
    n1_concept_hypothesis: dict[str, Any],
    concept_proof_plan: dict[str, Any],
    output_type: str,
) -> dict[str, Any]:
    if output_type != "article_lp":
        return {}
    concept_text = n1_concept_hypothesis.get("concept", {}).get("selected", "the selected concept")
    return {
        "if_win": f"The active N1 accepted the concept that {concept_text}",
        "if_lose": "The selected belief shift, proof order, or active N1 may be wrong; inspect which section lost attention or failed conversion.",
        "if_draw": "The concept may be plausible but under-proven; test stronger proof, clearer visual diagnosis, or a sharper CTA.",
        "primary_test_variable": "N1-concept hypothesis translated through the reference article LP structure.",
        "proof_plan_status": concept_proof_plan.get("gate_status", "unknown"),
    }


def _qa_gates(
    output_type: str,
    missing_information: list[dict[str, Any]],
    media_coverage_report: dict[str, Any],
    reference_constraints: dict[str, Any],
    sales_atom_sequence: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    if output_type != "article_lp":
        return []
    missing_types = {item.get("item_type") for item in missing_information}
    gates = [
        _gate("reference_article_lp", "high", "block" if "reference_article_lp" in missing_types else "pass", "Reference article LP RAG is required."),
        _gate("n1_concept_hypothesis", "high", "block" if "n1_concept_hypothesis" in missing_types or "concept_hypothesis" in missing_types else "pass", "Active N1 and the one concept belief are required before article architecture."),
        _gate("belief_shift", "high", "block" if "belief_shift" in missing_types else "pass", "Current belief and new belief are required."),
        _gate("concept_data_sources", "high", "block" if "concept_data_sources" in missing_types else "pass", "The concept must have supporting evidence ids."),
        _gate("media_text_ocr", "high", "block" if media_coverage_report.get("gate_status") != "pass" else "pass", "Image/GIF/video text must be OCR/transcribed or explicitly no-text."),
        _gate("style_profile", "high", "block" if "reference_style_profile" in missing_types else "pass", "Reference HTML/CSS style profile must exist before implementation."),
        _gate("owned_assets", "medium", "warn" if "owned_assets" in missing_types else "pass", "Owned assets must be checked before Image2 generation."),
        _gate("sales_writer", "high", "pass" if sales_atom_sequence else "block", "Sales Writer needs a sales atom sequence and evidence-backed section plan."),
        _gate("claim_evidence", "high", "block" if "proof" in missing_types else "pass", "Major claims require evidence ids."),
        _gate("text_box_rhythm", "medium", "pending", "QA Inspector must check final HTML before passing text box rhythm."),
        _gate(
            "dpro_cost_policy",
            "high",
            "warn" if "market_creative_score_missing" in missing_types else "pass",
            'DPro cost/cost_difference may only be treated as exposure proxies; unscored DPro-like market sources should be re-ingested with ingest_kind="dpro_mcp_json" before strategy or copy use.'
            if "market_creative_score_missing" in missing_types
            else "DPro cost/cost_difference may only be treated as exposure proxies.",
        ),
    ]
    if reference_constraints.get("minimum_chunk_status") == "needs_more_chunks_or_owner_exception":
        gates.append(_gate("reference_chunk_depth", "medium", "warn", "Reference article has fewer than 50 chunks; record the owner exception or re-chunk deeper."))
    return gates


def _agent_work_order(
    request: MarketingBriefRequest,
    reference_constraints: dict[str, Any],
    sales_atom_sequence: list[dict[str, Any]],
    image_slot_plan: dict[str, Any],
    qa_gates: list[dict[str, Any]],
) -> dict[str, Any]:
    if request.output_type != "article_lp":
        return {}
    blocked = [gate for gate in qa_gates if gate["status"] == "block"]
    gate_artifacts = [
        "work_order.json",
        "rag_gate_report.json",
        "n1_concept_hypothesis.json",
        "concept_hypothesis.md",
        "new_cognition_map.json",
        "what_we_learn.json",
        "reference_constraint.json",
        "html_css_style_profile.json",
        "sales_atom_sequence.json",
        "qa-report.md",
    ]
    production_artifacts = [
        "article_blueprint.json",
        "article-lp-copy.md",
        "claim_evidence_map.json",
        "image2_prompt_pack.json",
        "index.html",
        "final_decision.md",
    ]
    return {
        "orchestrator": "CMO Orchestrator",
        "project_id": request.project_id,
        "product_id": request.product_id,
        "output_type": request.output_type,
        "blocked": bool(blocked),
        "blocking_gates": [gate["gate"] for gate in blocked],
        "artifact_status": "not_generated_until_unblocked" if blocked else "expected_after_qa_pass",
        "required_agents": [
            "CMO Orchestrator",
            "RAG Strategist",
            "N1 / Concept Strategist",
            "Reference Analyst",
            "Market / Demand Strategist",
            "Article Architect",
            "Sales Writer",
            "Visual Director",
            "HTML/CSS Implementer",
            "QA Inspector",
        ],
        "delegation_rule": "CMO owns decisions and handoffs, but delegates copywriting, OCR, image generation, and HTML/CSS implementation.",
        "reference_chunk_count": reference_constraints.get("chunk_count", 0),
        "sales_atom_count": len(sales_atom_sequence),
        "image_slot_count": len(image_slot_plan.get("slots", [])) if image_slot_plan else 0,
        "expected_artifacts": gate_artifacts if blocked else [*gate_artifacts, *production_artifacts],
        "deferred_artifacts": production_artifacts if blocked else [],
    }


def _agent_work_order_with_decision_status(agent_work_order: dict[str, Any], decision_engine: dict[str, Any]) -> dict[str, Any]:
    if not agent_work_order:
        return {}
    status = str(decision_engine.get("status") or "not_run")
    updated = {**agent_work_order, "decision_engine_status": status}
    if status == "blocked_by_qa_gates":
        updated["blocked_reason"] = str(decision_engine.get("reason") or "High-severity article LP QA gates are blocked.")
    return updated


def _has_high_severity_block(qa_gates: list[dict[str, Any]]) -> bool:
    return any(gate.get("status") == "block" and gate.get("severity") == "high" for gate in qa_gates)


def _blocked_decision_engine_for_qa_gates(request: MarketingBriefRequest, qa_gates: list[dict[str, Any]]) -> dict[str, Any]:
    blocking_gates = [
        gate.get("gate", "")
        for gate in qa_gates
        if gate.get("status") == "block" and gate.get("severity") == "high"
    ]
    return {
        "status": "blocked_by_qa_gates",
        "reason": "Decision Engine did not run because high-severity article LP QA gates are blocked.",
        "blocking_gates": [gate for gate in blocking_gates if gate],
        "run_id": request.run_id or "",
        "product_slug": request.product_slug or request.product_id,
        "output_type": request.output_type,
    }


def _gate(gate: str, severity: str, status: str, reason: str) -> dict[str, str]:
    return {"gate": gate, "severity": severity, "status": status, "reason": reason}


def _new_cognition_role(belief_shift_role: str) -> str:
    return {
        "surface_old_belief": "Show the N1 their current belief and the cost of keeping it.",
        "install_new_belief": "Introduce the new cognition and make it feel true.",
        "commit_new_belief": "Prove the new belief and remove the remaining reason not to act.",
    }.get(belief_shift_role, "Support the new cognition.")


def _proof_requirement(belief_shift_role: str) -> str:
    return {
        "surface_old_belief": "Use reference article rhythm plus market/customer evidence to make the current belief visible without blaming the reader.",
        "install_new_belief": "Use product mechanism, authority, comparison, or diagnosis to prove why the new belief is true.",
        "commit_new_belief": "Use proof, offer, risk removal, and CTA evidence to make action feel natural.",
    }.get(belief_shift_role, "Attach evidence before writing.")


def _looks_emphasized(text: str) -> bool:
    lowered = text.lower()
    markers = ("!", "！", "?", "？", "※", "free", "無料", "限定", "重要", "診断", "チェック", "太字", "marker")
    return any(marker in lowered for marker in markers)


def _sales_role(chunk_type: str, modality: str) -> str:
    if modality != "text":
        return "visual_sales_copy"
    role_by_type = {
        "hook": "attention_hook",
        "problem": "problem_definition",
        "empathy": "reader_empathy",
        "fear": "risk_amplification",
        "paradigm_shift": "belief_shift",
        "root_cause": "root_cause_explanation",
        "solution": "solution_bridge",
        "proof": "proof",
        "offer": "offer",
        "risk_removal": "risk_removal",
        "faq": "objection_handling",
        "cta": "conversion",
    }
    return role_by_type.get(chunk_type, "narrative_bridge")


def _emotion_role(chunk_type: str) -> str:
    if chunk_type in {"problem", "fear"}:
        return "tension"
    if chunk_type in {"empathy", "root_cause"}:
        return "relief"
    if chunk_type in {"proof", "solution", "offer", "cta"}:
        return "confidence"
    return "attention"


def _belief_shift_role(chunk_type: str) -> str:
    if chunk_type in {"hook", "problem", "fear"}:
        return "surface_old_belief"
    if chunk_type in {"paradigm_shift", "root_cause", "solution"}:
        return "install_new_belief"
    if chunk_type in {"proof", "offer", "risk_removal", "cta"}:
        return "commit_new_belief"
    return "support_transition"


def _media_role(modality: str) -> str:
    return {
        "image_ocr": "image_text_copy",
        "gif_ocr": "animated_text_copy",
        "video_ocr": "video_frame_copy",
        "video_transcript": "video_spoken_or_caption_copy",
    }.get(modality, "html_text")


def _excerpt_text(text: str, limit: int) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3] + "..."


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


def _learning_summary(insight: Insight, store: SQLiteMetadataStore) -> dict[str, Any]:
    status = learning_insight_evidence_status(insight, store)
    validation_source = learning_insight_validation_source(insight, store)
    summary = {
        **_insight_summary(insight),
        "learning_evidence_status": status,
        "outcome_validation_source": validation_source,
        "owned_outcome_validated": status == OWNED_OUTCOME_VALIDATED and validation_source in VALIDATED_OUTCOME_SOURCES,
    }
    if learning_record_id := learning_insight_record_id(insight):
        summary["learning_record_id"] = learning_record_id
    return summary


def _hypothesis_summary(hypothesis: Hypothesis) -> dict[str, Any]:
    return {
        "hypothesis_id": hypothesis.hypothesis_id,
        "hypothesis_type": hypothesis.hypothesis_type,
        "hypothesis_text": hypothesis.hypothesis_text,
        "status": hypothesis.status,
        "supporting_chunk_ids": hypothesis.supporting_chunk_ids,
        "supporting_insight_ids": hypothesis.supporting_insight_ids,
        "contradicting_chunk_ids": hypothesis.contradicting_chunk_ids,
        "related_creative_outcome_ids": hypothesis.related_creative_outcome_ids,
        "assumptions": hypothesis.assumptions,
        "confidence": hypothesis.confidence,
    }


def _avoidance_rules_from_losing_learnings(learnings: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rules = []
    for learning in learnings:
        rules.append(
            {
                "insight_id": learning["insight_id"],
                "insight_type": "avoidance_rule",
                "insight_text": f"Avoid uncritical reuse of losing learning: {learning['insight_text']}",
                "supporting_chunk_ids": learning["supporting_chunk_ids"],
                "supporting_insight_ids": learning["supporting_insight_ids"],
                "related_hypothesis_ids": learning["related_hypothesis_ids"],
                "related_creative_outcome_ids": learning["related_creative_outcome_ids"],
                "related_reflection_ids": learning["related_reflection_ids"],
                "assumptions": learning["assumptions"],
                "confidence": learning["confidence"],
            }
        )
    return rules


def _brief_evidence(
    field_values: list[dict[str, Any]],
    proof_items: list[dict[str, Any]],
    winning_learnings: list[dict[str, Any]],
    losing_learnings: list[dict[str, Any]],
    avoidance_rules: list[dict[str, Any]],
    hypotheses: list[Hypothesis],
    store: SQLiteMetadataStore,
) -> list[dict[str, Any]]:
    chunk_ids: set[str] = set()
    for item in [*field_values, *proof_items, *winning_learnings, *losing_learnings, *avoidance_rules]:
        chunk_ids.update(item.get("supporting_chunk_ids", []))
    for hypothesis in hypotheses:
        chunk_ids.update(hypothesis.supporting_chunk_ids)
        chunk_ids.update(hypothesis.contradicting_chunk_ids)

    evidence = []
    for chunk_id in sorted(chunk_ids):
        chunk = store.chunks.get(chunk_id)
        if isinstance(chunk, Chunk):
            evidence.append(chunk_evidence(chunk, store))
    return evidence


def _dedupe_evidence(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple[str, str]] = set()
    deduped = []
    for item in items:
        key = (str(item.get("target_type", "")), str(item.get("target_id") or item.get("chunk_id") or item.get("source_id") or item))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(item)
    return deduped


def _brief_confidence(
    field_values: list[dict[str, Any]],
    proof_items: list[dict[str, Any]],
    missing_information: list[dict[str, Any]],
    rejected_or_weakened: list[dict[str, Any]],
) -> float:
    confidences = [
        float(item["confidence"])
        for item in [*field_values, *proof_items]
        if item.get("confidence") is not None
    ]
    if not confidences:
        return 0.0
    confidence = sum(confidences) / len(confidences)
    high_missing = sum(1 for item in missing_information if item.get("severity") == "high")
    confidence -= min(0.35, 0.04 * len(missing_information) + 0.04 * high_missing)
    confidence -= min(0.2, 0.05 * len(rejected_or_weakened))
    return round(max(0.0, min(1.0, confidence)), 4)
