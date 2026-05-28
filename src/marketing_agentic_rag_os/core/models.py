"""Typed records for the local core metadata store."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from marketing_agentic_rag_os.core.timestamps import utc_now


@dataclass(slots=True)
class Source:
    source_id: str = ""
    project_id: str = ""
    product_id: str = ""
    source_type: str = ""
    ownership: str = ""
    locator: str = ""
    raw_path: str = ""
    content_hash: str = ""
    evidence_metadata: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class Chunk:
    chunk_id: str = ""
    source_id: str = ""
    project_id: str = ""
    product_id: str = ""
    domain: str = ""
    modality: str = "text"
    chunk_type: str = ""
    text: str = ""
    score: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    evidence_metadata: dict[str, Any] = field(default_factory=dict)
    evidence_refs: dict[str, Any] = field(default_factory=dict)
    embedding: list[float] | None = None
    embedding_provider: str = ""
    embedding_model: str = ""
    embedding_dim: int | None = None
    schema_version: str = "1"
    content_hash: str = ""
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class Insight:
    insight_id: str = ""
    project_id: str = ""
    product_id: str = ""
    insight_type: str = ""
    insight_text: str = ""
    supporting_chunk_ids: list[str] = field(default_factory=list)
    supporting_insight_ids: list[str] = field(default_factory=list)
    contradicting_chunk_ids: list[str] = field(default_factory=list)
    related_hypothesis_ids: list[str] = field(default_factory=list)
    related_creative_outcome_ids: list[str] = field(default_factory=list)
    related_reflection_ids: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    owner_questions: list[str] = field(default_factory=list)
    next_actions: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    confidence: float | None = None
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class Asset:
    asset_id: str = ""
    project_id: str = ""
    product_id: str = ""
    source_id: str = ""
    asset_type: str = ""
    file_path: str = ""
    usage_hint: str = ""
    reuse_permission: str = ""
    best_for: list[str] = field(default_factory=list)
    related_creative_outcome_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class Hypothesis:
    hypothesis_id: str = ""
    project_id: str = ""
    product_id: str = ""
    hypothesis_type: str = ""
    hypothesis_text: str = ""
    status: str = "draft"
    supporting_chunk_ids: list[str] = field(default_factory=list)
    supporting_insight_ids: list[str] = field(default_factory=list)
    contradicting_chunk_ids: list[str] = field(default_factory=list)
    related_creative_outcome_ids: list[str] = field(default_factory=list)
    self_refine_run_ids: list[str] = field(default_factory=list)
    reflection_ids: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    confidence: float | None = None
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class SelfRefineRun:
    self_refine_run_id: str = ""
    project_id: str = ""
    product_id: str = ""
    hypothesis_id: str = ""
    status: str = "draft"
    draft: str = ""
    evaluation: dict[str, Any] = field(default_factory=dict)
    critique: str = ""
    refinement: str = ""
    final_output: str = ""
    related_hypothesis_ids: list[str] = field(default_factory=list)
    supporting_chunk_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class Reflection:
    reflection_id: str = ""
    project_id: str = ""
    product_id: str = ""
    reflection_text: str = ""
    related_hypothesis_ids: list[str] = field(default_factory=list)
    related_creative_outcome_ids: list[str] = field(default_factory=list)
    supporting_chunk_ids: list[str] = field(default_factory=list)
    supporting_insight_ids: list[str] = field(default_factory=list)
    learning_insight_ids: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class CreativeOutcome:
    creative_outcome_id: str = ""
    project_id: str = ""
    product_id: str = ""
    hypothesis_ids: list[str] = field(default_factory=list)
    output_type: str = ""
    outcome_text: str = ""
    status: str = "recorded"
    metrics: dict[str, Any] = field(default_factory=dict)
    supporting_chunk_ids: list[str] = field(default_factory=list)
    supporting_insight_ids: list[str] = field(default_factory=list)
    self_refine_run_ids: list[str] = field(default_factory=list)
    reflection_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class DemandHypothesis:
    demand_hypothesis_id: str = ""
    project_id: str = ""
    product_id: str = ""
    run_id: str = ""
    demand_cluster_id: str = ""
    demand_text: str = ""
    status: str = "candidate"
    score: dict[str, Any] = field(default_factory=dict)
    evidence_triangle: dict[str, Any] = field(default_factory=dict)
    source_chunk_ids: list[str] = field(default_factory=list)
    source_insight_ids: list[str] = field(default_factory=list)
    n1_voice_ids: list[str] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class N1Voice:
    n1_voice_id: str = ""
    project_id: str = ""
    product_id: str = ""
    run_id: str = ""
    demand_hypothesis_id: str = ""
    demand_cluster_id: str = ""
    voice: str = ""
    role: str = "challenger"
    situation: str = ""
    trigger: str = ""
    anxiety: str = ""
    current_alternative: list[str] = field(default_factory=list)
    desired_outcome: str = ""
    fv_copy: str = ""
    hero_image_prompt: str = ""
    cta: str = ""
    expected_emotion: str = ""
    evidence_ids: list[str] = field(default_factory=list)
    score: dict[str, Any] = field(default_factory=dict)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class Experiment:
    experiment_id: str = ""
    project_id: str = ""
    product_id: str = ""
    run_id: str = ""
    voice_id: str = ""
    demand_cluster_id: str = ""
    output_type: str = ""
    fv_copy: str = ""
    hero_image_prompt: str = ""
    cta: str = ""
    expected_emotion: str = ""
    tracking_ids: dict[str, Any] = field(default_factory=dict)
    evidence_ids: list[str] = field(default_factory=list)
    status: str = "planned"
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class LearningRecord:
    learning_record_id: str = ""
    project_id: str = ""
    product_id: str = ""
    run_id: str = ""
    scope: str = "product"
    learning_type: str = ""
    text: str = ""
    source_event_ids: list[str] = field(default_factory=list)
    related_voice_ids: list[str] = field(default_factory=list)
    related_experiment_ids: list[str] = field(default_factory=list)
    evidence_ids: list[str] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)
    status: str = "recorded"
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class AggregateVectorRef:
    aggregate_vector_ref_id: str = ""
    project_id: str = ""
    product_id: str = ""
    run_id: str = ""
    demand_cluster_id: str = ""
    vector_role: str = ""
    record_type: str = ""
    record_id: str = ""
    source_type: str = ""
    vector_id: str = ""
    source_record_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class AgentRun:
    agent_run_id: str = ""
    project_id: str = ""
    product_id: str = ""
    agent_name: str = ""
    task: str = ""
    status: str = "started"
    tool_call_log_ids: list[str] = field(default_factory=list)
    retrieval_log_ids: list[str] = field(default_factory=list)
    generation_log_ids: list[str] = field(default_factory=list)
    evaluation_log_ids: list[str] = field(default_factory=list)
    owner_feedback_log_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
    updated_at: str = ""


@dataclass(slots=True)
class ToolCallLog:
    tool_call_log_id: str = ""
    project_id: str = ""
    product_id: str = ""
    agent_run_id: str = ""
    tool_name: str = ""
    request_json: dict[str, Any] = field(default_factory=dict)
    response_json: dict[str, Any] = field(default_factory=dict)
    status: str = "recorded"
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class RetrievalLog:
    retrieval_log_id: str = ""
    project_id: str = ""
    product_id: str = ""
    agent_run_id: str = ""
    decision_id: str = ""
    query: str = ""
    top_k: int = 0
    retrieved_chunk_ids: list[str] = field(default_factory=list)
    retrieved_insight_ids: list[str] = field(default_factory=list)
    scores: list[float] = field(default_factory=list)
    selected_evidence_ids: list[str] = field(default_factory=list)
    rejected_evidence_ids: list[str] = field(default_factory=list)
    reason: str = ""
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class GenerationLog:
    generation_log_id: str = ""
    project_id: str = ""
    product_id: str = ""
    agent_run_id: str = ""
    prompt: str = ""
    output: str = ""
    related_hypothesis_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class EvaluationLog:
    evaluation_log_id: str = ""
    project_id: str = ""
    product_id: str = ""
    agent_run_id: str = ""
    evaluation_type: str = ""
    scores: dict[str, Any] = field(default_factory=dict)
    critique: str = ""
    created_at: str = field(default_factory=utc_now)


@dataclass(slots=True)
class OwnerFeedbackLog:
    owner_feedback_log_id: str = ""
    project_id: str = ""
    product_id: str = ""
    agent_run_id: str = ""
    feedback_text: str = ""
    related_hypothesis_ids: list[str] = field(default_factory=list)
    related_creative_outcome_ids: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=utc_now)
