"""Rule-based missing information detection."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.evidence import _log_tool_call
from marketing_agentic_rag_os.rag.dpro_spend_weighting import is_strong_dpro_reference
from marketing_agentic_rag_os.rag.market_scoring import market_creative_score_from_chunk
from marketing_agentic_rag_os.rag.outcome_policy import learning_record_evidence_status, learning_record_validation_source


@dataclass(frozen=True)
class MissingInfoRequest:
    project_id: str
    product_id: str
    target_output: str | None = None
    domain: str | None = None


@dataclass(frozen=True)
class MissingInfoItem:
    item_type: str
    severity: str
    reason: str
    evidence_state: str
    recommended_action: str
    owner_question: str


@dataclass(frozen=True)
class MissingInfoResponse:
    missing_info: list[dict[str, Any]]
    weak_hypotheses: list[dict[str, Any]]
    missing_evidence: list[dict[str, Any]]
    missing_assets: list[dict[str, Any]]
    learning_warnings: list[dict[str, Any]]
    owner_questions: list[str]
    recommended_next_actions: list[str]
    confidence: float


def identify_missing_info(
    request: MissingInfoRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    log_tool_call: bool = True,
) -> MissingInfoResponse:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)

    try:
        response = _identify_missing_info(request, metadata_store)
        if log_tool_call:
            _log_tool_call(
                metadata_store,
                "identify_missing_info",
                asdict(request),
                {
                    "missing_count": len(response.missing_info),
                    "weak_hypothesis_count": len(response.weak_hypotheses),
                    "missing_asset_count": len(response.missing_assets),
                },
                "success",
            )
        return response
    except Exception as exc:
        if log_tool_call:
            _log_tool_call(metadata_store, "identify_missing_info", asdict(request), {"error": str(exc)}, "error")
        raise
    finally:
        if close_store:
            metadata_store.close()


def _identify_missing_info(request: MissingInfoRequest, store: SQLiteMetadataStore) -> MissingInfoResponse:
    sources = store.sources.list_all(request.project_id, request.product_id)
    chunks = store.chunks.list_all(request.project_id, request.product_id)
    insights = store.insights.list_all(request.project_id, request.product_id)
    assets = store.assets.list_all(request.project_id, request.product_id)
    outcomes = store.creative_outcomes.list_all(request.project_id, request.product_id)
    learning_records = store.learning_records.list_all(request.project_id, request.product_id)

    source_types = {source.source_type for source in sources}
    domains = {chunk.domain for chunk in chunks}
    insight_types = {insight.insight_type for insight in insights}
    chunk_types = {chunk.chunk_type for chunk in chunks}
    corpus = " ".join([chunk.text.lower() for chunk in chunks] + [insight.insight_text.lower() for insight in insights])

    missing: list[MissingInfoItem] = []
    weak: list[MissingInfoItem] = []
    missing_evidence: list[MissingInfoItem] = []
    missing_assets: list[MissingInfoItem] = []

    product_present = "markdown" in source_types or "product" in domains
    lp_present = "lp" in domains or any(source.source_type == "html" for source in sources)
    article_lp_required = request.target_output == "article_lp" or request.domain == "article_lp"
    article_lp_chunks = [chunk for chunk in chunks if chunk.domain == "article_lp"]
    article_lp_present = bool(article_lp_chunks)
    media_text_modalities = {"image_ocr", "gif_ocr", "video_ocr", "video_transcript"}
    media_text_present = any(chunk.modality in media_text_modalities for chunk in article_lp_chunks)
    style_profile_present = _article_lp_style_profile_present(article_lp_chunks, sources)
    proof_present = "proof" in chunk_types or "proof" in insight_types or "users report" in corpus
    n1_present = "n1_hint" in insight_types
    concept_present = "concept_hypothesis" in insight_types
    belief_shift_present = "existing_belief" in insight_types and "new_belief" in insight_types
    concept_data_sources_present = any(
        insight.insight_type == "concept_hypothesis" and bool(insight.supporting_chunk_ids)
        for insight in insights
    )
    unscored_dpro_like_market_present = any(_is_unscored_dpro_like_market_chunk(chunk) for chunk in chunks)
    dpro_scored_chunks = [chunk for chunk in chunks if chunk.domain == "market" and chunk.modality == "dpro_cr" and market_creative_score_from_chunk(chunk)]
    dpro_acquisition_chunks = [
        chunk
        for chunk in dpro_scored_chunks
        if is_strong_dpro_reference(_dpro_score(chunk))
        and "performance_backed_market_signal" in _dpro_score(chunk).get("classifications", [])
    ]
    strong_dpro_reference_chunks = [
        chunk
        for chunk in dpro_scored_chunks
        if is_strong_dpro_reference(_dpro_score(chunk))
    ]
    dpro_reference_funnel_chunks = [
        chunk
        for chunk in dpro_scored_chunks
        if "reference_structure_signal" in _dpro_score(chunk).get("classifications", [])
        or "acquisition_funnel_signal" in _dpro_score(chunk).get("classifications", [])
    ]

    if not lp_present:
        missing_evidence.append(_item("official_lp", "high", "No LP-like HTML/domain source is ingested.", "missing", "Ingest the official LP or a saved HTML export.", "Where is the official LP source?"))
    if not product_present:
        missing_evidence.append(_item("product_docs", "high", "No product document or product-domain chunks are ingested.", "missing", "Ingest product docs or official product copy.", "Where is the product source of truth?"))

    if not article_lp_present:
        severity = "high" if article_lp_required else "medium"
        missing_evidence.append(_item("reference_article_lp", severity, "No reference article LP source is present.", "missing", "Ingest at least one reference article LP before article LP production.", "Which article LP should be used as reference?"))
    elif article_lp_required and not media_text_present:
        missing_evidence.append(_item("media_text_ocr", "high", "Reference article LP exists, but no image/GIF/video OCR or transcript chunks are present.", "missing", "Run article-ref-rag-builder until image, GIF, and video text coverage is explicit.", "Can we OCR or transcribe all media text in the reference article LP?"))
    elif article_lp_required and not style_profile_present:
        missing_evidence.append(_item("reference_style_profile", "high", "Reference article LP exists with media text, but no HTML/CSS style profile or reference constraints are present.", "missing", "Run Reference Analyst to produce html_css_style_profile.json and reference_constraint.json before implementation.", "Can we extract the reference article's HTML/CSS style profile?"))
    missing_evidence.append(_item("competitor_lp", "medium", "No competitor LP source is present.", "missing", "Ingest competitor LP HTML or notes.", "Which competitor LP should be compared?"))

    if article_lp_required:
        if not n1_present:
            missing_evidence.append(_item("n1_concept_hypothesis", "high", "No active N1 insight is present for article LP production.", "missing", "Run N1 / Concept Strategist to choose one active N1 before article architecture.", "Who is the one active N1 this article LP should move?"))
        if not concept_present:
            missing_evidence.append(_item("concept_hypothesis", "high", "No concept hypothesis insight is present for article LP production.", "missing", "Create a concept hypothesis: the one belief that removes the N1's buying barrier.", "What should the N1 believe after reading this article LP?"))
        if not belief_shift_present:
            missing_evidence.append(_item("belief_shift", "high", "Article LP production needs both current belief and new belief evidence.", "missing", "Create existing_belief and new_belief insights from product, market, LP, or customer evidence.", "What belief is changing from before to after?"))
        if concept_present and not concept_data_sources_present:
            missing_evidence.append(_item("concept_data_sources", "high", "Concept hypothesis exists but has no supporting evidence ids.", "missing", "Attach concept.data_sources / supporting chunk ids before production.", "Which evidence proves the concept hypothesis?"))

    if not proof_present:
        missing_evidence.append(_item("proof", "high", "No proof chunk or proof insight is present.", "missing", "Add testimonials, numbers, or proof material.", "What proof can the owner provide?"))
    else:
        weak.append(_item("proof_depth_weak", "medium", "Proof exists but appears shallow or unquantified.", "partial", "Collect quantified proof, testimonials, or case details.", "Can we add numbers, names, or stronger testimonial evidence?"))

    if not assets:
        missing_assets.append(_item("owned_assets", "medium", "No owned assets are registered.", "missing", "Run owned-asset-rag-builder, pull usable official HP/LP assets, or create missing visuals with Image2.", "What owned creative assets can be reused?"))

    if "n1_hint" not in insight_types and not article_lp_required:
        weak.append(_item("n1_resolution", "medium", "No explicit N1 insight exists yet.", "weak", "Create or confirm N1 insight from customer evidence.", "Who is the concrete N1 customer?"))
    if "demand_segment" not in insight_types:
        weak.append(_item("demand_hypothesis", "medium", "No demand segment insight exists yet.", "weak", "Create a demand segment hypothesis from product and market evidence.", "Which demand should this product prioritize?"))
    if "existing_belief" not in insight_types and not article_lp_required:
        weak.append(_item("existing_belief", "medium", "No explicit existing-belief insight exists yet.", "weak", "Extract current user belief from LP/product evidence.", "What does the customer currently believe?"))
    if "buying_barrier" not in insight_types:
        weak.append(_item("buying_barrier", "medium", "No explicit buying-barrier insight exists yet.", "weak", "Extract barriers from objections and LP failure copy.", "What stops the customer from buying?"))
    if "new_belief" not in insight_types and not article_lp_required:
        weak.append(_item("new_belief", "medium", "No explicit new-belief insight exists yet.", "weak", "Create a new-belief insight from evidence.", "What should the customer believe after seeing the ad/LP?"))

    if unscored_dpro_like_market_present:
        weak.append(
            _item(
                "market_creative_score_missing",
                "medium",
                "DPro-like market JSON is present without market creative scores.",
                "partial",
                'Re-ingest saved DPro MCP JSON with ingest_kind="dpro_mcp_json" so exposure proxy, fit, and risk gates are explicit.',
                "Can we re-ingest the saved DPro MCP JSON through the DPro ingest route?",
            )
        )

    if not dpro_scored_chunks:
        weak.append(
            _item(
                "market_performance_proxy_missing",
                "medium",
                "No scored DPro performance-backed market proxy is available.",
                "missing",
                'Collect DPro acquisition creatives and ingest them with ingest_kind="dpro_mcp_json".',
                "Can we collect DPro acquisition creatives for this market?",
            )
        )
    elif not dpro_acquisition_chunks:
        weak.append(
            _item(
                "acquisition_signal_weak",
                "medium",
                "DPro market creatives exist, but acquisition/performance proxy strength is weak.",
                "weak",
                "Broaden DPro query seeds, include is_affiliate/acquisition filters, and inspect budget expansion cohorts.",
                "Which adjacent genre or product seeds should we add for stronger acquisition signal?",
            )
        )
    if dpro_scored_chunks and not dpro_reference_funnel_chunks:
        missing_evidence.append(
            _item(
                "acquisition_funnel_reference_missing",
                "medium",
                "DPro creatives are scored, but no usable LP/article-LP transition or funnel reference signal is present.",
                "partial",
                "Fetch transition URL statistics and article LP/reference text where available.",
                "Which DPro transition URLs should be fetched as article LP references?",
            )
        )
    if dpro_scored_chunks and not any(_dpro_score(chunk).get("commercial_signal_tier") in {"S", "A", "B"} for chunk in dpro_scored_chunks):
        weak.append(
            _item(
                "usable_market_signal_weak",
                "medium",
                "DPro signal exists, but commercial signal tiers are only C/D.",
                "weak",
                "Treat current DPro data as market learning only and expand collection before relying on it in a brief.",
                "Can we scan a larger DPro cohort or longer interval?",
            )
        )
    if dpro_scored_chunks and not strong_dpro_reference_chunks:
        weak.append(
            _item(
                "dpro_reference_weight_weak",
                "medium",
                "DPro data exists, but no B5+ spend-tier creative has strategy_priority_weight >= 0.3.",
                "weak",
                "Expand DPro collection or treat the current data as supplemental market observation only.",
                "Can we scan enough acquisition creatives to find B5+ high-fit DPro references?",
            )
        )

    if not outcomes:
        missing.append(_item("creative_outcome", "medium", "No creative outcomes are recorded.", "missing", "Record creative outputs and outcomes after launch.", "Which creatives have performance outcomes?"))
        missing.append(_item("outcome_data", "medium", "No outcome data is recorded.", "missing", "Add outcome metrics once available.", "What performance metrics are available?"))

    if not any("learning" in insight_type for insight_type in insight_types):
        missing.append(_item("learning", "medium", "No learning insights are recorded.", "missing", "Convert reflections/outcomes into learning insights later.", "What has been learned from past creatives?"))

    all_items = [*missing, *weak, *missing_evidence, *missing_assets]
    owner_questions = sorted({item.owner_question for item in all_items if item.owner_question})
    actions = sorted({item.recommended_action for item in all_items if item.recommended_action})
    confidence = 0.75 if chunks else 0.35

    return MissingInfoResponse(
        missing_info=[asdict(item) for item in missing],
        weak_hypotheses=[asdict(item) for item in weak],
        missing_evidence=[asdict(item) for item in missing_evidence],
        missing_assets=[asdict(item) for item in missing_assets],
        learning_warnings=_quarantined_learning_warnings(learning_records, store),
        owner_questions=owner_questions,
        recommended_next_actions=actions,
        confidence=confidence,
    )


def _item(
    item_type: str,
    severity: str,
    reason: str,
    evidence_state: str,
    recommended_action: str,
    owner_question: str,
) -> MissingInfoItem:
    return MissingInfoItem(
        item_type=item_type,
        severity=severity,
        reason=reason,
        evidence_state=evidence_state,
        recommended_action=recommended_action,
        owner_question=owner_question,
    )


def _is_unscored_dpro_like_market_chunk(chunk: Any) -> bool:
    metadata = getattr(chunk, "metadata", {}) or {}
    if not isinstance(metadata, dict):
        return False
    return bool(metadata.get("dpro_like_legacy_market") or metadata.get("market_creative_score_missing")) and "market_creative_score" not in metadata


def _dpro_score(chunk: Any) -> dict[str, Any]:
    score = market_creative_score_from_chunk(chunk)
    return score if isinstance(score, dict) else {}


def _quarantined_learning_warnings(learning_records: list[Any], store: SQLiteMetadataStore) -> list[dict[str, Any]]:
    warnings = []
    for record in learning_records:
        if getattr(record, "status", "") != "quarantined":
            continue
        evidence_status = learning_record_evidence_status(record, store)
        validation_source = learning_record_validation_source(record, store)
        warnings.append(
            {
                "learning_record_id": record.learning_record_id,
                "learning_type": record.learning_type,
                "learning_evidence_status": evidence_status,
                "outcome_validation_source": validation_source,
                "reason": _quarantined_learning_reason(record, evidence_status, validation_source),
                "recommended_action": "Attach owned outcome evidence or owner_confirmed/owned_outcome=true before re-importing as winning/losing learning.",
            }
        )
    return warnings


def _quarantined_learning_reason(record: Any, evidence_status: str, validation_source: str) -> str:
    if evidence_status == "external_market_observation_only" or validation_source == "external_market_observation_only":
        return "Learning is quarantined because its evidence is only external market observation, not owned outcome validation."
    if not getattr(record, "evidence_ids", []):
        return "Learning is quarantined because supporting evidence ids could not be resolved."
    return "Learning is quarantined because winning/losing rows require owned outcome validation."


def _article_lp_style_profile_present(article_lp_chunks: list[Any], sources: list[Any]) -> bool:
    source_ids = {chunk.source_id for chunk in article_lp_chunks}
    style_markers = (
        "html_css_style_profile",
        "style_profile",
        "reference_constraint",
        "font-size",
        "font_size",
        "cta_positions",
        "emphasis_density",
        "style_diff_report",
    )
    for chunk in article_lp_chunks:
        lowered = chunk.text.lower()
        if any(marker in lowered for marker in style_markers):
            return True
    for source in sources:
        if source.source_id not in source_ids:
            continue
        locator = f"{source.locator} {source.raw_path}".lower()
        if any(marker in locator for marker in style_markers):
            return True
    return False
