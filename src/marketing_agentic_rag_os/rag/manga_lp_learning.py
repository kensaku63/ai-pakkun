"""Manga LP learning-event promotion helpers.

This module keeps manga LP production learning local-first and evidence-backed.
It intentionally does not add public MCP tools; callers can use these helpers
from local scripts/tests and then keep using the six existing RAG tools.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig, canonical_embedding_space
from marketing_agentic_rag_os.core.hashes import content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import Chunk, Insight, LearningRecord, Source
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider


PROMOTE = "promote"
HOLD = "hold"
REJECT = "reject"
PROMOTION_DECISIONS = {PROMOTE, HOLD, REJECT}

MANGA_LP_LEARNING_SCHEMA_VERSION = "manga-lp-learning-v1"

MANGA_LP_LEARNING_DOMAINS = {
    "marketing_strategy",
    "marketing_knowhow",
    "manga_lp_script_excellence",
    "manga_lp_belief_shift",
    "manga_lp_page_turn_hooks",
    "manga_lp_psychology_patterns",
    "manga_lp_sales_writing_patterns",
    "manga_lp_page_craft",
    "manga_lp_visible_text",
    "manga_lp_character_continuity",
    "manga_lp_title_call",
    "manga_lp_qa_patterns",
    "manga_lp_global_representation",
    "manga_lp_session_learning",
    "manga_lp_regeneration_learning",
    "manga_lp_multilingual_qa",
    "squad_beyond_upload_ops",
}

EVENT_DOMAIN_MAP = {
    "owner_feedback": "manga_lp_session_learning",
    "qa_failure": "manga_lp_qa_patterns",
    "regeneration": "manga_lp_qa_patterns",
    "script_revision": "manga_lp_script_excellence",
    "image2_prompt": "manga_lp_page_craft",
    "multilingual_qa": "manga_lp_multilingual_qa",
    "upload_ops": "squad_beyond_upload_ops",
    "strategy_revision": "marketing_strategy",
    "knowhow_revision": "marketing_knowhow",
}

EVENT_CHUNK_TYPE_MAP = {
    "owner_feedback": "owner_feedback_rule",
    "qa_failure": "failure_pattern",
    "regeneration": "regeneration_rule",
    "script_revision": "script_excellence_rule",
    "image2_prompt": "image2_prompt_rule",
    "multilingual_qa": "localization_rule",
    "upload_ops": "upload_operation_rule",
    "strategy_revision": "belief_shift_strategy",
    "knowhow_revision": "marketing_knowhow_rule",
}

PROMOTABLE_EVENT_TYPES = set(EVENT_DOMAIN_MAP)

GOLDEN_CIRCLE_ORDER = {"why": 0, "how": 1, "what": 2}

SECRET_SHAPE_PATTERNS = (
    re.compile(r"(^|[^A-Za-z0-9_])sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"xox[baprs]-[A-Za-z0-9-]{20,}"),
    re.compile(r"gh[pousr]_[A-Za-z0-9_]{20,}"),
    re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"\b(client_secret|private_key)\b", re.IGNORECASE),
)
PRIVATE_CLIENT_PATTERNS = (
    re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    re.compile(r"(private client data|顧客情報|個人情報|メールアドレス|会社名：|電話番号)", re.IGNORECASE),
)
DPRO_OUTCOME_PROOF_PATTERN = re.compile(
    r"(DPro|cost_difference|cost|再生差分|配信継続).{0,60}(CVR|売上|利益|No\.?1|成果証明|成果保証|sales|revenue|profit)"
    r"|"
    r"(CVR|売上|利益|No\.?1|成果証明|成果保証|sales|revenue|profit).{0,60}(DPro|cost_difference|cost|再生差分|配信継続)",
    re.IGNORECASE,
)
DPRO_OUTCOME_PROOF_NEGATION_PATTERN = re.compile(
    r"(do not|don't|never|avoid|forbidden|not proof|not outcome|not sales|not revenue|not cvp|not cvr|not no\.?1|"
    r"market_observation.*(only|のみ|として)|ではない|ではなく|しない|しません|扱わない|扱った|使わない|使っていません|"
    r"使っていない|禁止|証明にしない|成果証明として扱わない|成果保証.*寄せていません)",
    re.IGNORECASE,
)
RAW_COMPETITOR_PATTERN = re.compile(r"(raw_competitor|競合生台詞|競合の生台詞|競合台詞|competitor dialogue|競合の生コピー|競合コピー)", re.IGNORECASE)
RAW_COMPETITOR_NEGATION_PATTERN = re.compile(
    r"(do not|don't|never|not|avoid|forbidden|禁止|しない|使わない|流用しない|コピーしない|入れない)",
    re.IGNORECASE,
)
POST_OVERLAY_PATTERN = re.compile(
    r"((?<!\.)\bHTML\b|(?<!\.)\bCSS\b|HTML/CSS|Pillow|SVG|canvas|post[-_ ]?overlay|後から).{0,50}(persuasive copy|CTA|セリフ|吹き出し|売り文句|画像内文字)",
    re.IGNORECASE,
)
POST_OVERLAY_NEGATION_PATTERN = re.compile(
    r"(do not|don't|never|not|forbidden|only|transparent cta hotspot|no post|no[-_ ]?overlay|なし|のみ|しない|しません|足さない|追加しない|後入れなし|禁止|してはいけない)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class LearningEvent:
    event_id: str = ""
    session_id: str = ""
    project_id: str = ""
    product_id: str = ""
    event_type: str = ""
    stage: str = ""
    concrete_observation: str = ""
    abstract_rule: str = ""
    prompt_update: str = ""
    qa_update: str = ""
    next_run_prevention: str = ""
    evidence_refs: list[str] = field(default_factory=list)
    before_ref: str = ""
    after_ref: str = ""
    regeneration_reason: str = ""
    promotion_decision: str = ""
    decision_reason: str = ""
    safety_flags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PromotedLearningChunk:
    event_id: str
    domain: str
    chunk_type: str
    text: str
    metadata: dict[str, Any]
    evidence_refs: dict[str, Any]
    modality: str = "text"


@dataclass(frozen=True)
class MangaLPLearningPromotionResult:
    promoted_events: list[dict[str, Any]]
    held_events: list[dict[str, Any]]
    rejected_events: list[dict[str, Any]]
    chunk_ids: list[str]
    insight_ids: list[str]
    learning_record_ids: list[str]
    promotion_report: dict[str, Any]


def normalize_learning_event(payload: dict[str, Any]) -> LearningEvent:
    """Normalize arbitrary event payloads into the durable learning schema."""

    evidence_refs = _string_list(payload.get("evidence_refs"))
    metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
    event = LearningEvent(
        event_id=str(payload.get("event_id") or ""),
        session_id=str(payload.get("session_id") or payload.get("run_id") or ""),
        project_id=str(payload.get("project_id") or ""),
        product_id=str(payload.get("product_id") or ""),
        event_type=str(payload.get("event_type") or ""),
        stage=str(payload.get("stage") or ""),
        concrete_observation=str(payload.get("concrete_observation") or payload.get("feedback_text") or ""),
        abstract_rule=str(payload.get("abstract_rule") or ""),
        prompt_update=str(payload.get("prompt_update") or payload.get("prompt_layer_update") or ""),
        qa_update=str(payload.get("qa_update") or payload.get("qa_layer_update") or ""),
        next_run_prevention=str(payload.get("next_run_prevention") or ""),
        evidence_refs=evidence_refs,
        before_ref=str(payload.get("before_ref") or ""),
        after_ref=str(payload.get("after_ref") or ""),
        regeneration_reason=str(payload.get("regeneration_reason") or ""),
        promotion_decision=_normalized_decision(str(payload.get("promotion_decision") or "")),
        decision_reason=str(payload.get("decision_reason") or ""),
        safety_flags=_string_list(payload.get("safety_flags")),
        metadata=metadata,
    )
    event_id = event.event_id or stable_id(
        "mle",
        event.project_id,
        event.product_id,
        event.session_id,
        event.event_type,
        event.stage,
        event.concrete_observation,
        event.abstract_rule,
    )
    safety_flags = sorted({*event.safety_flags, *detect_learning_event_safety_flags(event)})
    return LearningEvent(**{**asdict(event), "event_id": event_id, "safety_flags": safety_flags})


def detect_learning_event_safety_flags(event: LearningEvent) -> list[str]:
    """Return blocking safety flags for material that must not be promoted."""

    blob = _event_text_blob(event)
    content_blob = _event_content_blob(event)
    flags: list[str] = []
    if any(pattern.search(blob) for pattern in SECRET_SHAPE_PATTERNS):
        flags.append("secret_shape")
    if any(pattern.search(blob) for pattern in PRIVATE_CLIENT_PATTERNS):
        flags.append("private_client_data")
    if event.metadata.get("raw_competitor_text_embedded") is True or (
        RAW_COMPETITOR_PATTERN.search(content_blob) and not RAW_COMPETITOR_NEGATION_PATTERN.search(content_blob)
    ):
        flags.append("raw_competitor_text")
    if DPRO_OUTCOME_PROOF_PATTERN.search(content_blob) and not DPRO_OUTCOME_PROOF_NEGATION_PATTERN.search(content_blob):
        flags.append("dpro_outcome_proof")
    if POST_OVERLAY_PATTERN.search(content_blob) and not POST_OVERLAY_NEGATION_PATTERN.search(content_blob):
        flags.append("post_overlay_persuasive_copy")
    return flags


def judge_learning_event(event: LearningEvent | dict[str, Any]) -> tuple[str, str]:
    """Apply the promote / hold / reject gate to a normalized event."""

    normalized = normalize_learning_event(event) if isinstance(event, dict) else normalize_learning_event(asdict(event))
    if normalized.safety_flags:
        return REJECT, "blocking_safety_flags:" + ",".join(normalized.safety_flags)
    if normalized.promotion_decision == REJECT:
        return REJECT, normalized.decision_reason or "explicit_reject"
    if normalized.promotion_decision == HOLD:
        return HOLD, normalized.decision_reason or "explicit_hold"
    if normalized.event_type not in PROMOTABLE_EVENT_TYPES:
        return HOLD, "event_type_not_promotable_yet"
    if not normalized.abstract_rule.strip():
        return HOLD, "missing_abstract_rule"
    if not normalized.evidence_refs:
        return HOLD, "missing_evidence_refs"
    if not any((normalized.prompt_update.strip(), normalized.qa_update.strip(), normalized.next_run_prevention.strip())):
        return HOLD, "missing_prompt_qa_or_prevention_update"
    if normalized.promotion_decision == PROMOTE or normalized.event_type in PROMOTABLE_EVENT_TYPES:
        return PROMOTE, normalized.decision_reason or "evidence_backed_reusable_learning"
    return HOLD, "promotion_requirements_not_met"


def promoted_learning_chunk(event: LearningEvent | dict[str, Any]) -> PromotedLearningChunk | None:
    """Convert one promoted event into a searchable RAG chunk."""

    normalized = normalize_learning_event(event) if isinstance(event, dict) else normalize_learning_event(asdict(event))
    decision, reason = judge_learning_event(normalized)
    if decision != PROMOTE:
        return None

    domain = str(normalized.metadata.get("domain") or EVENT_DOMAIN_MAP[normalized.event_type])
    if domain not in MANGA_LP_LEARNING_DOMAINS:
        domain = "manga_lp_session_learning"
    chunk_type = str(normalized.metadata.get("chunk_type") or EVENT_CHUNK_TYPE_MAP[normalized.event_type])
    text = _promoted_learning_text(normalized)
    metadata = {
        "schema_version": MANGA_LP_LEARNING_SCHEMA_VERSION,
        "learning_status": PROMOTE,
        "promotion_decision": PROMOTE,
        "promotion_reason": reason,
        "event_id": normalized.event_id,
        "session_id": normalized.session_id,
        "event_type": normalized.event_type,
        "stage": normalized.stage,
        "evidence_state": normalized.metadata.get("evidence_state", "creative_hypothesis"),
        "source_event_ids": [normalized.event_id],
        "source_artifact_paths": normalized.evidence_refs,
        "prompt_update": normalized.prompt_update,
        "qa_update": normalized.qa_update,
        "next_run_prevention": normalized.next_run_prevention,
        "golden_circle_required": True,
        "paradigm_shift_required": True,
    }
    metadata.update({key: value for key, value in normalized.metadata.items() if key not in {"domain", "chunk_type"}})
    evidence_refs = {
        "source_event_id": normalized.event_id,
        "source_artifact_paths": normalized.evidence_refs,
        "before_ref": normalized.before_ref,
        "after_ref": normalized.after_ref,
        "regeneration_reason": normalized.regeneration_reason,
    }
    return PromotedLearningChunk(
        event_id=normalized.event_id,
        domain=domain,
        chunk_type=chunk_type,
        text=text,
        metadata=metadata,
        evidence_refs=evidence_refs,
    )


def record_promoted_learning_events(
    *,
    project_id: str,
    product_id: str,
    events: list[dict[str, Any] | LearningEvent],
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> MangaLPLearningPromotionResult:
    """Promote safe learning events into chunks, insights, and learning records."""

    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)
    try:
        normalized_events = [
            normalize_learning_event(event) if isinstance(event, dict) else normalize_learning_event(asdict(event))
            for event in events
        ]
        judged = [(event, *judge_learning_event(event)) for event in normalized_events]
        promoted = [event for event, decision, _reason in judged if decision == PROMOTE]
        held = [event for event, decision, _reason in judged if decision == HOLD]
        rejected = [event for event, decision, _reason in judged if decision == REJECT]
        chunks = [chunk for event in promoted if (chunk := promoted_learning_chunk(event)) is not None]
        source = _source_for_learning_batch(metadata_store, project_id, product_id, normalized_events)

        chunk_ids: list[str] = []
        insight_ids: list[str] = []
        learning_record_ids: list[str] = []
        for item in chunks:
            chunk_id = stable_id("chk", source.source_id, item.event_id, item.domain, item.chunk_type, content_hash(item.text))
            existing_chunk = metadata_store.chunks.get(chunk_id)
            if existing_chunk is None:
                chunk = Chunk(
                    chunk_id=chunk_id,
                    source_id=source.source_id,
                    project_id=project_id,
                    product_id=product_id,
                    domain=item.domain,
                    modality=item.modality,
                    chunk_type=item.chunk_type,
                    text=item.text,
                    metadata=_chunk_metadata(item.metadata, provider),
                    evidence_refs=item.evidence_refs,
                    embedding_provider=provider.provider_name,
                    embedding_model=provider.model_name,
                    embedding_dim=provider.dimension,
                    schema_version=provider.schema_version,
                    content_hash=content_hash(item.text),
                )
                existing_chunk = metadata_store.chunks.create(chunk)
            vector = provider.embed_text(existing_chunk.text)
            vectors.upsert_chunk_vector(
                chunk_id=existing_chunk.chunk_id,
                source_id=existing_chunk.source_id,
                project_id=existing_chunk.project_id,
                product_id=existing_chunk.product_id,
                domain=existing_chunk.domain,
                chunk_type=existing_chunk.chunk_type,
                text=existing_chunk.text,
                vector=vector,
                embedding_provider=provider.provider_name,
                embedding_model=provider.model_name,
                embedding_dim=provider.dimension,
                schema_version=provider.schema_version,
                content_hash=existing_chunk.content_hash,
                created_at=existing_chunk.created_at,
            )
            chunk_ids.append(existing_chunk.chunk_id)

            record = _upsert_learning_record(metadata_store, project_id, product_id, item, existing_chunk.chunk_id)
            learning_record_ids.append(record.learning_record_id)
            insight = _upsert_learning_insight(metadata_store, project_id, product_id, item, existing_chunk.chunk_id, record.learning_record_id)
            insight_ids.append(insight.insight_id)

        report = {
            "status": "completed",
            "promoted_count": len(promoted),
            "held_count": len(held),
            "rejected_count": len(rejected),
            "chunk_count": len(chunk_ids),
            "insight_count": len(insight_ids),
            "learning_record_count": len(learning_record_ids),
            "decisions": [
                {
                    "event_id": event.event_id,
                    "decision": decision,
                    "reason": reason,
                    "safety_flags": event.safety_flags,
                }
                for event, decision, reason in judged
            ],
        }
        return MangaLPLearningPromotionResult(
            promoted_events=[asdict(event) for event in promoted],
            held_events=[asdict(event) for event in held],
            rejected_events=[asdict(event) for event in rejected],
            chunk_ids=chunk_ids,
            insight_ids=insight_ids,
            learning_record_ids=learning_record_ids,
            promotion_report=report,
        )
    finally:
        if close_store:
            metadata_store.close()


def evaluate_manga_lp_script_excellence(pages: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate script-level manga LP requirements without calling external models."""

    roles = [str(page.get("golden_circle_role") or "").lower() for page in pages if str(page.get("golden_circle_role") or "").lower()]
    role_values = [GOLDEN_CIRCLE_ORDER.get(role, -1) for role in roles]
    has_required_roles = all(role in roles for role in ("why", "how", "what"))
    golden_circle_pass = has_required_roles and role_values == sorted(role_values) and all(value >= 0 for value in role_values)

    paradigm_pages = [
        page
        for page in pages
        if str(page.get("paradigm_shift_before") or "").strip()
        and str(page.get("paradigm_shift_after") or "").strip()
        and str(page.get("paradigm_shift_trigger") or "").strip()
        and str(page.get("paradigm_shift_before") or "").strip() != str(page.get("paradigm_shift_after") or "").strip()
    ]
    page_turn_pages = [
        page
        for page in pages[:-1]
        if str(page.get("open_loop") or page.get("next_page_reason") or "").strip()
    ]
    psychology_pages = [page for page in pages if page.get("psychology_used")]
    sales_pages = [page for page in pages if page.get("sales_technique")]
    visible_text_pages = [page for page in pages if str(page.get("visible_text") or "").strip()]

    total_non_final = max(len(pages) - 1, 1)
    scores = {
        "golden_circle_sequence": 4 if golden_circle_pass else 0,
        "paradigm_shift": 4 if paradigm_pages else 0,
        "page_turn_pull": _ratio_score(len(page_turn_pages), total_non_final),
        "psychology_usage": _ratio_score(len(psychology_pages), max(len(pages), 1)),
        "sales_writing_usage": _ratio_score(len(sales_pages), max(len(pages), 1)),
        "visible_text_readiness": _ratio_score(len(visible_text_pages), max(len(pages), 1)),
    }
    blocked_reasons: list[str] = []
    if not golden_circle_pass:
        blocked_reasons.append("golden_circle_not_why_how_what")
    if not paradigm_pages:
        blocked_reasons.append("missing_n1_paradigm_shift")
    if scores["page_turn_pull"] < 3:
        blocked_reasons.append("weak_page_turn_pull")
    if scores["psychology_usage"] < 2:
        blocked_reasons.append("weak_psychology_usage")
    if scores["sales_writing_usage"] < 2:
        blocked_reasons.append("weak_sales_writing_usage")

    return {
        "status": "BLOCKED" if any(reason in blocked_reasons for reason in ("golden_circle_not_why_how_what", "missing_n1_paradigm_shift")) else "PASS_OR_REVIEW",
        "scores": scores,
        "total_score": sum(scores.values()),
        "blocked_reasons": blocked_reasons,
        "golden_circle_roles": roles,
        "paradigm_shift_pages": [str(page.get("page_id") or "") for page in paradigm_pages],
        "page_turn_coverage": {"passing_pages": len(page_turn_pages), "required_pages": total_non_final},
    }


def _source_for_learning_batch(
    store: SQLiteMetadataStore,
    project_id: str,
    product_id: str,
    events: list[LearningEvent],
) -> Source:
    session_ids = sorted({event.session_id for event in events if event.session_id})
    source_id = stable_id("src", project_id, product_id, "manga_lp_learning_events", session_ids)
    existing = store.sources.get(source_id)
    if existing is not None:
        return existing
    payload_hash = content_hash("\n".join(_event_text_blob(event) for event in events))
    return store.sources.create(
        Source(
            source_id=source_id,
            project_id=project_id,
            product_id=product_id,
            source_type="manga_lp_learning_event_batch",
            ownership="owned",
            locator=f"manga_lp_learning_events:{','.join(session_ids) or 'unspecified'}",
            raw_path="cold_learning_event_ledger",
            content_hash=payload_hash,
            evidence_metadata={"evidence_state": "creative_hypothesis", "schema_version": MANGA_LP_LEARNING_SCHEMA_VERSION},
        )
    )


def _upsert_learning_record(
    store: SQLiteMetadataStore,
    project_id: str,
    product_id: str,
    item: PromotedLearningChunk,
    chunk_id: str,
) -> LearningRecord:
    record_id = stable_id("lrn", project_id, product_id, item.event_id, item.domain, item.chunk_type)
    existing = store.learning_records.get(record_id)
    if existing is not None:
        return existing
    return store.learning_records.create(
        LearningRecord(
            learning_record_id=record_id,
            project_id=project_id,
            product_id=product_id,
            run_id=str(item.metadata.get("session_id") or ""),
            scope="manga_lp",
            learning_type="promoted",
            text=item.text,
            source_event_ids=[item.event_id],
            evidence_ids=[chunk_id],
            metrics={
                "promotion_decision": PROMOTE,
                "learning_evidence_status": "promoted_creative_hypothesis",
                "outcome_validation_source": "owner_or_qa_evidence",
            },
            status="recorded",
        )
    )


def _upsert_learning_insight(
    store: SQLiteMetadataStore,
    project_id: str,
    product_id: str,
    item: PromotedLearningChunk,
    chunk_id: str,
    learning_record_id: str,
) -> Insight:
    insight_id = stable_id("ins", project_id, product_id, item.event_id, item.chunk_type, "creative_principle")
    existing = store.insights.get(insight_id)
    if existing is not None:
        return existing
    return store.insights.create(
        Insight(
            insight_id=insight_id,
            project_id=project_id,
            product_id=product_id,
            insight_type="creative_principle",
            insight_text=f"Promoted manga LP learning: {item.text}",
            supporting_chunk_ids=[chunk_id],
            confidence=0.78,
            next_actions=["Use this promoted manga LP learning before the next Gemini script and Image2 QA pass."],
            metadata={
                "learning_record_id": learning_record_id,
                "promotion_decision": PROMOTE,
                "event_id": item.event_id,
                "domain": item.domain,
                "chunk_type": item.chunk_type,
                "schema_version": MANGA_LP_LEARNING_SCHEMA_VERSION,
            },
        )
    )


def _promoted_learning_text(event: LearningEvent) -> str:
    parts = [
        f"Learning event: {event.event_type} at {event.stage}.",
        f"Concrete observation: {event.concrete_observation}",
        f"Abstract rule: {event.abstract_rule}",
    ]
    if event.prompt_update:
        parts.append(f"Prompt update: {event.prompt_update}")
    if event.qa_update:
        parts.append(f"QA update: {event.qa_update}")
    if event.next_run_prevention:
        parts.append(f"Next run prevention: {event.next_run_prevention}")
    if event.metadata.get("golden_circle_role"):
        parts.append(f"Golden Circle role: {event.metadata['golden_circle_role']}")
    if event.metadata.get("paradigm_shift_trigger"):
        parts.append(f"Paradigm shift trigger: {event.metadata['paradigm_shift_trigger']}")
    return "\n".join(part for part in parts if part.strip())


def _chunk_metadata(metadata: dict[str, Any], provider: EmbeddingProvider) -> dict[str, Any]:
    values = dict(metadata)
    if (
        provider.provider_name == "gemini"
        and provider.model_name == "gemini-embedding-2"
        and provider.dimension == 3072
        and provider.schema_version == "1"
    ):
        values["canonical_embedding_space"] = canonical_embedding_space()
    return values


def _normalized_decision(value: str) -> str:
    lowered = value.strip().lower()
    return lowered if lowered in PROMOTION_DECISIONS else ""


def _string_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [item.strip() for item in re.split(r"[|\n,]", value) if item.strip()]
    if isinstance(value, list):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)]


def _event_text_blob(event: LearningEvent) -> str:
    values = [
        event.event_id,
        event.session_id,
        event.event_type,
        event.stage,
        event.concrete_observation,
        event.abstract_rule,
        event.prompt_update,
        event.qa_update,
        event.next_run_prevention,
        event.before_ref,
        event.after_ref,
        event.regeneration_reason,
        " ".join(event.evidence_refs),
        " ".join(event.safety_flags),
        str(event.metadata),
    ]
    return "\n".join(values)


def _event_content_blob(event: LearningEvent) -> str:
    values = [
        event.concrete_observation,
        event.abstract_rule,
        event.prompt_update,
        event.qa_update,
        event.next_run_prevention,
        event.regeneration_reason,
    ]
    return "\n".join(values)


def _ratio_score(count: int, total: int) -> int:
    if total <= 0:
        return 0
    ratio = count / total
    if ratio >= 0.9:
        return 4
    if ratio >= 0.7:
        return 3
    if ratio >= 0.45:
        return 2
    if ratio > 0:
        return 1
    return 0


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")
