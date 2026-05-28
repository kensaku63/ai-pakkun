"""Outcome and learning evidence guards shared across RAG surfaces."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from marketing_agentic_rag_os.core.models import Chunk, CreativeOutcome, Insight, LearningRecord
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.market_scoring import is_unscored_dpro_like_market_chunk


OWNED_OUTCOME_VALIDATED = "owned_outcome_validated"
SIMULATED_OR_UNVERIFIED = "simulated_or_unverified"
EXTERNAL_MARKET_OBSERVATION_ONLY = "external_market_observation_only"
MISSING_OR_UNRESOLVED = "missing_or_unresolved"
EXPLICIT_OWNER_FLAG = "explicit_owner_flag"
EXPERIMENT_METRIC = "experiment_metric"
UNVERIFIED = "unverified"

VALIDATED_OUTCOME_SOURCES = {EXPLICIT_OWNER_FLAG, EXPERIMENT_METRIC}

OUTCOME_METRIC_KEYS = {
    "ctr",
    "ctr_delta",
    "ctr_rate",
    "cvr",
    "cvr_delta",
    "conversion_rate",
    "conversion_delta",
    "conversion",
    "conversions",
    "cv",
    "cpa",
    "cpa_delta",
    "cpl",
    "cpl_delta",
    "roas",
    "roas_delta",
    "revenue",
    "revenue_delta",
    "sales",
    "lead",
    "leads",
    "lead_count",
    "lead_delta",
    "reply_rate",
    "reply_delta",
    "purchase",
    "purchases",
    "purchase_count",
    "signup",
    "signup_count",
    "trial",
    "trial_count",
    "reply",
    "replies",
    "appointment",
    "appointments",
    "appointment_count",
    "booked_count",
    "booked",
}


@dataclass(frozen=True)
class EvidenceProfile:
    existing_chunk_ids: list[str]
    external_market_observation_only: bool
    has_external_market_observation: bool

    @property
    def has_existing_evidence(self) -> bool:
        return bool(self.existing_chunk_ids)


def has_owned_outcome_signal(metrics: dict[str, Any]) -> bool:
    return outcome_validation_source(metrics) in VALIDATED_OUTCOME_SOURCES


def outcome_validation_source(
    metrics: dict[str, Any],
    *,
    profile: EvidenceProfile | None = None,
    has_experiment: bool = False,
    allow_metric_without_experiment: bool = True,
) -> str:
    if profile is not None and profile.external_market_observation_only:
        return EXTERNAL_MARKET_OBSERVATION_ONLY
    if _truthy(metrics.get("simulated_eval")):
        return UNVERIFIED
    if _has_explicit_owner_flag(metrics):
        return EXPLICIT_OWNER_FLAG
    if has_recognized_outcome_metric(metrics) and (has_experiment or allow_metric_without_experiment):
        return EXPERIMENT_METRIC
    return UNVERIFIED


def has_recognized_outcome_metric(metrics: dict[str, Any]) -> bool:
    for key, value in metrics.items():
        lowered_key = str(key).lower()
        if lowered_key in {"outcome_label", "result", "status", "learning_type", "scope", "primary_metric"}:
            continue
        if _is_recognized_metric_key(lowered_key) and _numeric_metric_value_present(value):
            return True
    return False


def _has_explicit_owner_flag(metrics: dict[str, Any]) -> bool:
    if _truthy(metrics.get("owned_outcome")) or _truthy(metrics.get("owner_confirmed")):
        return True
    if _truthy(metrics.get("owned_outcome_validated")):
        return True
    return False


def _is_recognized_metric_key(key: str) -> bool:
    if key in OUTCOME_METRIC_KEYS:
        return True
    return key.endswith(("_delta", "_rate", "_count")) and any(part in key for part in OUTCOME_METRIC_KEYS)


def outcome_has_owned_signal(outcome: CreativeOutcome | None) -> bool:
    return outcome is not None and has_owned_outcome_signal(outcome.metrics)


def evidence_profile_for_ids(store: SQLiteMetadataStore, evidence_ids: list[str]) -> EvidenceProfile:
    chunks = [chunk for evidence_id in evidence_ids if isinstance((chunk := store.chunks.get(evidence_id)), Chunk)]
    external_flags = [_is_external_market_observation(chunk) for chunk in chunks]
    return EvidenceProfile(
        existing_chunk_ids=[chunk.chunk_id for chunk in chunks],
        external_market_observation_only=bool(chunks) and all(external_flags),
        has_external_market_observation=any(external_flags),
    )


def learning_record_evidence_status(record: LearningRecord, store: SQLiteMetadataStore | None = None) -> str:
    if store is None:
        stored_status = record.metrics.get("learning_evidence_status")
        if isinstance(stored_status, str) and stored_status:
            return stored_status
        return OWNED_OUTCOME_VALIDATED if has_owned_outcome_signal(record.metrics) else SIMULATED_OR_UNVERIFIED

    profile = evidence_profile_for_ids(store, record.evidence_ids)
    return learning_evidence_status(record.metrics, profile, validation_source=learning_record_validation_source(record, store))


def learning_record_validation_source(record: LearningRecord, store: SQLiteMetadataStore | None = None) -> str:
    stored_source = record.metrics.get("outcome_validation_source")
    if isinstance(stored_source, str) and stored_source:
        if store is None:
            return stored_source
        profile = evidence_profile_for_ids(store, record.evidence_ids)
        return EXTERNAL_MARKET_OBSERVATION_ONLY if profile.external_market_observation_only else stored_source
    profile = evidence_profile_for_ids(store, record.evidence_ids) if store is not None else None
    return outcome_validation_source(record.metrics, profile=profile)


def learning_evidence_status(
    metrics: dict[str, Any],
    profile: EvidenceProfile,
    *,
    validation_source: str | None = None,
) -> str:
    if not profile.has_existing_evidence:
        return MISSING_OR_UNRESOLVED
    if profile.external_market_observation_only:
        return EXTERNAL_MARKET_OBSERVATION_ONLY
    source = validation_source or outcome_validation_source(metrics, profile=profile)
    if source in VALIDATED_OUTCOME_SOURCES:
        return OWNED_OUTCOME_VALIDATED
    return SIMULATED_OR_UNVERIFIED


def learning_insight_evidence_status(insight: Insight, store: SQLiteMetadataStore) -> str:
    profile = evidence_profile_for_ids(store, insight.supporting_chunk_ids)
    if profile.external_market_observation_only:
        return EXTERNAL_MARKET_OBSERVATION_ONLY

    outcomes = [
        outcome
        for outcome_id in insight.related_creative_outcome_ids
        if isinstance((outcome := store.creative_outcomes.get(outcome_id)), CreativeOutcome)
    ]
    if any(outcome_has_owned_signal(outcome) for outcome in outcomes):
        return OWNED_OUTCOME_VALIDATED
    if outcomes:
        return SIMULATED_OR_UNVERIFIED

    metadata_status = _insight_metadata_string(insight, "learning_evidence_status")
    if profile.has_existing_evidence and metadata_status in {
        OWNED_OUTCOME_VALIDATED,
        SIMULATED_OR_UNVERIFIED,
        EXTERNAL_MARKET_OBSERVATION_ONLY,
    }:
        return metadata_status
    if profile.has_existing_evidence:
        return SIMULATED_OR_UNVERIFIED
    return MISSING_OR_UNRESOLVED


def learning_insight_validation_source(insight: Insight, store: SQLiteMetadataStore) -> str:
    profile = evidence_profile_for_ids(store, insight.supporting_chunk_ids)
    if profile.external_market_observation_only:
        return EXTERNAL_MARKET_OBSERVATION_ONLY
    outcomes = [
        outcome
        for outcome_id in insight.related_creative_outcome_ids
        if isinstance((outcome := store.creative_outcomes.get(outcome_id)), CreativeOutcome)
    ]
    for outcome in outcomes:
        source = outcome_validation_source(outcome.metrics)
        if source in VALIDATED_OUTCOME_SOURCES:
            return source
    if outcomes:
        return UNVERIFIED
    metadata_source = _insight_metadata_string(insight, "outcome_validation_source")
    if metadata_source in {*VALIDATED_OUTCOME_SOURCES, UNVERIFIED, EXTERNAL_MARKET_OBSERVATION_ONLY}:
        return metadata_source
    return UNVERIFIED


def learning_insight_record_id(insight: Insight) -> str:
    return _insight_metadata_string(insight, "learning_record_id")


def is_learning_insight_usable_for_brief(insight: Insight, store: SQLiteMetadataStore) -> bool:
    return (
        learning_insight_evidence_status(insight, store) == OWNED_OUTCOME_VALIDATED
        and learning_insight_validation_source(insight, store) in VALIDATED_OUTCOME_SOURCES
    )


def is_learning_record_usable_for_query_expansion(record: LearningRecord, store: SQLiteMetadataStore | None = None) -> bool:
    if record.learning_type != "winning":
        return False
    return (
        learning_record_evidence_status(record, store) == OWNED_OUTCOME_VALIDATED
        and learning_record_validation_source(record, store) in VALIDATED_OUTCOME_SOURCES
    )


def _is_external_market_observation(chunk: Chunk) -> bool:
    return chunk.domain == "market" or chunk.modality == "dpro_cr" or is_unscored_dpro_like_market_chunk(chunk)


def _insight_metadata_string(insight: Insight, key: str) -> str:
    metadata = getattr(insight, "metadata", {}) or {}
    if not isinstance(metadata, dict):
        return ""
    value = metadata.get(key)
    return value if isinstance(value, str) else ""


def _truthy(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "owned", "confirmed", "validated"}
    return False


def _empty(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str):
        return not value.strip()
    return False


def _numeric_metric_value_present(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, str):
        raw = value.strip()
        if not raw:
            return False
        if "=" in raw:
            raw = raw.rsplit("=", 1)[-1].strip()
        raw = raw.rstrip("%").strip()
        try:
            float(raw)
        except ValueError:
            return False
        return True
    return False
