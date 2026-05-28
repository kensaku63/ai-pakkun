"""DPro market creative normalization, scoring, and ingestion."""

from __future__ import annotations

import json
import math
import re
import shutil
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig, canonical_embedding_space, validate_embedding_runtime
from marketing_agentic_rag_os.core.hashes import content_hash, file_content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import Chunk, Source
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.timestamps import utc_now
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider
from marketing_agentic_rag_os.rag.dpro_spend_weighting import (
    DPRO_SPEND_WEIGHT_FORMULA_VERSION,
    claim_policy_for_dpro_spend_signal,
    classify_dpro_spend,
    public_dpro_score_view,
    strategy_priority_weight,
)


RISK_TERMS = (
    "必ず",
    "絶対",
    "No.1",
    "NO.1",
    "成果保証",
    "売上保証",
    "確実",
    "100%",
    "治る",
    "痩せる",
    "改善保証",
)

CTA_TERMS = (
    "資料請求",
    "無料相談",
    "申込",
    "申し込み",
    "購入",
    "登録",
    "LINE",
    "line",
    "診断",
    "予約",
    "問い合わせ",
    "問合せ",
    "トライアル",
    "無料",
    "相談",
)

DIRECT_RESPONSE_TERMS = (
    "悩み",
    "課題",
    "解決",
    "限定",
    "今すぐ",
    "まずは",
    "無料",
    "キャンペーン",
    "比較",
    "事例",
    "チェック",
)

LP_URL_TERMS = ("lp", "article", "記事", "landing", "form", "entry", "apply", "reserve", "contact", "line")
demo_offer_OBJECTIVE_TERMS = (
    "demo_offer",
    "デモ住宅診断",
    "デモ診断オファー",
    "家賃そのままグレードup",
    "株式会社est group",
    "example-offer.test",
    "example-offer.test",
)
DPRO_ACQUISITION_OBJECTIVES = (
    "ACQUISITION",
    "CONVERSION",
    "CONVERSIONS",
    "LEAD",
    "LEADS",
    "LEAD_GENERATION",
    "SALES",
    "PURCHASE",
    "APP_INSTALL",
    "APP_INSTALLS",
    "獲得",
)
DPRO_AWARENESS_OBJECTIVES = (
    "AWARENESS",
    "REACH",
    "BRAND_AWARENESS",
    "認知",
)

SCORE_TYPE = "market_creative_opportunity"
SCORE_SCHEMA_VERSION = "0.3.0"
SCORE_FORMULA_VERSION = DPRO_SPEND_WEIGHT_FORMULA_VERSION
EVIDENCE_SCHEMA_VERSION = "dpro_evidence_v1"
MIN_PRODUCT_FIT_FOR_STRATEGY = 0.12
MIN_SEMANTIC_FIT_FOR_BRIEF = 0.15
MIN_RETRIEVAL_FIT_FOR_BRIEF = 0.05

RISK_MULTIPLIERS = {
    "none": 1.0,
    "low": 0.9,
    "medium": 0.75,
    "high": 0.45,
    "critical": 0.0,
}

APPEAL_AXES: dict[str, tuple[str, ...]] = {
    "list_quality": ("リスト", "名簿", "ターゲット", "精度", "抽出", "企業リスト", "lead", "list"),
    "timing_signal": ("タイミング", "今アツい", "今動いて", "検討", "intent", "signal", "シグナル"),
    "automation": ("自動", "AI", "効率", "工数", "仕組み", "automation", "auto"),
    "proof": ("実績", "証拠", "事例", "比較", "proof", "case"),
    "risk_control": ("NG", "除外", "重複", "ブランド", "炎上", "リスク", "compliance"),
    "cost_reduction": ("CPA", "費用", "コスト", "削減", "cost", "roi"),
    "sales_outsourcing": ("営業代行", "外注", "フォーム営業", "商談", "sales"),
}


@dataclass(frozen=True)
class DProIngestionResult:
    source_id: str
    project_id: str
    product_id: str
    raw_path: str
    source_ids: list[str]
    chunk_ids: list[str]
    chunk_count: int
    creative_count: int
    duplicate_source: bool
    skipped_duplicate_chunk_count: int
    embedding_provider: str
    embedding_model: str
    embedding_dim: int
    wrapper: str
    pagination: dict[str, Any]
    asset_id: str | None = None
    snapshot_run_id: str = ""
    snapshot_run: dict[str, Any] | None = None


@dataclass(frozen=True)
class DProSnapshotRun:
    run_id: str
    project_id: str
    product_id: str
    created_at: str
    query_plan: dict[str, Any]
    keyword_seeds: list[str]
    genre_seeds: list[str]
    product_ids: list[str]
    endpoint_calls: list[dict[str, Any]]
    item_count: int
    transition_url_count: int
    article_lp_count: int
    raw_payload_paths: list[str]
    pagination: dict[str, Any]
    errors: list[dict[str, Any]]


@dataclass(frozen=True)
class DProGenre:
    id: int | str
    name: str
    captured_at: str
    raw_dpro_record: dict[str, Any]


@dataclass(frozen=True)
class DProProduct:
    id: int | str
    genre_id: int | str | None
    genre_name: str
    name: str
    captured_at: str
    raw_dpro_record: dict[str, Any]


@dataclass(frozen=True)
class DProTransitionUrl:
    transition_url_id: int | str
    transition_url: str
    transition_type_id: int | str | None
    transition_type: str
    product: dict[str, Any]
    genre: dict[str, Any]
    app: dict[str, Any]
    aggregates: dict[str, Any]
    item_ids: list[str]
    raw_dpro_record: dict[str, Any]


@dataclass(frozen=True)
class DProArticleLPExtract:
    transition_url_id: int | str
    url: str
    fetch_method: str
    title: str
    description: str
    text: str
    block_sequence_pattern: list[dict[str, Any]]
    media_refs: list[dict[str, Any]]
    extracted_at: str
    status: str
    errors: list[dict[str, Any]]
    reuse_permission: str = "reference_only"


@dataclass(frozen=True)
class DProCreativeItem:
    raw_dpro_record: dict[str, Any]
    normalized_dpro_record: dict[str, Any]
    creative_text: str
    advertiser: dict[str, Any]
    product: dict[str, Any]
    genre: dict[str, Any]
    media: dict[str, Any]
    transition: dict[str, Any]
    market_metrics: dict[str, Any]
    acquisition_intent_score: float
    budget_expansion_score: float
    sustained_delivery_score: float
    direct_response_structure_score: float
    transition_quality_score: float
    performance_proxy_strength: float
    commercial_signal_tier: str
    normalization_cohort_id: str
    normalization_scope: dict[str, Any]
    not_direct_cvr_proof: bool
    proxy_reason: str


def ingest_dpro_creatives_file(
    *,
    project_id: str,
    product_id: str,
    path: str | Path,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> DProIngestionResult:
    source_path = Path(path)
    runtime_config = config or RuntimeConfig.from_env()
    validate_embedding_runtime(runtime_config, operation="ingest_dpro_mcp_json")
    payload = json.loads(source_path.read_text(encoding="utf-8"))
    raw_path = _copy_raw_payload(runtime_config, project_id, product_id, source_path)
    return ingest_dpro_creatives_payload(
        project_id=project_id,
        product_id=product_id,
        payload=payload,
        raw_path=str(raw_path),
        config=runtime_config,
        store=store,
        vector_store=vector_store,
        embedding_provider=embedding_provider,
    )


def ingest_dpro_creatives_payload(
    *,
    project_id: str,
    product_id: str,
    payload: dict[str, Any] | list[dict[str, Any]],
    raw_path: str = "dpro-mcp://tool-result",
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> DProIngestionResult:
    runtime_config = config or RuntimeConfig.from_env()
    validate_embedding_runtime(runtime_config, operation="ingest_dpro_mcp_json")
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)

    try:
        extraction = extract_dpro_creatives(payload)
        creatives = extraction["creatives"]
        if not isinstance(creatives, list):
            raise ValueError("DPro MCP payload must contain a creative list")
        if not creatives:
            wrapper = extraction.get("wrapper", "unknown")
            raise ValueError(f"DPro MCP payload did not contain creatives (wrapper={wrapper})")

        snapshot_run = _snapshot_run(
            project_id=project_id,
            product_id=product_id,
            creatives=creatives,
            raw_path=raw_path,
            pagination=extraction["pagination"],
            wrapper=extraction["wrapper"],
        )
        context = _score_context(metadata_store, project_id, product_id)
        scored = score_market_creatives(
            creatives,
            product_text=context["product_text"],
            demand_hypothesis_text=context["demand_hypothesis_text"],
            reference_article_text=context["reference_article_text"],
        )
        source_ids: list[str] = []
        chunk_ids: list[str] = []
        skipped = 0
        for item in scored:
            normalized = item["creative"]
            score = item["market_creative_score"]
            normalized_record = {key: value for key, value in normalized.items() if key != "raw"}
            dpro_creative_item = build_dpro_creative_item(normalized, score)
            evidence_metadata = dpro_evidence_metadata(normalized, score)
            creative_hash = content_hash(json.dumps(normalized["raw"], ensure_ascii=False, sort_keys=True, default=str))
            source_id = stable_id("src", "dpro_mcp_creative", project_id, product_id, normalized["creative_id"], creative_hash)
            source = metadata_store.sources.get(source_id)
            if source is None:
                source = metadata_store.sources.create(
                    Source(
                        source_id=source_id,
                        project_id=project_id,
                        product_id=product_id,
                        source_type="dpro_mcp_creative",
                        ownership="competitor",
                        locator=f"dpro://{normalized['creative_id']}",
                        raw_path=raw_path,
                        content_hash=creative_hash,
                        evidence_metadata=evidence_metadata,
                    )
                )
            chunk_hash = content_hash(f"{normalized['creative_id']}:{normalized['text']}")
            chunk_id = stable_id("chk", "dpro_mcp_creative", source.source_id, normalized["creative_id"], chunk_hash)
            evidence_refs = {
                "source_id": source.source_id,
                "creative_id": normalized["creative_id"],
                "locator": source.locator,
                "raw_path": raw_path,
                "media_refs": normalized["media_refs"],
                "snapshot_run_id": snapshot_run.run_id,
                "snapshot_run": asdict(snapshot_run),
                "score_policy": "DPro cost and cost_difference are performance-backed market proxies, not direct CV, revenue, or sales proof.",
                "usage_policy": evidence_metadata["usage_policy"],
                "reuse_permission": evidence_metadata["reuse_permission"],
                "not_direct_cvr_proof": True,
                "field_refs": [
                    {
                        "source_type": "dpro_cr",
                        "creative_id": normalized["creative_id"],
                        "field": normalized.get("creative_text_source") or "creative_text",
                        "span": _excerpt(normalized["text"], 180),
                        "basis_type": normalized.get("creative_text_quality") or "normalized_dpro_text",
                        "confidence": score.get("evidence_confidence_multiplier", 1.0),
                    }
                ],
            }
            metadata = {
                "ingest_kind": "dpro_mcp_json",
                "legacy_ingest_kind_aliases": ["dpro_mcp", "dpro"],
                "mcp_wrapper": extraction["wrapper"],
                "source_shape_detected": extraction["wrapper"],
                "creative_id": normalized["creative_id"],
                "advertiser_name": normalized["advertiser_name"],
                "product_name": normalized["product_name"],
                "genre_name": normalized["genre_name"],
                "media_type": normalized["media_type"],
                "platform": normalized["platform"],
                "cost": normalized["cost"],
                "cost_difference": normalized["cost_difference"],
                "play_count": normalized["play_count"],
                "play_count_difference": normalized["play_count_difference"],
                "digg_count": normalized["digg_count"],
                "digg_count_difference": normalized["digg_count_difference"],
                "streaming_period": normalized["streaming_period"],
                "transition_type": normalized["transition_type"],
                "transition_type_id": normalized["transition_type_id"],
                "transition_url_id": normalized["transition_url_id"],
                "transition_url": normalized["media_refs"].get("transition_url", ""),
                "production_url": normalized["media_refs"].get("media_url", ""),
                "ad_objective": normalized["ad_objective"],
                "canonical_ad_objective": normalized["canonical_ad_objective"],
                "dpro_objective_classification": normalized["dpro_objective_classification"],
                "is_affiliate": normalized["is_affiliate"],
                "creative_text": dpro_creative_item.creative_text,
                "creative_text_source": normalized["creative_text_source"],
                "creative_text_quality": normalized["creative_text_quality"],
                "advertiser": dpro_creative_item.advertiser,
                "product": dpro_creative_item.product,
                "genre": dpro_creative_item.genre,
                "media": dpro_creative_item.media,
                "transition": dpro_creative_item.transition,
                "market_metrics": dpro_creative_item.market_metrics,
                "acquisition_intent_score": dpro_creative_item.acquisition_intent_score,
                "budget_expansion_score": dpro_creative_item.budget_expansion_score,
                "sustained_delivery_score": dpro_creative_item.sustained_delivery_score,
                "direct_response_structure_score": dpro_creative_item.direct_response_structure_score,
                "transition_quality_score": dpro_creative_item.transition_quality_score,
                "performance_proxy_strength": dpro_creative_item.performance_proxy_strength,
                "commercial_signal_tier": dpro_creative_item.commercial_signal_tier,
                "dpro_spend_yen": score.get("dpro_spend_yen", 0.0),
                "dpro_spend_tier_code": score.get("dpro_spend_tier_code", ""),
                "dpro_spend_tier_label": score.get("dpro_spend_tier_label", ""),
                "dpro_reference_weight": score.get("dpro_reference_weight", 0.0),
                "strategy_priority_weight": score.get("strategy_priority_weight", 0.0),
                "public_safe_label": score.get("public_safe_label", ""),
                "claim_policy": score.get("claim_policy", {}),
                "normalization_cohort_id": dpro_creative_item.normalization_cohort_id,
                "normalization_scope": dpro_creative_item.normalization_scope,
                "not_direct_cvr_proof": True,
                "proxy_reason": dpro_creative_item.proxy_reason,
                "evidence_classifications": score.get("classifications", []),
                "evidence_metadata": evidence_metadata,
                "raw_dpro_record": normalized["raw"],
                "normalized_dpro_record": normalized_record,
                "dpro_creative_item": asdict(dpro_creative_item),
                "normalization_warnings": normalized["normalization_warnings"],
                "score_basis": score.get("basis", ""),
                "market_creative_score": score,
            }
            if (
                provider.provider_name == "gemini"
                and provider.model_name == "gemini-embedding-2"
                and provider.dimension == 3072
                and provider.schema_version == "1"
            ):
                metadata["canonical_embedding_space"] = canonical_embedding_space()
            chunk = Chunk(
                chunk_id=chunk_id,
                source_id=source.source_id,
                project_id=project_id,
                product_id=product_id,
                domain="market",
                modality="dpro_cr",
                chunk_type="hook",
                text=normalized["text"],
                score={},
                metadata=metadata,
                evidence_metadata=evidence_metadata,
                evidence_refs=evidence_refs,
                embedding_provider=provider.provider_name,
                embedding_model=provider.model_name,
                embedding_dim=provider.dimension,
                schema_version=provider.schema_version,
                content_hash=chunk_hash,
            )
            existing_chunk = metadata_store.chunks.get(chunk_id)
            if existing_chunk is None:
                stored_chunk = metadata_store.chunks.create(chunk)
            else:
                skipped += 1
                stored_chunk = replace(
                    existing_chunk,
                    score=chunk.score,
                    metadata=chunk.metadata,
                    evidence_metadata=chunk.evidence_metadata,
                    evidence_refs=chunk.evidence_refs,
                    embedding_provider=chunk.embedding_provider,
                    embedding_model=chunk.embedding_model,
                    embedding_dim=chunk.embedding_dim,
                    schema_version=chunk.schema_version,
                )
                metadata_store.chunks.update(stored_chunk)
            vector = provider.embed_text(stored_chunk.text)
            vectors.upsert_chunk_vector(
                chunk_id=stored_chunk.chunk_id,
                source_id=stored_chunk.source_id,
                project_id=project_id,
                product_id=product_id,
                domain=stored_chunk.domain,
                chunk_type=stored_chunk.chunk_type,
                text=stored_chunk.text,
                vector=vector,
                embedding_provider=stored_chunk.embedding_provider,
                embedding_model=stored_chunk.embedding_model,
                embedding_dim=stored_chunk.embedding_dim or len(vector),
                schema_version=stored_chunk.schema_version,
                content_hash=stored_chunk.content_hash,
                created_at=stored_chunk.created_at,
            )
            source_ids.append(source.source_id)
            chunk_ids.append(stored_chunk.chunk_id)

        return DProIngestionResult(
            source_id=source_ids[0] if source_ids else "",
            project_id=project_id,
            product_id=product_id,
            raw_path=raw_path,
            source_ids=source_ids,
            chunk_ids=chunk_ids,
            chunk_count=len(chunk_ids),
            creative_count=len(scored),
            duplicate_source=bool(skipped),
            skipped_duplicate_chunk_count=skipped,
            embedding_provider=provider.provider_name,
            embedding_model=provider.model_name,
            embedding_dim=provider.dimension,
            wrapper=extraction["wrapper"],
            pagination=extraction["pagination"],
            snapshot_run_id=snapshot_run.run_id,
            snapshot_run=asdict(snapshot_run),
        )
    finally:
        if close_store:
            metadata_store.close()


def extract_dpro_creatives(payload: dict[str, Any] | list[dict[str, Any]]) -> dict[str, Any]:
    if isinstance(payload, list):
        return {"creatives": payload, "pagination": {}, "wrapper": "list"}
    if not isinstance(payload, dict):
        return {"creatives": [], "pagination": {}, "wrapper": "unknown"}

    pages = payload.get("pages")
    if isinstance(pages, list):
        creatives: list[dict[str, Any]] = []
        wrappers: list[str] = []
        pagination = _pagination_meta(payload)
        for page in pages:
            extracted = extract_dpro_creatives(page)
            creatives.extend(extracted["creatives"])
            wrappers.append(extracted["wrapper"])
            pagination.update({key: value for key, value in extracted["pagination"].items() if value not in (None, "")})
        return {"creatives": creatives, "pagination": pagination, "wrapper": "pages:" + ",".join(wrappers)}

    for key in ("records", "creatives", "items", "data", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            return {"creatives": value, "pagination": _pagination_meta(payload), "wrapper": key}
        if isinstance(value, dict):
            extracted = extract_dpro_creatives(value)
            return {
                "creatives": extracted["creatives"],
                "pagination": {**_pagination_meta(payload), **extracted["pagination"]},
                "wrapper": f"{key}.{extracted['wrapper']}",
            }

    result = payload.get("result")
    if isinstance(result, dict):
        extracted = extract_dpro_creatives(result)
        return {
            "creatives": extracted["creatives"],
            "pagination": {**_pagination_meta(payload), **extracted["pagination"]},
            "wrapper": f"result.{extracted['wrapper']}",
        }

    content = payload.get("content")
    if isinstance(content, list):
        creatives: list[dict[str, Any]] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            text = block.get("text")
            if not isinstance(text, str):
                continue
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                continue
            extracted = extract_dpro_creatives(parsed)
            creatives.extend(extracted["creatives"])
        if creatives:
            return {"creatives": creatives, "pagination": _pagination_meta(payload), "wrapper": "content.text"}

    return {"creatives": [], "pagination": _pagination_meta(payload), "wrapper": "mapping"}


def score_market_creatives(
    creatives: list[dict[str, Any]],
    *,
    product_text: str = "",
    demand_hypothesis_text: str = "",
    reference_article_text: str = "",
) -> list[dict[str, Any]]:
    normalized = [_normalize_creative(creative, fallback_index=index) for index, creative in enumerate(creatives, start=1)]
    exposure_values = [max(item["cost_difference"], item["cost"], 0.0) for item in normalized]
    engagement_values = [_engagement_signal(item) for item in normalized]
    genre_scope = ",".join(sorted({item["genre_name"] for item in normalized if item["genre_name"]})) or "unknown"
    media_scope = ",".join(sorted({item["media_type"] for item in normalized if item["media_type"]})) or "unknown"
    normalization_cohort_id = stable_id("cohort", "dpro", genre_scope, media_scope, str(len(normalized)))[:24]
    normalization_scope = {
        "source": "dpro",
        "genre": genre_scope,
        "media_type": media_scope,
        "date_window": "payload_batch",
        "cohort_size": len(normalized),
    }
    axis_counts: dict[str, int] = {}
    advertiser_counts: dict[str, int] = {}
    for item in normalized:
        axes = detect_appeal_axes(item["text"])
        item["appeal_axes"] = axes
        primary_axis = axes[0] if axes else "unknown"
        item["primary_axis"] = primary_axis
        axis_counts[primary_axis] = axis_counts.get(primary_axis, 0) + 1
        advertiser = item["advertiser_name"] or "unknown"
        advertiser_counts[advertiser] = advertiser_counts.get(advertiser, 0) + 1

    scored = []
    total = max(len(normalized), 1)
    for item in normalized:
        exposure_percentile = _percentile(max(item["cost_difference"], item["cost"], 0.0), exposure_values)
        budget_expansion_score = _percentile(max(item["cost_difference"], 0.0), exposure_values)
        momentum = _momentum_score(item)
        engagement_delta = _percentile(_engagement_signal(item), engagement_values)
        recency = _recency_score(item["streaming_period"])
        evidence_quality = _evidence_quality(item)
        market_visibility_score = _clamp(
            0.35 * exposure_percentile
            + 0.20 * momentum
            + 0.15 * engagement_delta
            + 0.15 * recency
            + 0.15 * evidence_quality
        )
        acquisition_intent_score = _acquisition_intent_score(item)
        sustained_delivery_score = _sustained_delivery_score(item["streaming_period"])
        transition_quality_score = _transition_quality_score(item)
        direct_response_structure_score = _direct_response_structure_score(item)
        performance_proxy_strength = _clamp(
            0.30 * budget_expansion_score
            + 0.20 * market_visibility_score
            + 0.15 * acquisition_intent_score
            + 0.15 * sustained_delivery_score
            + 0.10 * transition_quality_score
            + 0.10 * direct_response_structure_score
        )
        commercial_signal_tier = _commercial_signal_tier(performance_proxy_strength)
        product_fit = _fit_score(item["text"], product_text)
        demand_hypothesis_fit = _fit_score(item["text"], demand_hypothesis_text or product_text)
        article_lp_transferability = _fit_score(item["text"], reference_article_text) if reference_article_text.strip() else 0.5
        semantic_fit_score = _clamp(
            0.55 * product_fit
            + 0.30 * demand_hypothesis_fit
            + 0.15 * article_lp_transferability
        )
        axis_saturation = _saturation(axis_counts.get(item["primary_axis"], 0), total)
        advertiser_saturation = _saturation(advertiser_counts.get(item["advertiser_name"] or "unknown", 0), total)
        axis_novelty_score = _clamp(1.0 - axis_saturation)
        saturation_penalty = _clamp(max(axis_saturation, advertiser_saturation))
        risk = _risk_assessment(item["text"])
        risk_multiplier = RISK_MULTIPLIERS[risk["risk_level"]]
        evidence_confidence_multiplier = _clamp(0.75 + (0.25 * evidence_quality))
        competition_multiplier = _clamp(1.0 - (0.25 * advertiser_saturation) - (0.05 * axis_saturation), lower=0.5)
        opportunity_score = _clamp(
            (market_visibility_score**0.35)
            * (semantic_fit_score**0.45)
            * (max(axis_novelty_score, 0.05) ** 0.10)
            * (evidence_quality**0.10)
            * competition_multiplier
            * risk_multiplier
            * evidence_confidence_multiplier
        )
        status = _market_creative_status(
            product_fit=product_fit,
            semantic_fit_score=semantic_fit_score,
            risk_level=risk["risk_level"],
        )
        dpro_spend_yen = item["cost"] if item["cost"] > 0 else item["cost_difference"]
        spend_signal = classify_dpro_spend(dpro_spend_yen)
        strategy_weight = strategy_priority_weight(
            dpro_reference_weight=spend_signal["dpro_reference_weight"],
            product_fit=product_fit,
            semantic_fit=semantic_fit_score,
            acquisition_intent_score=acquisition_intent_score,
            transition_quality_score=transition_quality_score,
            sustained_delivery_score=sustained_delivery_score,
            competition_multiplier=competition_multiplier,
            risk_multiplier=risk_multiplier,
            status=status,
        )
        claim_policy = claim_policy_for_dpro_spend_signal()
        score = {
            "score_type": SCORE_TYPE,
            "score_schema_version": SCORE_SCHEMA_VERSION,
            "score_formula_version": SCORE_FORMULA_VERSION,
            "normalization_cohort_id": normalization_cohort_id,
            "normalization_scope": normalization_scope,
            "market_visibility_score": round(market_visibility_score, 4),
            "performance_proxy_strength": round(performance_proxy_strength, 4),
            "commercial_signal_tier": commercial_signal_tier,
            "semantic_fit_score": round(semantic_fit_score, 4),
            "axis_novelty_score": round(axis_novelty_score, 4),
            "saturation_penalty": round(saturation_penalty, 4),
            "risk_level": risk["risk_level"],
            "risk_terms": risk["risk_terms"],
            "risk_multiplier": round(risk_multiplier, 4),
            "opportunity_score": round(opportunity_score, 4),
            "final_score": round(opportunity_score, 4),
            "dpro_spend_yen": spend_signal["dpro_spend_yen"],
            "dpro_spend_tier_code": spend_signal["dpro_spend_tier_code"],
            "dpro_spend_tier_label": spend_signal["dpro_spend_tier_label"],
            "dpro_reference_weight": spend_signal["dpro_reference_weight"],
            "dpro_reference_weight_range": spend_signal["dpro_reference_weight_range"],
            "strategy_priority_weight": strategy_weight,
            "strategy_priority_weight_range": spend_signal["strategy_priority_weight_range"],
            "strategy_priority_tier_weight": spend_signal["strategy_priority_tier_weight"],
            "internal_roas_hypothesis_band": spend_signal["internal_roas_hypothesis_band"],
            "internal_label_only": True,
            "public_safe_label": spend_signal["public_safe_label"],
            "claim_policy": claim_policy,
            "status": status,
            "usable_for_copy": status == "usable",
            "copy_reuse_allowed": False,
            "usable_for_reference_structure": status in {"usable", "copy_blocked_caution"},
            "usable_for_claim": False,
            "usable_for_market_learning": True,
            "dpro_ad_objective_raw": item["ad_objective"],
            "canonical_ad_objective": item["canonical_ad_objective"],
            "dpro_objective_classification": item["dpro_objective_classification"],
            "requires_human_review": risk["risk_level"] in {"medium", "high"},
            "evidence_confidence_multiplier": round(evidence_confidence_multiplier, 4),
            "competition_multiplier": round(competition_multiplier, 4),
            "basis": "Combines DPro market exposure proxy with product/demand semantic fit, article LP transferability, novelty, saturation, and risk gates. Cost fields are not sales proof.",
            "score_policy": "cost and cost_difference are performance-backed market proxies only; do not use them as direct CV, revenue, sales proof, or outcome guarantees.",
            "not_direct_cvr_proof": True,
            "proxy_reason": _proxy_reason(item, performance_proxy_strength, commercial_signal_tier),
            "classifications": _dpro_signal_classifications(
                item,
                acquisition_intent_score=acquisition_intent_score,
                transition_quality_score=transition_quality_score,
                performance_proxy_strength=performance_proxy_strength,
                risk_level=risk["risk_level"],
                status=status,
            ),
            "components": {
                "exposure_percentile": round(exposure_percentile, 4),
                "budget_expansion_score": round(budget_expansion_score, 4),
                "momentum": round(momentum, 4),
                "engagement_delta": round(engagement_delta, 4),
                "recency": round(recency, 4),
                "acquisition_intent_score": round(acquisition_intent_score, 4),
                "sustained_delivery_score": round(sustained_delivery_score, 4),
                "transition_quality_score": round(transition_quality_score, 4),
                "direct_response_structure_score": round(direct_response_structure_score, 4),
                "evidence_quality": round(evidence_quality, 4),
                "product_fit": round(product_fit, 4),
                "demand_hypothesis_fit_score": round(demand_hypothesis_fit, 4),
                "article_lp_transferability_score": round(article_lp_transferability, 4),
                "axis_saturation": round(axis_saturation, 4),
                "advertiser_dominance": round(advertiser_saturation, 4),
                "demand_context_source": "demand_hypothesis" if demand_hypothesis_text.strip() else "product_fallback",
                "dpro_reference_weight": spend_signal["dpro_reference_weight"],
                "strategy_priority_weight": strategy_weight,
            },
            "appeal_axes": item["appeal_axes"],
            "primary_axis": item["primary_axis"],
        }
        scored.append({"creative": item, "market_creative_score": score})
    return scored


def market_creative_score_from_chunk(chunk: Chunk | dict[str, Any]) -> dict[str, Any] | None:
    if isinstance(chunk, Chunk):
        score_payload = chunk.score
        metadata = chunk.metadata
    else:
        score_payload = chunk.get("stored_score") or chunk.get("score_payload") or chunk.get("chunk_score") or {}
        metadata = chunk.get("metadata") or {}
    if isinstance(metadata, dict):
        nested = metadata.get("market_creative_score")
        if isinstance(nested, dict):
            return nested
    if isinstance(score_payload, dict):
        nested = score_payload.get("market_creative_score")
        if isinstance(nested, dict):
            return nested
        if "final_score" in score_payload:
            return score_payload
    return None


def is_unscored_dpro_like_market_chunk(chunk: Chunk | dict[str, Any]) -> bool:
    if isinstance(chunk, Chunk):
        metadata = chunk.metadata
    else:
        metadata = chunk.get("metadata") or {}
    if not isinstance(metadata, dict):
        return False
    return bool(metadata.get("dpro_like_legacy_market") or metadata.get("market_creative_score_missing")) and market_creative_score_from_chunk(chunk) is None


def market_signal_score_for_retrieved_chunk(item: dict[str, Any]) -> float:
    if is_unscored_dpro_like_market_chunk(item):
        return 0.0
    score = market_creative_score_from_chunk(item)
    retrieval_score = _clamp(float(item.get("score") or 0.0))
    if score is None:
        return retrieval_score
    if score.get("score_type") != SCORE_TYPE:
        return retrieval_score

    product_fit = _score_component(score, "product_fit")
    semantic_fit = _clamp(float(score.get("semantic_fit_score") or 0.0))
    status = str(score.get("status") or "")
    if (
        retrieval_score < MIN_RETRIEVAL_FIT_FOR_BRIEF
        or product_fit < MIN_PRODUCT_FIT_FOR_STRATEGY
        or semantic_fit < MIN_SEMANTIC_FIT_FOR_BRIEF
        or status in {"market_learning_only", "reject_for_product_strategy", "do_not_use_for_this_brief"}
    ):
        return 0.0

    opportunity_score = _clamp(float(score.get("opportunity_score", score.get("final_score") or 0.0)))
    performance_proxy_strength = _clamp(float(score.get("performance_proxy_strength") or 0.0))
    strategy_weight = _clamp(float(score.get("strategy_priority_weight") or 0.0))
    return _clamp(
        (0.35 * strategy_weight)
        + (0.25 * opportunity_score)
        + (0.15 * performance_proxy_strength)
        + (0.15 * retrieval_score)
        + (0.10 * product_fit)
    )


def high_exposure_fit_creatives(chunks: list[Chunk], *, limit: int = 5) -> list[dict[str, Any]]:
    items = []
    for chunk in chunks:
        score = market_creative_score_from_chunk(chunk)
        if not score:
            continue
        if not score.get("usable_for_copy", False):
            continue
        if str(score.get("status") or "") in {"market_learning_only", "copy_blocked_caution", "reject_for_product_strategy", "do_not_use_for_this_brief"}:
            continue
        metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}
        items.append(
            {
                "chunk_id": chunk.chunk_id,
                "source_id": chunk.source_id,
                "opportunity_score": float(score.get("opportunity_score", score.get("final_score") or 0.0)),
                "performance_proxy_strength": float(score.get("performance_proxy_strength") or 0.0),
                "commercial_signal_tier": score.get("commercial_signal_tier", "D"),
                "dpro_spend_tier_code": score.get("dpro_spend_tier_code", ""),
                "dpro_reference_weight": float(score.get("dpro_reference_weight") or 0.0),
                "strategy_priority_weight": float(score.get("strategy_priority_weight") or 0.0),
                "public_safe_label": score.get("public_safe_label", "high_exposure_market_observation"),
                "claim_policy": score.get("claim_policy", claim_policy_for_dpro_spend_signal()),
                "classifications": score.get("classifications", []),
                "market_creative_score": public_dpro_score_view(score),
                "advertiser_name": metadata.get("advertiser_name", ""),
                "product_name": metadata.get("product_name", ""),
                "media_type": metadata.get("media_type", ""),
                "cost": metadata.get("cost"),
                "cost_difference": metadata.get("cost_difference"),
                "text": _excerpt(chunk.text, 220),
                "basis": score.get("basis", ""),
                "warning": "DPro cost and cost_difference are performance-backed market proxies only, not direct CV, revenue, or sales proof. Use structure and learning only; do not copy competitor creative text.",
            }
        )
    return sorted(items, key=lambda item: (-item["strategy_priority_weight"], -item["opportunity_score"], item["chunk_id"]))[:limit]


def top_market_creatives(chunks: list[Chunk], *, limit: int = 5) -> list[dict[str, Any]]:
    """Backward-compatible alias; new outputs should use high_exposure_fit_creatives."""
    return high_exposure_fit_creatives(chunks, limit=limit)


def detect_appeal_axes(text: str) -> list[str]:
    lowered = text.lower()
    axes = []
    for axis, terms in APPEAL_AXES.items():
        if any(term.lower() in lowered for term in terms):
            axes.append(axis)
    return axes


def _normalize_creative(creative: dict[str, Any], *, fallback_index: int) -> dict[str, Any]:
    creative_id = str(_first(creative, "creative_id", "ad_id", "item_id", "id", default=f"creative-{fallback_index}"))
    creative_text = _creative_text_with_source(creative)
    media_refs = {
        "media_url": _first(creative, "production_share_url", "production_url", "video_url", "image_url"),
        "thumbnail_url": _first(creative, "thumbnail_url", "transition_thumbnail_url"),
        "icon_url": _first(creative, "icon_url"),
        "transition_url": _first(creative, "transition_url", "transition_share_url"),
        "account_url": _first(creative, "account_url"),
    }
    media_refs = {key: value for key, value in media_refs.items() if value not in (None, "")}
    objective_classification = _classify_dpro_objective(creative, media_refs=media_refs)
    return {
        "creative_id": creative_id,
        "text": creative_text["text"],
        "creative_text_source": creative_text["source"],
        "creative_text_quality": creative_text["quality"],
        "normalization_warnings": creative_text["warnings"],
        "cost": _number(_first(creative, "cost", "spend", "total_cost", "amount_spent")),
        "cost_difference": _number(_first(creative, "cost_difference", "cost_diff", "spend_difference")),
        "play_count": _number(_first(creative, "play_count", "view_count", "views")),
        "play_count_difference": _number(_first(creative, "play_count_difference", "play_diff", "view_count_difference")),
        "digg_count": _number(_first(creative, "digg_count", "like_count", "likes")),
        "digg_count_difference": _number(_first(creative, "digg_count_difference", "like_count_difference")),
        "streaming_period": _first(creative, "streaming_period", "streaming_days", "delivery_days", "period"),
        "platform": _first(creative, "platform", "app_name", "streaming_app", "media_type", default=""),
        "advertiser_name": str(_first(creative, "advertiser_name", "account_name", "brand_name", default="")),
        "advertiser_id": _first(creative, "advertiser_id", "account_id"),
        "product_name": str(_first(creative, "product_name", "product", "brand", default="")),
        "product_id": _first(creative, "product_id"),
        "genre_name": str(_first(creative, "genre_name", default="")),
        "genre_id": _first(creative, "genre_id"),
        "media_type": str(_first(creative, "media_type", "video_type", default="")),
        "app_id": _first(creative, "app_id"),
        "app_name": _first(creative, "app_name", "streaming_app", "platform", default=""),
        "transition_type": str(_first(creative, "transition_type", default="")),
        "transition_type_id": _first(creative, "transition_type_id"),
        "transition_url_id": _first(creative, "transition_url_id"),
        "is_affiliate": _bool(_first(creative, "is_affiliate", default=False)),
        "ad_objective": objective_classification["dpro_raw_objective"],
        "canonical_ad_objective": objective_classification["canonical_objective"],
        "dpro_objective_classification": objective_classification,
        "creation_time": _first(creative, "creation_time"),
        "created_at": _first(creative, "created_at"),
        "media_refs": media_refs,
        "raw": creative,
    }


def _creative_text(creative: dict[str, Any]) -> str:
    return _creative_text_with_source(creative)["text"]


def _creative_text_with_source(creative: dict[str, Any]) -> dict[str, Any]:
    warnings: list[str] = []
    preferred_fields = (
        ("ad_all_sentence", "ad_all_sentence"),
        ("ad_start_sentence", "ad_start_sentence"),
        ("ad_sentence", "copy_field_fallback"),
        ("ad_text", "copy_field_fallback"),
        ("transcript", "copy_field_fallback"),
        ("ocr_text", "copy_field_fallback"),
        ("narration", "copy_field_fallback"),
        ("hook", "copy_field_fallback"),
        ("headline", "copy_field_fallback"),
        ("title", "copy_field_fallback"),
        ("catch_copy", "copy_field_fallback"),
        ("offer", "copy_field_fallback"),
        ("cta", "copy_field_fallback"),
    )
    for field, quality in preferred_fields:
        text = _clean_creative_text_part(creative.get(field))
        if not text:
            continue
        if field != "ad_all_sentence":
            warnings.extend(["ad_all_sentence_missing_or_blank", "creative_text_not_ad_all_sentence"])
        return {"text": text, "source": field, "quality": quality, "warnings": warnings}

    metadata_fields = (
        "product_name",
        "genre_name",
        "advertiser_name",
        "account_name",
        "brand_name",
        "transition_type",
        "app_name",
        "platform",
        "media_type",
        "ad_objective",
        "transition_url",
        "production_url",
        "production_share_url",
        "creative_id",
        "ad_id",
        "item_id",
        "id",
    )
    parts = []
    for field in metadata_fields:
        text = _clean_creative_text_part(creative.get(field))
        if text:
            parts.append(f"{field}: {text}")
    if not parts:
        parts.append("source: dpro_cr_without_text_fields")
    warnings.extend(["ad_all_sentence_missing_or_blank", "creative_text_metadata_fallback"])
    return {
        "text": "DPro CR metadata fallback | " + " | ".join(parts),
        "source": "metadata_fallback",
        "quality": "metadata_fallback",
        "warnings": warnings,
    }


def _clean_creative_text_part(value: Any) -> str:
    if value in (None, ""):
        return ""
    text = re.sub(r"\s+", " ", str(value)).strip()
    if text in {"-", "ー", "—", "なし", "無し", "null", "NULL", "None", "N/A", "n/a"}:
        return ""
    return text


def _snapshot_run(
    *,
    project_id: str,
    product_id: str,
    creatives: list[dict[str, Any]],
    raw_path: str,
    pagination: dict[str, Any],
    wrapper: str,
) -> DProSnapshotRun:
    product_ids = sorted({str(_first(item, "product_id", default="")) for item in creatives if _first(item, "product_id", default="")})
    transition_url_count = len({str(_first(item, "transition_url_id", "transition_url", default="")) for item in creatives if _first(item, "transition_url_id", "transition_url", default="")})
    article_lp_count = sum(1 for item in creatives if _looks_like_article_lp_url(str(_first(item, "transition_url", "transition_share_url", default=""))))
    run_id = stable_id("dpro_run", project_id, product_id, raw_path, wrapper, str(len(creatives)), json.dumps(pagination, sort_keys=True, default=str))
    return DProSnapshotRun(
        run_id=run_id,
        project_id=project_id,
        product_id=product_id,
        created_at=utc_now(),
        query_plan={"source": "saved_dpro_mcp_payload", "wrapper": wrapper},
        keyword_seeds=[],
        genre_seeds=sorted({str(_first(item, "genre_name", default="")) for item in creatives if _first(item, "genre_name", default="")}),
        product_ids=product_ids,
        endpoint_calls=[{"tool_or_endpoint": "dpro_mcp_saved_result", "raw_path": raw_path, "wrapper": wrapper}],
        item_count=len(creatives),
        transition_url_count=transition_url_count,
        article_lp_count=article_lp_count,
        raw_payload_paths=[raw_path],
        pagination=pagination,
        errors=[],
    )


def build_dpro_creative_item(normalized: dict[str, Any], score: dict[str, Any]) -> DProCreativeItem:
    components = score.get("components") if isinstance(score.get("components"), dict) else {}
    normalized_record = {key: value for key, value in normalized.items() if key != "raw"}
    advertiser = {
        "id": normalized.get("advertiser_id"),
        "name": normalized.get("advertiser_name", ""),
    }
    product = {
        "id": normalized.get("product_id"),
        "name": normalized.get("product_name", ""),
    }
    genre = {
        "id": normalized.get("genre_id"),
        "name": normalized.get("genre_name", ""),
    }
    media = {
        "media_type": normalized.get("media_type", ""),
        "platform": normalized.get("platform", ""),
        "app_id": normalized.get("app_id"),
        "app_name": normalized.get("app_name", ""),
        "media_refs": normalized.get("media_refs", {}),
    }
    transition = {
        "transition_type": normalized.get("transition_type", ""),
        "transition_type_id": normalized.get("transition_type_id"),
        "transition_url_id": normalized.get("transition_url_id"),
        "transition_url": normalized.get("media_refs", {}).get("transition_url", ""),
        "production_url": normalized.get("media_refs", {}).get("media_url", ""),
    }
    market_metrics = {
        "cost": normalized.get("cost", 0.0),
        "cost_difference": normalized.get("cost_difference", 0.0),
        "play_count": normalized.get("play_count", 0.0),
        "play_count_difference": normalized.get("play_count_difference", 0.0),
        "digg_count": normalized.get("digg_count", 0.0),
        "digg_count_difference": normalized.get("digg_count_difference", 0.0),
        "streaming_period": normalized.get("streaming_period"),
    }
    return DProCreativeItem(
        raw_dpro_record=normalized["raw"],
        normalized_dpro_record=normalized_record,
        creative_text=normalized["text"],
        advertiser=advertiser,
        product=product,
        genre=genre,
        media=media,
        transition=transition,
        market_metrics=market_metrics,
        acquisition_intent_score=round(float(components.get("acquisition_intent_score", 0.0)), 4),
        budget_expansion_score=round(float(components.get("budget_expansion_score", 0.0)), 4),
        sustained_delivery_score=round(float(components.get("sustained_delivery_score", 0.0)), 4),
        direct_response_structure_score=round(float(components.get("direct_response_structure_score", 0.0)), 4),
        transition_quality_score=round(float(components.get("transition_quality_score", 0.0)), 4),
        performance_proxy_strength=round(float(score.get("performance_proxy_strength", 0.0)), 4),
        commercial_signal_tier=str(score.get("commercial_signal_tier", "D")),
        normalization_cohort_id=str(score.get("normalization_cohort_id", "")),
        normalization_scope=dict(score.get("normalization_scope", {})) if isinstance(score.get("normalization_scope"), dict) else {},
        not_direct_cvr_proof=True,
        proxy_reason=str(score.get("proxy_reason", "")),
    )


def dpro_evidence_metadata(normalized: dict[str, Any], score: dict[str, Any]) -> dict[str, Any]:
    strength = float(score.get("performance_proxy_strength") or 0.0)
    tier = str(score.get("commercial_signal_tier") or _commercial_signal_tier(strength))
    objective = _objective_classification_for_item(normalized)
    canonical_objective = objective["canonical_objective"]
    if canonical_objective == "acquisition":
        evidence_kind = "dpro_acquisition_creative"
        funnel_stage = "acquisition"
    elif canonical_objective == "awareness":
        evidence_kind = "dpro_awareness_creative"
        funnel_stage = "awareness"
    else:
        evidence_kind = "dpro_market_creative"
        funnel_stage = "market_observation"
    return {
        "evidence_origin": "market_data",
        "evidence_kind": evidence_kind,
        "evidence_authority": "behavioral_market_proxy",
        "evidence_status": "observed_external_market_signal",
        "trust_tier": "B",
        "evidence_score": round(strength, 4),
        "score_formula_version": score.get("score_formula_version", SCORE_FORMULA_VERSION),
        "performance_proxy_strength": round(strength, 4),
        "commercial_signal_tier": tier,
        "dpro_spend_weight_schema_version": score.get("dpro_spend_weight_schema_version", ""),
        "dpro_spend_curve_shape": score.get("dpro_spend_curve_shape", ""),
        "dpro_spend_yen": score.get("dpro_spend_yen", 0.0),
        "dpro_spend_tier_code": score.get("dpro_spend_tier_code", ""),
        "dpro_spend_tier_label": score.get("dpro_spend_tier_label", ""),
        "dpro_reference_weight": score.get("dpro_reference_weight", 0.0),
        "strategy_priority_weight": score.get("strategy_priority_weight", 0.0),
        "public_safe_label": score.get("public_safe_label", "high_exposure_market_observation"),
        "claim_policy": score.get("claim_policy", claim_policy_for_dpro_spend_signal()),
        "captured_at": utc_now(),
        "observed_at": normalized.get("created_at") or normalized.get("creation_time") or "",
        "source_published_at": normalized.get("creation_time") or "",
        "source_owner": normalized.get("advertiser_name", ""),
        "market": "JP",
        "language": "ja",
        "channel": normalized.get("app_name") or normalized.get("platform") or "",
        "funnel_stage": funnel_stage,
        "privacy_level": "external_market_observation",
        "reuse_permission": "reference_only",
        "usage_policy": "performance_backed_market_learning",
        "not_direct_cvr_proof": True,
        "tags": list(score.get("classifications", [])),
        "quality_signals": {
            "risk_level": score.get("risk_level", "unknown"),
            "risk_terms": score.get("risk_terms", []),
            "copy_reuse_allowed": False,
        },
        "source_metadata": {
            "creative_id": normalized.get("creative_id", ""),
            "transition_url_id": normalized.get("transition_url_id"),
            "transition_type": normalized.get("transition_type", ""),
            "transition_type_id": normalized.get("transition_type_id"),
            "is_affiliate": normalized.get("is_affiliate", False),
            "ad_objective": normalized.get("ad_objective", ""),
            "canonical_ad_objective": canonical_objective,
            "dpro_objective_classification": objective,
        },
        "evidence_schema_version": EVIDENCE_SCHEMA_VERSION,
    }


def _score_context(store: SQLiteMetadataStore, project_id: str, product_id: str) -> dict[str, str]:
    chunks = store.chunks.list_all(project_id, product_id)
    insights = store.insights.list_all(project_id, product_id)
    return {
        "product_text": "\n".join(chunk.text for chunk in chunks if chunk.domain == "product"),
        "reference_article_text": "\n".join(chunk.text for chunk in chunks if chunk.domain == "article_lp"),
        "demand_hypothesis_text": "\n".join(
            insight.insight_text
            for insight in insights
            if insight.insight_type in {"demand_segment", "n1_hint", "concept_hypothesis", "new_belief", "buying_barrier"}
        ),
    }


def _first(payload: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        value = payload.get(key)
        if value not in (None, ""):
            return value
    return default


def _number(value: Any) -> float:
    if value in (None, "") or isinstance(value, bool):
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    normalized = re.sub(r"[^\d.-]", "", str(value).replace(",", ""))
    try:
        return float(normalized) if normalized else 0.0
    except ValueError:
        return 0.0


def _bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if value in (None, ""):
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "獲得", "affiliate"}


def _canonical_dpro_objective(value: Any) -> str:
    objective = str(value or "").strip()
    if not objective:
        return "unknown"
    upper = objective.upper()
    if any(term in upper for term in DPRO_ACQUISITION_OBJECTIVES) or "獲得" in objective:
        return "acquisition"
    if any(term in upper for term in DPRO_AWARENESS_OBJECTIVES) or "認知" in objective:
        return "awareness"
    return "unknown"


def _is_demo_offer_related(creative: dict[str, Any], *, media_refs: dict[str, Any] | None = None) -> bool:
    haystack = " ".join(
        str(value)
        for value in (
            creative.get("product_name"),
            creative.get("product"),
            creative.get("brand"),
            creative.get("advertiser_name"),
            creative.get("account_name"),
            creative.get("transition_url"),
            creative.get("transition_share_url"),
            creative.get("production_url"),
            creative.get("production_share_url"),
            *(media_refs or {}).values(),
        )
        if value
    ).lower()
    return any(term in haystack for term in demo_offer_OBJECTIVE_TERMS)


def _classify_dpro_objective(creative: dict[str, Any], *, media_refs: dict[str, Any] | None = None) -> dict[str, Any]:
    raw_objective = str(_first(creative, "ad_objective", "objective", default="")).strip()
    canonical = _canonical_dpro_objective(raw_objective)
    source = "dpro_ad_objective" if canonical != "unknown" else "unknown"
    review_flags: list[str] = []
    override_reasons: list[str] = []
    demo_offer_related = _is_demo_offer_related(creative, media_refs=media_refs)

    override_raw = str(_first(creative, "ad_objective_override", "objective_override", default="")).strip()
    override_reason = str(_first(creative, "ad_objective_override_reason", "objective_override_reason", default="")).strip()
    override_canonical = _canonical_dpro_objective(override_raw)

    if canonical == "unknown":
        review_flags.append("dpro_objective_missing_or_unknown")

    if demo_offer_related:
        if canonical != "acquisition":
            override_reasons.append("demo_offer_related_forced_acquisition")
        canonical = "acquisition"
        source = "demo_offer_exception"
    elif override_raw:
        if override_canonical == "unknown":
            review_flags.append("manual_override_unknown_objective")
        elif not override_reason:
            review_flags.append("manual_override_missing_reason")
        else:
            canonical = override_canonical
            source = "manual_override"
            override_reasons.append(f"manual_override:{override_reason}")

    return {
        "dpro_raw_objective": raw_objective,
        "canonical_objective": canonical,
        "source": source,
        "dpro_objective_respected": source == "dpro_ad_objective",
        "is_demo_offer_related": demo_offer_related,
        "manual_override_raw": override_raw,
        "review_flags": review_flags,
        "override_reasons": override_reasons,
    }


def _objective_classification_for_item(item: dict[str, Any]) -> dict[str, Any]:
    existing = item.get("dpro_objective_classification")
    if isinstance(existing, dict):
        return existing
    media_refs = item.get("media_refs") if isinstance(item.get("media_refs"), dict) else None
    return _classify_dpro_objective(item, media_refs=media_refs)


def _percentile(value: float, values: list[float]) -> float:
    values = sorted(float(item) for item in values if item is not None)
    if not values:
        return 0.0
    if max(values) == min(values):
        return 0.5 if value > 0 else 0.0
    below_or_equal = sum(1 for item in values if item <= value)
    return _clamp((below_or_equal - 1) / (len(values) - 1))


def _momentum_score(item: dict[str, Any]) -> float:
    ratios = []
    if item["cost"] > 0 and item["cost_difference"] > 0:
        ratios.append(min(1.0, item["cost_difference"] / item["cost"]))
    if item["play_count"] > 0 and item["play_count_difference"] > 0:
        ratios.append(min(1.0, item["play_count_difference"] / item["play_count"]))
    if item["digg_count"] > 0 and item["digg_count_difference"] > 0:
        ratios.append(min(1.0, item["digg_count_difference"] / item["digg_count"]))
    return _clamp(sum(ratios) / len(ratios)) if ratios else 0.5


def _engagement_signal(item: dict[str, Any]) -> float:
    return max(item["digg_count_difference"], item["digg_count"], 0.0)


def _recency_score(value: Any) -> float:
    days = _number(value)
    if days > 0:
        if days <= 14:
            return 1.0
        if days <= 30:
            return 0.8
        if days <= 90:
            return 0.6
        return 0.4
    if isinstance(value, str) and re.search(r"20\d{2}|current|active|配信|掲載", value, re.IGNORECASE):
        return 0.75
    return 0.5


def _evidence_quality(item: dict[str, Any]) -> float:
    score = 0.25
    if len(item["text"]) >= 20:
        score += 0.25
    if item["creative_id"]:
        score += 0.15
    if item["media_refs"]:
        score += 0.15
    if item["cost"] > 0 or item["cost_difference"] > 0:
        score += 0.2
    return _clamp(score)


def _acquisition_intent_score(item: dict[str, Any]) -> float:
    objective = _objective_classification_for_item(item)
    canonical_objective = objective["canonical_objective"]
    text = " ".join(
        str(value)
        for value in (
            item.get("text", ""),
            item.get("transition_type", ""),
            item.get("ad_objective", ""),
            item.get("media_refs", {}).get("transition_url", ""),
            item.get("media_refs", {}).get("media_url", ""),
        )
        if value
    )
    score = 0.0
    if item.get("is_affiliate"):
        score += 0.20
    if canonical_objective == "acquisition":
        score += 0.35
    if _contains_any(text, CTA_TERMS):
        score += 0.25
    if _contains_any(str(item.get("transition_type", "")), ("LP", "lp", "記事", "フォーム", "購入", "申込", "登録")):
        score += 0.10
    if item.get("media_refs", {}).get("transition_url"):
        score += 0.10
    if canonical_objective == "awareness":
        return _clamp(min(score, 0.4))
    return _clamp(score)


def _sustained_delivery_score(value: Any) -> float:
    days = _number(value)
    if days >= 90:
        return 1.0
    if days >= 30:
        return 0.85
    if days >= 14:
        return 0.65
    if days >= 7:
        return 0.45
    if days > 0:
        return 0.25
    if isinstance(value, str) and re.search(r"active|current|配信|掲載|継続|運用", value, re.IGNORECASE):
        return 0.6
    return 0.35


def _transition_quality_score(item: dict[str, Any]) -> float:
    media_refs = item.get("media_refs", {}) if isinstance(item.get("media_refs"), dict) else {}
    transition_url = str(media_refs.get("transition_url") or "")
    production_url = str(media_refs.get("media_url") or "")
    transition_type = str(item.get("transition_type") or "")
    score = 0.0
    if transition_url:
        score += 0.35
    if item.get("transition_url_id"):
        score += 0.15
    if _looks_like_article_lp_url(transition_url):
        score += 0.20
    elif _contains_any(transition_url, LP_URL_TERMS) or _contains_any(transition_type, ("LP", "lp", "記事", "フォーム")):
        score += 0.15
    if production_url:
        score += 0.10
    if item.get("transition_type_id") or transition_type:
        score += 0.10
    if _contains_any(f"{transition_url} {transition_type}", CTA_TERMS):
        score += 0.10
    return _clamp(score)


def _direct_response_structure_score(item: dict[str, Any]) -> float:
    text = str(item.get("text") or "")
    score = 0.0
    if _contains_any(text, CTA_TERMS):
        score += 0.35
    if _contains_any(text, DIRECT_RESPONSE_TERMS):
        score += 0.25
    if item.get("product_name") and str(item.get("product_name")) in text:
        score += 0.15
    if re.search(r"(なぜ|理由|方法|チェック|診断|比較|事例|限定|無料)", text, re.IGNORECASE):
        score += 0.15
    if item.get("cost_difference", 0) > 0 or item.get("cost", 0) > 0:
        score += 0.10
    return _clamp(score)


def _commercial_signal_tier(strength: float) -> str:
    if strength >= 0.90:
        return "S"
    if strength >= 0.80:
        return "A"
    if strength >= 0.65:
        return "B"
    if strength >= 0.45:
        return "C"
    return "D"


def _dpro_signal_classifications(
    item: dict[str, Any],
    *,
    acquisition_intent_score: float,
    transition_quality_score: float,
    performance_proxy_strength: float,
    risk_level: str,
    status: str,
) -> list[str]:
    objective = _objective_classification_for_item(item)
    canonical_objective = objective["canonical_objective"]
    classifications = ["general_market_exposure_signal"]
    if canonical_objective == "acquisition":
        classifications.append("dpro_objective_acquisition")
    elif canonical_objective == "awareness":
        classifications.append("dpro_objective_awareness")
    else:
        classifications.append("dpro_objective_unknown")
    if performance_proxy_strength >= 0.45:
        classifications.append("performance_backed_market_signal")
    if canonical_objective == "acquisition" and acquisition_intent_score >= 0.45:
        classifications.append("acquisition_funnel_signal")
    if transition_quality_score >= 0.45:
        classifications.append("reference_structure_signal")
    if status in {"market_learning_only", "copy_blocked_caution", "reject_for_product_strategy", "do_not_use_for_this_brief"}:
        classifications.append("market_learning_only")
    if risk_level in {"medium", "high", "critical"} or _contains_any(str(item.get("text") or ""), RISK_TERMS):
        classifications.append("copy_reuse_forbidden")
    return sorted(set(classifications))


def _proxy_reason(item: dict[str, Any], strength: float, tier: str) -> str:
    return (
        "DPro shows external acquisition-market budget behavior and delivery metadata "
        f"(tier={tier}, strength={round(strength, 4)}). Treat as commercial traction proxy, not direct CVR/CPA/revenue proof."
    )


def _contains_any(text: str, terms: tuple[str, ...]) -> bool:
    lowered = text.lower()
    return any(term.lower() in lowered for term in terms)


def _looks_like_article_lp_url(url: str) -> bool:
    lowered = url.lower()
    return bool(lowered and ("article" in lowered or "記事" in lowered or "lp" in lowered or "landing" in lowered))


def _fit_score(creative_text: str, context_text: str) -> float:
    if not context_text.strip():
        return 0.5
    creative_tokens = _tokens(creative_text)
    context_tokens = _tokens(context_text)
    if not creative_tokens or not context_tokens:
        return 0.05
    overlap = creative_tokens.intersection(context_tokens)
    if not overlap:
        return 0.05
    return _clamp((2 * len(overlap)) / (len(creative_tokens) + len(context_tokens)) * 3.0)


def _tokens(text: str) -> set[str]:
    lowered = text.lower()
    tokens = set(re.findall(r"[a-z0-9]{2,}|[ぁ-んァ-ヶ一-龠ー]{2,}", lowered))
    for run in re.findall(r"[ぁ-んァ-ヶ一-龠ー]{3,}", lowered):
        for size in (2, 3):
            tokens.update(run[index : index + size] for index in range(0, max(len(run) - size + 1, 0)))
    return {token for token in tokens if token not in {"する", "です", "ます", "こと", "ため", "から", "この", "その"}}


def _saturation(count: int, total: int) -> float:
    if total <= 1 or count <= 1:
        return 0.0
    return _clamp((count - 1) / max(total - 1, 1))


def _risk_assessment(text: str) -> dict[str, Any]:
    lowered = text.lower()
    hits = [term for term in RISK_TERMS if term.lower() in lowered]
    critical_terms = {"必ず", "絶対", "No.1", "NO.1", "成果保証", "売上保証", "100%", "改善保証"}
    if any(term in critical_terms for term in hits) or len(hits) >= 4:
        level = "critical"
    elif len(hits) == 3:
        level = "high"
    elif len(hits) == 2:
        level = "medium"
    elif len(hits) == 1:
        level = "low"
    else:
        level = "none"
    return {"risk_level": level, "risk_terms": hits}


def _market_creative_status(*, product_fit: float, semantic_fit_score: float, risk_level: str) -> str:
    if risk_level == "critical":
        return "market_learning_only"
    if product_fit < MIN_PRODUCT_FIT_FOR_STRATEGY:
        return "reject_for_product_strategy"
    if semantic_fit_score < MIN_SEMANTIC_FIT_FOR_BRIEF:
        return "do_not_use_for_this_brief"
    if risk_level == "high":
        return "copy_blocked_caution"
    return "usable"


def _score_component(score: dict[str, Any], key: str) -> float:
    components = score.get("components") if isinstance(score.get("components"), dict) else {}
    value = components.get(key, score.get(key))
    return _clamp(float(value or 0.0))


def _pagination_meta(payload: dict[str, Any]) -> dict[str, Any]:
    keys = ("next", "next_cursor", "cursor", "next_page", "next_page_token", "nextPageToken", "has_more", "total", "total_count", "count", "page", "query_params")
    return {key: payload[key] for key in keys if key in payload and payload[key] not in (None, "")}


def _copy_raw_payload(config: RuntimeConfig, project_id: str, product_id: str, path: Path) -> Path:
    source_hash = file_content_hash(path)
    raw_dir = config.raw_dir / _safe_path_part(project_id) / _safe_path_part(product_id) / "dpro" / source_hash[:16]
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / path.name
    shutil.copy2(path, destination)
    return destination


def _safe_path_part(value: str) -> str:
    return "".join(character if character.isalnum() or character in {"-", "_"} else "_" for character in value)


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")


def _excerpt(text: str, limit: int) -> str:
    normalized = " ".join(text.split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 3] + "..."


def _clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    if math.isnan(value):
        return lower
    return max(lower, min(upper, float(value)))
