"""Rule-based evidence-backed insight creation."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.models import Chunk, Insight
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.evidence import _log_tool_call
from marketing_agentic_rag_os.rag.market_scoring import is_unscored_dpro_like_market_chunk
from marketing_agentic_rag_os.rag.search import SearchRequest, search_rag


SUPPORTED_INSIGHT_TYPES = {
    "product_value",
    "usp",
    "core_competence",
    "proof",
    "objection",
    "existing_belief",
    "buying_barrier",
    "mental_competition",
    "new_belief",
    "concept_hypothesis",
    "concept_proof",
    "hook",
    "cta",
    "offer",
    "lp_pattern",
    "testimonial",
    "demand_segment",
    "n1_hint",
    "sales_writing_principle",
}

ARTICLE_LP_ATOM_TYPES = {
    "hook",
    "problem",
    "empathy",
    "fear",
    "paradigm_shift",
    "root_cause",
    "proof",
    "solution",
    "offer",
    "risk_removal",
    "faq",
    "cta",
}
STRATEGIC_SEED_INSIGHT_TYPES = {
    "demand_segment",
    "n1_hint",
    "buying_barrier",
    "new_belief",
    "concept_hypothesis",
    "existing_belief",
    "mental_competition",
}


@dataclass(frozen=True)
class CreateInsightsRequest:
    project_id: str
    product_id: str
    insight_type: str | None = None
    query: str | None = None
    domain: str | None = None
    chunk_ids: list[str] | None = None
    source_ids: list[str] | None = None
    max_insights: int = 10


@dataclass(frozen=True)
class InsightCandidate:
    insight_type: str
    insight_text: str
    supporting_chunk_ids: list[str]
    confidence: float
    assumptions: list[str]
    owner_questions: list[str]
    next_actions: list[str]


@dataclass(frozen=True)
class CreateInsightsResponse:
    project_id: str
    product_id: str
    requested_insight_type: str | None
    created_insights: list[dict[str, Any]]
    reused_insights: list[dict[str, Any]]
    skipped_count: int
    evidence_chunk_ids: list[str]
    assumptions: list[str]
    owner_questions: list[str]
    next_actions: list[str]
    confidence_summary: dict[str, float | int]


def create_insights(
    request: CreateInsightsRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    log_tool_call: bool = True,
) -> CreateInsightsResponse:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)

    try:
        response = _create_insights(request, runtime_config, metadata_store)
        if log_tool_call:
            _log_tool_call(
                metadata_store,
                "create_insights",
                asdict(request),
                {
                    "created_count": len(response.created_insights),
                    "reused_count": len(response.reused_insights),
                    "skipped_count": response.skipped_count,
                },
                "success",
            )
        return response
    except Exception as exc:
        if log_tool_call:
            _log_tool_call(metadata_store, "create_insights", asdict(request), {"error": str(exc)}, "error")
        raise
    finally:
        if close_store:
            metadata_store.close()


def _create_insights(
    request: CreateInsightsRequest,
    config: RuntimeConfig,
    store: SQLiteMetadataStore,
) -> CreateInsightsResponse:
    if request.max_insights <= 0:
        raise ValueError("max_insights must be greater than zero")

    requested_type = request.insight_type or "auto"
    if requested_type != "auto" and requested_type not in SUPPORTED_INSIGHT_TYPES:
        raise ValueError(f"Unsupported insight_type: {requested_type}")

    chunks = _select_chunks(request, config, store)
    candidates = _generate_candidates(chunks, requested_type)
    candidates = _dedupe_candidates(candidates)
    if requested_type == "auto":
        candidates = _prioritize_auto_candidates(candidates)

    created: list[dict[str, Any]] = []
    reused: list[dict[str, Any]] = []
    skipped = 0
    existing = store.insights.list_all(request.project_id, request.product_id)

    for candidate in candidates:
        if len(created) + len(reused) >= request.max_insights:
            skipped += 1
            continue
        if requested_type != "auto" and candidate.insight_type != requested_type:
            skipped += 1
            continue
        if not candidate.supporting_chunk_ids and not candidate.assumptions:
            skipped += 1
            continue

        existing_insight = _find_existing_insight(existing, candidate)
        if existing_insight is not None:
            reused.append(_insight_summary(existing_insight))
            continue

        insight = store.insights.create(
            Insight(
                project_id=request.project_id,
                product_id=request.product_id,
                insight_type=candidate.insight_type,
                insight_text=candidate.insight_text,
                supporting_chunk_ids=candidate.supporting_chunk_ids,
                confidence=candidate.confidence,
                assumptions=candidate.assumptions,
                owner_questions=candidate.owner_questions,
                next_actions=candidate.next_actions,
            )
        )
        existing.append(insight)
        created.append(_insight_summary(insight))

    all_summaries = [*created, *reused]
    evidence_chunk_ids = sorted({chunk_id for item in all_summaries for chunk_id in item["supporting_chunk_ids"]})
    assumptions = sorted({assumption for item in all_summaries for assumption in item["assumptions"]})
    owner_questions = sorted({question for candidate in candidates for question in candidate.owner_questions})
    next_actions = sorted({action for candidate in candidates for action in candidate.next_actions})
    confidences = [float(item["confidence"]) for item in all_summaries if item.get("confidence") is not None]

    return CreateInsightsResponse(
        project_id=request.project_id,
        product_id=request.product_id,
        requested_insight_type=requested_type,
        created_insights=created,
        reused_insights=reused,
        skipped_count=skipped,
        evidence_chunk_ids=evidence_chunk_ids,
        assumptions=assumptions,
        owner_questions=owner_questions,
        next_actions=next_actions,
        confidence_summary={
            "count": len(confidences),
            "average": round(sum(confidences) / len(confidences), 4) if confidences else 0.0,
        },
    )


def _select_chunks(request: CreateInsightsRequest, config: RuntimeConfig, store: SQLiteMetadataStore) -> list[Chunk]:
    if request.chunk_ids:
        return [chunk for chunk_id in request.chunk_ids if (chunk := store.chunks.get(chunk_id)) is not None]

    chunks = store.chunks.list_all(request.project_id, request.product_id)
    if request.domain:
        chunks = [chunk for chunk in chunks if chunk.domain == request.domain]
    if request.source_ids:
        chunks = [chunk for chunk in chunks if chunk.source_id in set(request.source_ids)]
    if request.query:
        response = search_rag(
            SearchRequest(
                query=request.query,
                project_id=request.project_id,
                product_id=request.product_id,
                domain=request.domain,
                target_types=["chunks"],
                top_k=max(request.max_insights * 3, 10),
            ),
            config=config,
            store=store,
            log_tool_call=False,
        )
        ids = [item["chunk_id"] for item in response.useful_chunks]
        chunks = [chunk for chunk_id in ids if (chunk := store.chunks.get(chunk_id)) is not None]
    return chunks


def _generate_candidates(chunks: list[Chunk], requested_type: str) -> list[InsightCandidate]:
    candidates: list[InsightCandidate] = []
    for index, chunk in enumerate(chunks):
        candidates.extend(_candidates_for_chunk(chunk, first_chunk=index == 0))
    candidates.extend(_lp_pattern_candidates(chunks))
    if requested_type != "auto":
        candidates = [candidate for candidate in candidates if candidate.insight_type == requested_type]
    return candidates


def _candidates_for_chunk(chunk: Chunk, *, first_chunk: bool) -> list[InsightCandidate]:
    text = _clean_text(chunk.text)
    lowered = text.lower()
    candidates: list[InsightCandidate] = []
    block_strategy_seed = is_unscored_dpro_like_market_chunk(chunk)

    def add(insight_type: str, insight_text: str, confidence: float, assumptions: list[str] | None = None) -> None:
        if block_strategy_seed and insight_type in STRATEGIC_SEED_INSIGHT_TYPES:
            return
        candidates.append(
            InsightCandidate(
                insight_type=insight_type,
                insight_text=insight_text,
                supporting_chunk_ids=[chunk.chunk_id],
                confidence=confidence,
                assumptions=assumptions or [],
                owner_questions=_owner_questions_for(insight_type),
                next_actions=_next_actions_for(insight_type),
            )
        )

    if chunk.chunk_type == "hook" or (chunk.domain == "lp" and first_chunk):
        add("hook", f"Hook: {text}", 0.75)
    if "possible usp" in lowered or " usp" in f" {lowered}":
        add("usp", _label_insight("USP", text), 0.9)
    if "core value" in lowered or "makes habit formation" in lowered or "adapts to" in lowered:
        add("product_value", _label_insight("Product value", text), 0.85)
    if "core competence" in lowered or "recovery design" in lowered:
        add("core_competence", _label_insight("Core competence", text), 0.7)
    if chunk.chunk_type == "proof" or "proof" in lowered or "users report" in lowered:
        add("proof", _label_insight("Proof", text), 0.85)
    if "common objection" in lowered or "tried habit apps" in lowered or "stopped" in lowered:
        add("objection", _label_insight("Objection", text), 0.85)
    if "miss one day" in lowered or "feel they failed" in lowered or "buying barrier" in lowered:
        add("buying_barrier", _label_insight("Buying barrier", text), 0.75)
    if "generic habit apps" in lowered or "most habit apps assume" in lowered:
        add("existing_belief", _label_insight("Existing belief", text), 0.75)
        add("buying_barrier", _label_insight("Buying barrier", text), 0.7)
        add("mental_competition", _label_insight("Mental competition", text), 0.7)
    if "possible new belief" in lowered or "not your motivation" in lowered or "need a recovery design" in lowered:
        add("new_belief", _label_insight("New belief", text), 0.85)
        add("concept_hypothesis", _label_insight("Concept hypothesis", text), 0.78)
    if "busy founders" in lowered and chunk.domain != "article_lp":
        add("n1_hint", "N1 hint: busy founders who struggle to sustain health habits.", 0.8)
        add("demand_segment", "Demand segment: busy founders seeking habit consistency without willpower dependence.", 0.7)
    if chunk.chunk_type == "cta":
        add("cta", _label_insight("CTA", text), 0.8)
    if chunk.chunk_type == "offer":
        add("offer", _label_insight("Offer", text), 0.75)
    if chunk.chunk_type == "testimonial":
        add("testimonial", _label_insight("Testimonial", text), 0.75)
    if "recovery design" in lowered and ("not your motivation" in lowered or chunk.chunk_type == "hook"):
        add("sales_writing_principle", "Sales-writing principle: reframe failure from motivation to system design.", 0.7)
        add("concept_hypothesis", "Concept hypothesis: if the N1 believes failed habits are a system-design problem, buying a recovery-design solution becomes more natural.", 0.72)
    if chunk.chunk_type == "proof" and ("users report" in lowered or "proof" in lowered):
        add("concept_proof", _label_insight("Concept proof", text), 0.78)
    if chunk.domain == "article_lp" and chunk.chunk_type in ARTICLE_LP_ATOM_TYPES:
        add(
            "sales_writing_principle",
            f"Article LP atom ({chunk.chunk_type}): use this reference rhythm as a sales-writing unit, not as standalone blog text. Evidence excerpt: {text}",
            0.68,
        )

    return candidates


def _lp_pattern_candidates(chunks: list[Chunk]) -> list[InsightCandidate]:
    lp_chunks = [chunk for chunk in chunks if chunk.domain in {"lp", "article_lp"}]
    if len(lp_chunks) < 2:
        return []
    sequence = []
    support_ids = []
    for chunk in lp_chunks[:8]:
        if chunk.chunk_type not in sequence:
            sequence.append(chunk.chunk_type)
        support_ids.append(chunk.chunk_id)
    return [
        InsightCandidate(
            insight_type="lp_pattern",
            insight_text="LP pattern: " + " -> ".join(sequence),
            supporting_chunk_ids=support_ids,
            confidence=0.7,
            assumptions=[],
            owner_questions=["Should this LP sequence be treated as the preferred structure for future creatives?"],
            next_actions=["Use search_rag and get_evidence to inspect the source LP sections before reuse."],
        )
    ]


def _find_existing_insight(existing: list[Insight], candidate: InsightCandidate) -> Insight | None:
    support = sorted(candidate.supporting_chunk_ids)
    for insight in existing:
        if (
            insight.insight_type == candidate.insight_type
            and insight.insight_text == candidate.insight_text
            and sorted(insight.supporting_chunk_ids) == support
        ):
            return insight
    return None


def _insight_summary(insight: Insight) -> dict[str, Any]:
    return {
        "insight_id": insight.insight_id,
        "insight_type": insight.insight_type,
        "insight_text": insight.insight_text,
        "supporting_chunk_ids": insight.supporting_chunk_ids,
        "confidence": insight.confidence,
        "assumptions": insight.assumptions,
    }


def _dedupe_candidates(candidates: list[InsightCandidate]) -> list[InsightCandidate]:
    seen: set[tuple[str, str, tuple[str, ...]]] = set()
    deduped: list[InsightCandidate] = []
    for candidate in candidates:
        key = (candidate.insight_type, candidate.insight_text, tuple(sorted(candidate.supporting_chunk_ids)))
        if key in seen:
            continue
        seen.add(key)
        deduped.append(candidate)
    return deduped


def _prioritize_auto_candidates(candidates: list[InsightCandidate]) -> list[InsightCandidate]:
    priority = {
        "usp": 0,
        "product_value": 1,
        "proof": 2,
        "new_belief": 3,
        "concept_hypothesis": 4,
        "concept_proof": 5,
        "demand_segment": 6,
        "n1_hint": 7,
        "hook": 8,
        "cta": 9,
        "lp_pattern": 10,
        "core_competence": 11,
        "mental_competition": 12,
        "existing_belief": 13,
        "buying_barrier": 14,
        "offer": 15,
        "sales_writing_principle": 16,
    }
    return sorted(
        candidates,
        key=lambda candidate: (
            priority.get(candidate.insight_type, 50),
            -candidate.confidence,
            candidate.insight_type,
            candidate.insight_text,
        ),
    )


def _label_insight(label: str, text: str) -> str:
    return f"{label}: {_trim_label_noise(text)}"


def _trim_label_noise(text: str) -> str:
    cleaned = _clean_text(text)
    for marker in (
        "Possible USP:",
        "Core value:",
        "Proof:",
        "Common objection:",
        "Possible new belief:",
    ):
        cleaned = cleaned.replace(marker, "").strip()
    return cleaned


def _clean_text(text: str) -> str:
    return " ".join(text.split())


def _owner_questions_for(insight_type: str) -> list[str]:
    if insight_type in {"usp", "proof", "new_belief"}:
        return [f"Can the owner confirm this {insight_type} is accurate and usable?"]
    if insight_type in {"demand_segment", "n1_hint"}:
        return ["Which concrete N1 customer should this demand hypothesis represent?"]
    if insight_type in {"concept_hypothesis", "mental_competition", "concept_proof"}:
        return ["Can the owner confirm this N1-concept hypothesis and its evidence are accurate?"]
    return []


def _next_actions_for(insight_type: str) -> list[str]:
    if insight_type == "proof":
        return ["Collect deeper quantified proof or testimonials if available."]
    if insight_type in {"usp", "new_belief", "hook"}:
        return ["Use get_evidence to inspect the supporting source before creative generation."]
    if insight_type in {"concept_hypothesis", "concept_proof"}:
        return ["Use this only after concept.data_sources are traceable to evidence."]
    return []
