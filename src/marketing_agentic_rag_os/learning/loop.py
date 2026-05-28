"""Deterministic Learning Loop Layer operations."""

from __future__ import annotations

import time
import csv
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.hashes import content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import (
    CreativeOutcome,
    EvaluationLog,
    GenerationLog,
    Hypothesis,
    Insight,
    LearningRecord,
    Reflection,
    SelfRefineRun,
)
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.timestamps import utc_now
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider
from marketing_agentic_rag_os.rag.outcome_policy import (
    OWNED_OUTCOME_VALIDATED,
    evidence_profile_for_ids,
    learning_evidence_status,
    outcome_has_owned_signal,
    outcome_validation_source,
)
from marketing_agentic_rag_os.rag.brief import MarketingBriefRequest, MarketingBriefResponse, get_marketing_brief


WINNING_LABELS = {"winning", "won", "success", "improved", "validated"}
LOSING_LABELS = {"losing", "lost", "failed", "weak", "underperformed"}


@dataclass(frozen=True)
class LearningLoopResult:
    hypothesis: dict[str, Any]
    self_refine_run: dict[str, Any]
    creative_outcome: dict[str, Any]
    reflection: dict[str, Any]
    learning_insight: dict[str, Any]
    next_brief: MarketingBriefResponse


def import_ad_results_csv(
    *,
    project_id: str,
    product_id: str,
    path: str | Path,
    run_id: str = "",
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> list[dict[str, Any]]:
    return import_result_events_csv(
        project_id=project_id,
        product_id=product_id,
        path=path,
        run_id=run_id,
        event_kind="ad-results",
        config=config,
        store=store,
    )


def import_lp_events_csv(
    *,
    project_id: str,
    product_id: str,
    path: str | Path,
    run_id: str = "",
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> list[dict[str, Any]]:
    return import_result_events_csv(
        project_id=project_id,
        product_id=product_id,
        path=path,
        run_id=run_id,
        event_kind="lp-events",
        config=config,
        store=store,
    )


def import_result_events_csv(
    *,
    project_id: str,
    product_id: str,
    path: str | Path,
    run_id: str = "",
    event_kind: str = "ad-results",
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> list[dict[str, Any]]:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)
    try:
        records: list[dict[str, Any]] = []
        with Path(path).open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                experiment_id = row.get("experiment_id", "")
                experiment = metadata_store.experiments.get(experiment_id) if experiment_id else None
                raw_evidence_ids = _event_evidence_ids(row, experiment)
                evidence_profile = evidence_profile_for_ids(metadata_store, raw_evidence_ids)
                evidence_ids = evidence_profile.existing_chunk_ids
                learning_type = _learning_type_from_event_row(row)
                metrics = {key: value for key, value in row.items() if key not in {"event_id", "run_id", "voice_id", "experiment_id", "learning_type", "scope"}}
                validation_source = outcome_validation_source(
                    metrics,
                    profile=evidence_profile,
                    has_experiment=experiment is not None,
                    allow_metric_without_experiment=False,
                )
                evidence_status = learning_evidence_status(metrics, evidence_profile, validation_source=validation_source)
                status = "recorded" if evidence_ids else "quarantined"
                if learning_type in {"winning", "losing"} and evidence_status != OWNED_OUTCOME_VALIDATED:
                    status = "quarantined"
                metrics = {
                    **metrics,
                    "learning_evidence_status": evidence_status,
                    "owned_outcome_validated": evidence_status == OWNED_OUTCOME_VALIDATED,
                    "outcome_validation_source": validation_source,
                }
                text = _learning_text_from_event_row(row, learning_type, event_kind)
                record = LearningRecord(
                    learning_record_id=stable_id("lrn", project_id, product_id, run_id, event_kind, row.get("event_id", ""), experiment_id, learning_type, text),
                    project_id=project_id,
                    product_id=product_id,
                    run_id=run_id or row.get("run_id", ""),
                    scope=row.get("scope") or "product",
                    learning_type=learning_type,
                    text=text,
                    source_event_ids=[row.get("event_id") or stable_id("evt", event_kind, row)],
                    related_voice_ids=[row.get("voice_id") or (experiment.voice_id if experiment else "")],
                    related_experiment_ids=[experiment_id] if experiment_id else [],
                    evidence_ids=evidence_ids,
                    metrics=metrics,
                    status=status,
                )
                record = _upsert(metadata_store.learning_records, record, "learning_record_id")
                if status == "recorded" and evidence_ids:
                    insight_metadata = {
                        "learning_record_id": record.learning_record_id,
                        "learning_evidence_status": evidence_status,
                        "outcome_validation_source": validation_source,
                        "owned_outcome_validated": evidence_status == OWNED_OUTCOME_VALIDATED,
                    }
                    insight = Insight(
                        insight_id=stable_id("ins", project_id, product_id, record.learning_record_id, learning_type),
                        project_id=project_id,
                        product_id=product_id,
                        insight_type=f"{learning_type}_learning" if not learning_type.endswith("_learning") else learning_type,
                        insight_text=text,
                        supporting_chunk_ids=evidence_ids,
                        related_creative_outcome_ids=[],
                        assumptions=[],
                        confidence=0.78 if learning_type == "winning" else 0.68,
                        next_actions=["Use this learning in the next Marketing Decision Engine run."],
                        metadata=insight_metadata,
                    )
                    _upsert(metadata_store.insights, insight, "insight_id")
                    vectors.upsert_marketing_vector(
                        vector_id=stable_id("vec", project_id, product_id, record.run_id, "learning", record.learning_record_id),
                        record_type="learning",
                        record_id=record.learning_record_id,
                        project_id=project_id,
                        product_id=product_id,
                        run_id=record.run_id,
                        vector_role=f"{learning_type}_learning",
                        text=text,
                        vector=provider.embed_text(text),
                        embedding_provider=provider.provider_name,
                        embedding_model=provider.model_name,
                        embedding_dim=provider.dimension,
                        schema_version=provider.schema_version,
                        content_hash=content_hash(text),
                        created_at=utc_now(),
                    )
                records.append(asdict(record))
        return records
    finally:
        if close_store:
            metadata_store.close()


def create_hypothesis(
    *,
    project_id: str,
    product_id: str,
    hypothesis_type: str,
    hypothesis_text: str,
    status: str = "draft",
    supporting_chunk_ids: list[str] | None = None,
    supporting_insight_ids: list[str] | None = None,
    contradicting_chunk_ids: list[str] | None = None,
    assumptions: list[str] | None = None,
    confidence: float | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> Hypothesis:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        support_chunks = supporting_chunk_ids or []
        support_insights = supporting_insight_ids or []
        assumption_list = assumptions or []
        _require_evidence_or_assumption("hypothesis", support_chunks, support_insights, assumption_list)
        _validate_references(metadata_store, support_chunks, support_insights)
        return metadata_store.hypotheses.create(
            Hypothesis(
                hypothesis_id=_runtime_id("hyp", project_id, product_id, hypothesis_type, hypothesis_text),
                project_id=project_id,
                product_id=product_id,
                hypothesis_type=hypothesis_type,
                hypothesis_text=hypothesis_text,
                status=status,
                supporting_chunk_ids=support_chunks,
                supporting_insight_ids=support_insights,
                contradicting_chunk_ids=contradicting_chunk_ids or [],
                assumptions=assumption_list,
                confidence=confidence,
            )
        )
    finally:
        if close_store:
            metadata_store.close()


def update_hypothesis_status(
    hypothesis_id: str,
    status: str,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> Hypothesis:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        return metadata_store.hypotheses.update_status(hypothesis_id, status)
    finally:
        if close_store:
            metadata_store.close()


def run_self_refine(
    *,
    project_id: str,
    product_id: str,
    hypothesis_id: str,
    draft: str,
    supporting_chunk_ids: list[str] | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> SelfRefineRun:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        hypothesis = metadata_store.hypotheses.get(hypothesis_id)
        if hypothesis is None:
            raise KeyError(f"hypothesis not found: {hypothesis_id}")
        support_chunks = supporting_chunk_ids or hypothesis.supporting_chunk_ids
        evaluation = _evaluate_draft(draft, support_chunks, hypothesis)
        critique = _critique_from_evaluation(evaluation)
        refinement = _refinement_from_critique(critique, hypothesis)
        final_output = _final_output(draft, refinement)
        run = metadata_store.self_refine_runs.create(
            SelfRefineRun(
                self_refine_run_id=_runtime_id("srr", project_id, product_id, hypothesis_id, draft),
                project_id=project_id,
                product_id=product_id,
                hypothesis_id=hypothesis_id,
                status="completed",
                draft=draft,
                evaluation=evaluation,
                critique=critique,
                refinement=refinement,
                final_output=final_output,
                related_hypothesis_ids=[hypothesis_id],
                supporting_chunk_ids=support_chunks,
            )
        )
        metadata_store.hypotheses.update(
            replace(
                hypothesis,
                self_refine_run_ids=_append_unique(hypothesis.self_refine_run_ids, [run.self_refine_run_id]),
            )
        )
        _log_generation_and_evaluation(metadata_store, run, hypothesis)
        return run
    finally:
        if close_store:
            metadata_store.close()


def record_creative_outcome(
    *,
    project_id: str,
    product_id: str,
    hypothesis_ids: list[str],
    output_type: str,
    outcome_text: str,
    metrics: dict[str, Any] | None = None,
    status: str = "recorded",
    supporting_chunk_ids: list[str] | None = None,
    supporting_insight_ids: list[str] | None = None,
    self_refine_run_ids: list[str] | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> CreativeOutcome:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        hypotheses = [_get_required_hypothesis(metadata_store, hypothesis_id) for hypothesis_id in hypothesis_ids]
        support_chunks = supporting_chunk_ids or sorted({chunk_id for hypothesis in hypotheses for chunk_id in hypothesis.supporting_chunk_ids})
        support_insights = supporting_insight_ids or sorted({insight_id for hypothesis in hypotheses for insight_id in hypothesis.supporting_insight_ids})
        outcome = metadata_store.creative_outcomes.create(
            CreativeOutcome(
                creative_outcome_id=_runtime_id("out", project_id, product_id, output_type, outcome_text),
                project_id=project_id,
                product_id=product_id,
                hypothesis_ids=hypothesis_ids,
                output_type=output_type,
                outcome_text=outcome_text,
                status=status,
                metrics=metrics or {},
                supporting_chunk_ids=support_chunks,
                supporting_insight_ids=support_insights,
                self_refine_run_ids=self_refine_run_ids or [],
            )
        )
        for hypothesis in hypotheses:
            metadata_store.hypotheses.update(
                replace(
                    hypothesis,
                    related_creative_outcome_ids=_append_unique(hypothesis.related_creative_outcome_ids, [outcome.creative_outcome_id]),
                )
            )
        return outcome
    finally:
        if close_store:
            metadata_store.close()


def create_reflection_from_outcome(
    creative_outcome_id: str,
    *,
    reflection_text: str | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> Reflection:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        outcome = metadata_store.creative_outcomes.get(creative_outcome_id)
        if outcome is None:
            raise KeyError(f"creative outcome not found: {creative_outcome_id}")
        text = reflection_text or _reflection_text(outcome)
        assumptions = [] if outcome.supporting_chunk_ids or outcome.supporting_insight_ids else ["Reflection is based on recorded outcome text and metrics without chunk evidence."]
        reflection = metadata_store.reflections.create(
            Reflection(
                reflection_id=_runtime_id("ref", outcome.project_id, outcome.product_id, creative_outcome_id, text),
                project_id=outcome.project_id,
                product_id=outcome.product_id,
                reflection_text=text,
                related_hypothesis_ids=outcome.hypothesis_ids,
                related_creative_outcome_ids=[outcome.creative_outcome_id],
                supporting_chunk_ids=outcome.supporting_chunk_ids,
                supporting_insight_ids=outcome.supporting_insight_ids,
                assumptions=assumptions,
            )
        )
        metadata_store.creative_outcomes.update(
            replace(outcome, reflection_ids=_append_unique(outcome.reflection_ids, [reflection.reflection_id]))
        )
        for hypothesis_id in outcome.hypothesis_ids:
            hypothesis = metadata_store.hypotheses.get(hypothesis_id)
            if hypothesis is not None:
                metadata_store.hypotheses.update(
                    replace(hypothesis, reflection_ids=_append_unique(hypothesis.reflection_ids, [reflection.reflection_id]))
                )
        return reflection
    finally:
        if close_store:
            metadata_store.close()


def reflection_to_learning_insight(
    reflection_id: str,
    *,
    learning_type: str | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> Insight:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        reflection = metadata_store.reflections.get(reflection_id)
        if reflection is None:
            raise KeyError(f"reflection not found: {reflection_id}")
        outcome = _first_related_outcome(metadata_store, reflection)
        insight_type = learning_type or _learning_type_from_outcome(outcome)
        _require_evidence_or_assumption(
            "learning insight",
            reflection.supporting_chunk_ids,
            reflection.supporting_insight_ids,
            reflection.assumptions,
        )
        learning = metadata_store.insights.create(
            Insight(
                insight_id=_runtime_id("ins", reflection.project_id, reflection.product_id, reflection.reflection_id, insight_type),
                project_id=reflection.project_id,
                product_id=reflection.product_id,
                insight_type=insight_type,
                insight_text=_learning_text(reflection, outcome),
                supporting_chunk_ids=reflection.supporting_chunk_ids,
                supporting_insight_ids=reflection.supporting_insight_ids,
                related_hypothesis_ids=reflection.related_hypothesis_ids,
                related_creative_outcome_ids=reflection.related_creative_outcome_ids,
                related_reflection_ids=[reflection.reflection_id],
                assumptions=reflection.assumptions,
                confidence=_learning_confidence(outcome),
                next_actions=["Use this learning when generating the next marketing brief."],
            )
        )
        metadata_store.reflections.update(
            replace(reflection, learning_insight_ids=_append_unique(reflection.learning_insight_ids, [learning.insight_id]))
        )
        return learning
    finally:
        if close_store:
            metadata_store.close()


def execute_learning_loop(
    *,
    project_id: str,
    product_id: str,
    output_type: str = "lp",
    draft: str | None = None,
    outcome_metrics: dict[str, Any] | None = None,
    outcome_status: str = "recorded",
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> LearningLoopResult:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        brief = get_marketing_brief(
            MarketingBriefRequest(project_id=project_id, product_id=product_id, output_type=output_type),
            config=runtime_config,
            store=metadata_store,
            log_tool_call=False,
        )
        support_chunks = sorted(
            {
                *brief.new_belief.get("supporting_chunk_ids", []),
                *brief.ad_concept.get("supporting_chunk_ids", []),
                *brief.copy_direction.get("supporting_chunk_ids", []),
            }
        )
        support_insights = sorted(
            {
                insight_id
                for field in (brief.new_belief, brief.ad_concept, brief.copy_direction)
                if (insight_id := field.get("insight_id"))
            }
        )
        assumptions = [] if support_chunks or support_insights else ["Loop hypothesis is derived from a brief with insufficient direct evidence."]
        hypothesis = create_hypothesis(
            project_id=project_id,
            product_id=product_id,
            hypothesis_type="creative_brief",
            hypothesis_text=f"Creative hypothesis: {brief.new_belief['text']}",
            supporting_chunk_ids=support_chunks,
            supporting_insight_ids=support_insights,
            assumptions=assumptions,
            confidence=brief.new_belief.get("confidence"),
            store=metadata_store,
        )
        self_refine_run = run_self_refine(
            project_id=project_id,
            product_id=product_id,
            hypothesis_id=hypothesis.hypothesis_id,
            draft=draft or brief.copy_direction["text"],
            supporting_chunk_ids=support_chunks,
            store=metadata_store,
        )
        outcome = record_creative_outcome(
            project_id=project_id,
            product_id=product_id,
            hypothesis_ids=[hypothesis.hypothesis_id],
            output_type=output_type,
            outcome_text=self_refine_run.final_output,
            metrics=outcome_metrics or {"outcome_label": outcome_status, "simulated_eval": True},
            status=outcome_status,
            supporting_chunk_ids=support_chunks,
            supporting_insight_ids=support_insights,
            self_refine_run_ids=[self_refine_run.self_refine_run_id],
            store=metadata_store,
        )
        updated_status = _hypothesis_status_from_outcome(outcome)
        hypothesis = update_hypothesis_status(hypothesis.hypothesis_id, updated_status, store=metadata_store)
        reflection = create_reflection_from_outcome(outcome.creative_outcome_id, store=metadata_store)
        learning = reflection_to_learning_insight(reflection.reflection_id, store=metadata_store)
        next_brief = get_marketing_brief(
            MarketingBriefRequest(project_id=project_id, product_id=product_id, output_type=output_type),
            config=runtime_config,
            store=metadata_store,
            log_tool_call=False,
        )
        return LearningLoopResult(
            hypothesis=asdict(hypothesis),
            self_refine_run=asdict(self_refine_run),
            creative_outcome=asdict(outcome),
            reflection=asdict(reflection),
            learning_insight=asdict(learning),
            next_brief=next_brief,
        )
    finally:
        if close_store:
            metadata_store.close()


def _require_evidence_or_assumption(
    record_name: str,
    supporting_chunk_ids: list[str],
    supporting_insight_ids: list[str],
    assumptions: list[str],
) -> None:
    if not supporting_chunk_ids and not supporting_insight_ids and not assumptions:
        raise ValueError(f"{record_name} requires supporting evidence or explicit assumptions")


def _validate_references(store: SQLiteMetadataStore, chunk_ids: list[str], insight_ids: list[str]) -> None:
    for chunk_id in chunk_ids:
        if store.chunks.get(chunk_id) is None:
            raise KeyError(f"supporting chunk not found: {chunk_id}")
    for insight_id in insight_ids:
        if store.insights.get(insight_id) is None:
            raise KeyError(f"supporting insight not found: {insight_id}")


def _get_required_hypothesis(store: SQLiteMetadataStore, hypothesis_id: str) -> Hypothesis:
    hypothesis = store.hypotheses.get(hypothesis_id)
    if hypothesis is None:
        raise KeyError(f"hypothesis not found: {hypothesis_id}")
    return hypothesis


def _evaluate_draft(draft: str, supporting_chunk_ids: list[str], hypothesis: Hypothesis) -> dict[str, Any]:
    evidence_score = 1.0 if supporting_chunk_ids or hypothesis.supporting_insight_ids else 0.3
    clarity_score = 0.8 if len(draft.split()) >= 8 else 0.45
    risk_flags = []
    if hypothesis.status.lower() in {"rejected", "weakened"}:
        risk_flags.append("hypothesis_status_requires_review")
    if not supporting_chunk_ids and not hypothesis.supporting_insight_ids:
        risk_flags.append("insufficient_evidence")
    return {
        "evidence_score": evidence_score,
        "clarity_score": clarity_score,
        "risk_flags": risk_flags,
        "overall_score": round((evidence_score + clarity_score) / 2, 4),
    }


def _critique_from_evaluation(evaluation: dict[str, Any]) -> str:
    critiques = []
    if evaluation["evidence_score"] < 0.8:
        critiques.append("Add explicit evidence before reuse.")
    if evaluation["clarity_score"] < 0.7:
        critiques.append("Make the creative direction more concrete.")
    if evaluation["risk_flags"]:
        critiques.append("Resolve risk flags before launch.")
    return " ".join(critiques) or "Draft is usable with evidence-backed framing."


def _refinement_from_critique(critique: str, hypothesis: Hypothesis) -> str:
    return f"Refine by tying the output directly to the hypothesis: {hypothesis.hypothesis_text}. Critique: {critique}"


def _final_output(draft: str, refinement: str) -> str:
    return f"{draft}\n\n{refinement}"


def _log_generation_and_evaluation(store: SQLiteMetadataStore, run: SelfRefineRun, hypothesis: Hypothesis) -> None:
    store.generation_logs.create(
        GenerationLog(
            generation_log_id=_runtime_id("gnl", run.project_id, run.product_id, run.self_refine_run_id, "final"),
            project_id=run.project_id,
            product_id=run.product_id,
            prompt=run.draft,
            output=run.final_output,
            related_hypothesis_ids=[hypothesis.hypothesis_id],
        )
    )
    store.evaluation_logs.create(
        EvaluationLog(
            evaluation_log_id=_runtime_id("evl", run.project_id, run.product_id, run.self_refine_run_id, "evaluation"),
            project_id=run.project_id,
            product_id=run.product_id,
            evaluation_type="self_refine",
            scores=run.evaluation,
            critique=run.critique,
        )
    )


def _reflection_text(outcome: CreativeOutcome) -> str:
    label = _outcome_label(outcome)
    return (
        f"Reflection: creative outcome {outcome.creative_outcome_id} was {label}. "
        f"Observed output: {outcome.outcome_text}"
    )


def _first_related_outcome(store: SQLiteMetadataStore, reflection: Reflection) -> CreativeOutcome | None:
    if not reflection.related_creative_outcome_ids:
        return None
    return store.creative_outcomes.get(reflection.related_creative_outcome_ids[0])


def _learning_type_from_outcome(outcome: CreativeOutcome | None) -> str:
    if outcome is None:
        return "learning"
    if not outcome_has_owned_signal(outcome):
        return "learning"
    label = _outcome_label(outcome)
    if label in WINNING_LABELS:
        return "winning_learning"
    if label in LOSING_LABELS:
        return "losing_learning"
    return "learning"


def _learning_text(reflection: Reflection, outcome: CreativeOutcome | None) -> str:
    label = _outcome_label(outcome) if outcome is not None else "unknown"
    return f"Learning from {label} outcome: {reflection.reflection_text}"


def _learning_confidence(outcome: CreativeOutcome | None) -> float:
    if outcome is None:
        return 0.45
    if outcome_has_owned_signal(outcome) and (outcome.supporting_chunk_ids or outcome.supporting_insight_ids):
        return 0.75
    return 0.5


def _outcome_label(outcome: CreativeOutcome | None) -> str:
    if outcome is None:
        return "unknown"
    for key in ("outcome_label", "result", "status"):
        value = outcome.metrics.get(key)
        if isinstance(value, str) and value:
            return value.lower()
    return outcome.status.lower()


def _hypothesis_status_from_outcome(outcome: CreativeOutcome) -> str:
    if not outcome_has_owned_signal(outcome):
        return "tested"
    label = _outcome_label(outcome)
    if label in WINNING_LABELS:
        return "supported"
    if label in LOSING_LABELS:
        return "weakened"
    return "tested"


def _append_unique(existing: list[str], additions: list[str]) -> list[str]:
    values = list(existing)
    for item in additions:
        if item not in values:
            values.append(item)
    return values


def _runtime_id(prefix: str, *parts: object) -> str:
    return stable_id(prefix, *parts, time.time_ns())


def _event_evidence_ids(row: dict[str, str], experiment: Any | None) -> list[str]:
    if row.get("evidence_ids"):
        return [item for item in row["evidence_ids"].split("|") if item]
    if experiment is not None:
        return experiment.evidence_ids
    return []


def _learning_type_from_event_row(row: dict[str, str]) -> str:
    raw = (row.get("learning_type") or row.get("outcome_status") or row.get("status") or row.get("result") or "").lower()
    if raw in WINNING_LABELS or "win" in raw:
        return "winning"
    if raw in LOSING_LABELS or "loss" in raw or "lose" in raw:
        return "losing"
    if "reject" in raw:
        return "rejected"
    if "weaken" in raw:
        return "weakened"
    return "learning"


def _learning_text_from_event_row(row: dict[str, str], learning_type: str, event_kind: str) -> str:
    voice = row.get("n1_voice") or row.get("voice") or row.get("voice_id") or "unknown voice"
    pattern = row.get("creative_pattern") or row.get("fv_copy") or row.get("asset_id") or "creative pattern"
    metric = row.get("primary_metric") or row.get("ctr") or row.get("cvr") or row.get("conversion_rate") or ""
    return f"{learning_type.title()} learning from {event_kind}: {pattern} for {voice}. Metric signal: {metric}".strip()


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")


def _upsert(repository: Any, record: Any, id_field: str) -> Any:
    record_id = getattr(record, id_field)
    existing = repository.get(record_id) if record_id else None
    if existing is None:
        return repository.create(record)
    return repository.update(record)
