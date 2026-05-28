"""Stage-specific retrieval for manga LP production learning."""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.models import Chunk
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.rag.manga_lp_learning import PROMOTE
from marketing_agentic_rag_os.rag.manga_lp_learning_curation import PROMOTE_FINAL
from marketing_agentic_rag_os.rag.search import SearchRequest, search_rag


DEFAULT_LEARNING_PROJECT_ID = "manga-lp-learning-os"
DEFAULT_LEARNING_PRODUCT_ID = "cross-project-learning"
SCRIPT_PREBRIEF_STAGE = "script_prebrief"
IMAGE2_PROMPT_PREBRIEF_STAGE = "image2_prompt_prebrief"
POST_GENERATION_QA_STAGE = "post_generation_qa"
REGENERATION_DECISION_STAGE = "regeneration_decision"
MULTILINGUAL_QA_STAGE = "multilingual_qa"
SQUAD_BEYOND_UPLOAD_PREFLIGHT_STAGE = "squad_beyond_upload_preflight"
SESSION_FINISH_LEARNING_STAGE = "session_finish_learning"

BLOCKED_RULE_CLUSTER_IDS = (
    "golden_circle.why_how_what_sequence",
    "belief_shift.n1_paradigm_shift",
    "safety.no_post_overlay_static_surfaces",
    "safety.dpro_market_observation_only",
    "safety.competitor_structure_only",
)


@dataclass(frozen=True)
class StageRetrievalQuery:
    name: str
    query: str
    domain: str
    expected_domain: str
    top_k: int = 3


@dataclass(frozen=True)
class StageRetrievalProfile:
    stage: str
    domains: tuple[str, ...]
    queries: tuple[StageRetrievalQuery, ...]
    top_k: int
    must_include_cluster_ids: tuple[str, ...]
    blocked_rule_cluster_ids: tuple[str, ...]


@dataclass(frozen=True)
class MangaLPStageRetrievalRequest:
    project_id: str
    product_id: str
    stage: str = SCRIPT_PREBRIEF_STAGE
    learning_project_id: str = DEFAULT_LEARNING_PROJECT_ID
    learning_product_id: str = DEFAULT_LEARNING_PRODUCT_ID
    allow_keyword_fallback: bool = True


@dataclass(frozen=True)
class MangaLPStageRetrievalResult:
    stage: str
    profile: dict[str, Any]
    project_scope: dict[str, str]
    learning_scope: dict[str, str]
    items: list[dict[str, Any]]
    blocked_rule_items: list[dict[str, Any]]
    query_results: list[dict[str, Any]]
    audit: dict[str, Any]


SCRIPT_PREBRIEF_PROFILE = StageRetrievalProfile(
    stage=SCRIPT_PREBRIEF_STAGE,
    domains=(
        "manga_lp_belief_shift",
        "manga_lp_script_excellence",
        "manga_lp_psychology_patterns",
        "manga_lp_sales_writing_patterns",
        "manga_lp_page_turn_hooks",
        "manga_lp_global_representation",
        "marketing_strategy",
        "manga_lp_qa_patterns",
    ),
    queries=(
        StageRetrievalQuery(
            name="golden_circle",
            query="Golden Circle WHY HOW WHAT N1 inner conflict cognition shift manga LP",
            domain="manga_lp_belief_shift",
            expected_domain="manga_lp_belief_shift",
        ),
        StageRetrievalQuery(
            name="paradigm_shift",
            query="N1 old belief new cognition paradigm shift trigger scene dialogue proof",
            domain="manga_lp_belief_shift",
            expected_domain="manga_lp_belief_shift",
        ),
        StageRetrievalQuery(
            name="gemini_script_excellence",
            query="Gemini script excellence dialogue conflict page turn CTA resistance",
            domain="manga_lp_script_excellence",
            expected_domain="manga_lp_script_excellence",
        ),
        StageRetrievalQuery(
            name="dialogue_page_rhythm",
            query="2-3 dialogue rallies one-line impact page manga LP script rhythm dialogue density",
            domain="manga_lp_script_excellence",
            expected_domain="manga_lp_script_excellence",
        ),
        StageRetrievalQuery(
            name="protagonist_contradiction_pressure",
            query="protagonist contradiction pressure event pinch social shame deadline mentor manga LP",
            domain="manga_lp_script_excellence",
            expected_domain="manga_lp_script_excellence",
        ),
        StageRetrievalQuery(
            name="psychology_drm",
            query="psychology DRM reader-state movement final resistance manga LP",
            domain="manga_lp_psychology_patterns",
            expected_domain="manga_lp_psychology_patterns",
        ),
        StageRetrievalQuery(
            name="page_turn",
            query="title call open loop next page reason manga LP",
            domain="manga_lp_page_turn_hooks",
            expected_domain="manga_lp_page_turn_hooks",
        ),
        StageRetrievalQuery(
            name="open_loop_bridge",
            query="open loop next page reason unresolved question emotional contrast proof tease CTA readiness bridge",
            domain="manga_lp_page_turn_hooks",
            expected_domain="manga_lp_page_turn_hooks",
        ),
        StageRetrievalQuery(
            name="scene_transition_map",
            query="scene transition map future flashback pinch event mentor product encounter realization CTA loop manga LP",
            domain="manga_lp_page_turn_hooks",
            expected_domain="manga_lp_page_turn_hooks",
        ),
        StageRetrievalQuery(
            name="product_education_in_dialogue",
            query="product education through dialogue misunderstanding objection demonstration contents reveal realization",
            domain="manga_lp_sales_writing_patterns",
            expected_domain="manga_lp_sales_writing_patterns",
        ),
        StageRetrievalQuery(
            name="cta_final_resistance",
            query="CTA final resistance next action regain control motivation ability prompt",
            domain="manga_lp_sales_writing_patterns",
            expected_domain="manga_lp_sales_writing_patterns",
        ),
        StageRetrievalQuery(
            name="global_representation_n1_casting",
            query="海外漫画LP 全人種網羅 target market active N1 belief gap N1主人公 global representation",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="global_representation_localized_variants",
            query="全人種 market-localized variants 主人公差分 protagonist similarity not all races in one story",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="dpro_boundary",
            query="DPro market_observation only not CVR sales revenue No.1 outcome proof",
            domain="marketing_strategy",
            expected_domain="marketing_strategy",
        ),
        StageRetrievalQuery(
            name="safety_boundaries",
            query="post-overlay forbidden competitor raw copy DPro outcome proof manga LP QA",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

IMAGE2_PROMPT_PREBRIEF_PROFILE = StageRetrievalProfile(
    stage=IMAGE2_PROMPT_PREBRIEF_STAGE,
    domains=(
        "manga_lp_visible_text",
        "manga_lp_page_craft",
        "manga_lp_page_turn_hooks",
        "manga_lp_character_continuity",
        "manga_lp_qa_patterns",
        "manga_lp_global_representation",
        "marketing_strategy",
    ),
    queries=(
        StageRetrievalQuery(
            name="script_visible_text_split",
            query="script_text visible_text speaker label production label Image2 prompt",
            domain="manga_lp_visible_text",
            expected_domain="manga_lp_visible_text",
        ),
        StageRetrievalQuery(
            name="page_craft_panel_intent",
            query="silent panel page rhythm panel intent reader state Image2 manga LP",
            domain="manga_lp_page_craft",
            expected_domain="manga_lp_page_craft",
        ),
        StageRetrievalQuery(
            name="character_availability_timeline",
            query="character bible availability timeline first allowed page guide mascot proof block Image2",
            domain="manga_lp_character_continuity",
            expected_domain="manga_lp_character_continuity",
        ),
        StageRetrievalQuery(
            name="title_call",
            query="title call curiosity benefit open loop Image2 visible text",
            domain="manga_lp_page_turn_hooks",
            expected_domain="manga_lp_page_turn_hooks",
        ),
        StageRetrievalQuery(
            name="ocr_leakage",
            query="OCR readability production label leakage generated manga panel",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="image2_provenance",
            query="Image2 provenance generated asset manifest source prompt pack",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="official_asset_role",
            query="official owned asset proof role belief shift CTA confidence",
            domain="marketing_strategy",
            expected_domain="marketing_strategy",
        ),
        StageRetrievalQuery(
            name="global_representation_diversity_not_quota",
            query="diversity_not_quota 証拠 比較 コミュニティ 利用シーン 世界観 人種カタログ化 supporting cast role",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="global_representation_market_variants",
            query="market-localized variants target markets primary reader identity 主人公差分",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="image2_safety_boundaries",
            query="Image2 complete no overlay competitor structure DPro market observation",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

POST_GENERATION_QA_PROFILE = StageRetrievalProfile(
    stage=POST_GENERATION_QA_STAGE,
    domains=(
        "manga_lp_qa_patterns",
        "manga_lp_visible_text",
        "manga_lp_page_craft",
        "manga_lp_character_continuity",
        "manga_lp_page_turn_hooks",
        "manga_lp_global_representation",
        "marketing_strategy",
    ),
    queries=(
        StageRetrievalQuery(
            name="ocr_readability",
            query="OCR readability CTA title call key copy production label leakage",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="visible_text_leakage",
            query="visible_text script_text speaker labels manuscript wrappers placeholders",
            domain="manga_lp_visible_text",
            expected_domain="manga_lp_visible_text",
        ),
        StageRetrievalQuery(
            name="silent_panel_intent",
            query="silent panel intent decorative repeated reaction atmosphere-only",
            domain="manga_lp_page_craft",
            expected_domain="manga_lp_page_craft",
        ),
        StageRetrievalQuery(
            name="full_scope_approval",
            query="final approval full page set OCR character consistency CTA checks",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="character_continuity",
            query="character continuity character bible availability timeline identity drift first allowed page",
            domain="manga_lp_character_continuity",
            expected_domain="manga_lp_character_continuity",
        ),
        StageRetrievalQuery(
            name="provenance_manifest",
            query="generated panels Image2 source assets manifest provenance audit",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="title_call_qa",
            query="title call audit curiosity benefit production labels",
            domain="manga_lp_page_turn_hooks",
            expected_domain="manga_lp_page_turn_hooks",
        ),
        StageRetrievalQuery(
            name="claim_safety",
            query="DPro market observation no outcome proof unsupported claims",
            domain="marketing_strategy",
            expected_domain="marketing_strategy",
        ),
        StageRetrievalQuery(
            name="global_representation_qa",
            query="人種・民族 広告文 直接呼びかけ ステレオタイプ 宗教記号 文化混同 QA race ethnicity direct address",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="global_representation_quota_check",
            query="diversity_not_quota 人種カタログ化 周辺人物 役割 avoid human catalog supporting cast story role",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

REGENERATION_DECISION_PROFILE = StageRetrievalProfile(
    stage=REGENERATION_DECISION_STAGE,
    domains=(
        "manga_lp_regeneration_learning",
        "manga_lp_qa_patterns",
        "manga_lp_page_craft",
        "manga_lp_visible_text",
        "manga_lp_belief_shift",
        "manga_lp_character_continuity",
        "manga_lp_sales_writing_patterns",
    ),
    queries=(
        StageRetrievalQuery(
            name="prompt_repair_loop",
            query="regeneration reason failed QA class prompt update what stays unchanged",
            domain="manga_lp_regeneration_learning",
            expected_domain="manga_lp_regeneration_learning",
        ),
        StageRetrievalQuery(
            name="failed_audit_rerun",
            query="rerun failed audit OCR provenance after regeneration",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="page_craft_failure",
            query="silent panel weak page rhythm panel intent reader state repair",
            domain="manga_lp_page_craft",
            expected_domain="manga_lp_page_craft",
        ),
        StageRetrievalQuery(
            name="character_drift_repair",
            query="character drift character bible availability timeline first allowed page regenerate",
            domain="manga_lp_character_continuity",
            expected_domain="manga_lp_character_continuity",
        ),
        StageRetrievalQuery(
            name="visible_text_repair",
            query="visible_text OCR unreadable leaked labels regenerate panel",
            domain="manga_lp_visible_text",
            expected_domain="manga_lp_visible_text",
        ),
        StageRetrievalQuery(
            name="cta_resistance_repair",
            query="CTA final resistance readiness proof safety self relevance repair",
            domain="manga_lp_sales_writing_patterns",
            expected_domain="manga_lp_sales_writing_patterns",
        ),
        StageRetrievalQuery(
            name="belief_shift_repair",
            query="Golden Circle paradigm shift old belief new cognition trigger repair",
            domain="manga_lp_belief_shift",
            expected_domain="manga_lp_belief_shift",
        ),
        StageRetrievalQuery(
            name="regeneration_safety",
            query="no post overlay competitor raw copy DPro outcome proof regeneration",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

SESSION_FINISH_LEARNING_PROFILE = StageRetrievalProfile(
    stage=SESSION_FINISH_LEARNING_STAGE,
    domains=(
        "manga_lp_session_learning",
        "manga_lp_qa_patterns",
        "marketing_strategy",
    ),
    queries=(
        StageRetrievalQuery(
            name="owner_feedback_abstraction",
            query="owner feedback concrete observation abstract_rule prompt_update qa_update next_run_prevention",
            domain="manga_lp_session_learning",
            expected_domain="manga_lp_session_learning",
        ),
        StageRetrievalQuery(
            name="promotion_gate",
            query="promote hold reject promotion_decision learning RAG evidence abstraction prompt QA reuse value",
            domain="manga_lp_session_learning",
            expected_domain="manga_lp_session_learning",
        ),
        StageRetrievalQuery(
            name="reject_safety",
            query="reject secrets private client data raw competitor dialogue DPro outcome proof post overlay persuasive copy",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="dpro_evidence_state_finish",
            query="DPro market_observation evidence_state not owned outcome proof closeout learning",
            domain="marketing_strategy",
            expected_domain="marketing_strategy",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

MULTILINGUAL_QA_PROFILE = StageRetrievalProfile(
    stage=MULTILINGUAL_QA_STAGE,
    domains=(
        "manga_lp_multilingual_qa",
        "manga_lp_visible_text",
        "manga_lp_qa_patterns",
        "manga_lp_page_turn_hooks",
        "manga_lp_belief_shift",
        "manga_lp_global_representation",
    ),
    queries=(
        StageRetrievalQuery(
            name="advertising_manga_naturalness",
            query="multilingual advertising manga naturalness localization CTA tone cultural readability",
            domain="manga_lp_multilingual_qa",
            expected_domain="manga_lp_multilingual_qa",
        ),
        StageRetrievalQuery(
            name="cta_tone",
            query="localized CTA tone politeness direct address advertising manga",
            domain="manga_lp_multilingual_qa",
            expected_domain="manga_lp_multilingual_qa",
        ),
        StageRetrievalQuery(
            name="visible_text_localization",
            query="visible_text localization OCR readability script_text speaker label",
            domain="manga_lp_visible_text",
            expected_domain="manga_lp_visible_text",
        ),
        StageRetrievalQuery(
            name="belief_shift_preservation",
            query="localized version preserves N1 belief shift Golden Circle paradigm shift",
            domain="manga_lp_belief_shift",
            expected_domain="manga_lp_belief_shift",
        ),
        StageRetrievalQuery(
            name="title_call_localization",
            query="localized title call curiosity benefit open loop",
            domain="manga_lp_page_turn_hooks",
            expected_domain="manga_lp_page_turn_hooks",
        ),
        StageRetrievalQuery(
            name="global_representation_market_variants",
            query="market-localized variants 主人公差分 primary reader identity protagonist similarity overseas manga localization",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="global_representation_sensitive_copy",
            query="人種・民族 広告文 直接呼びかけ ステレオタイプ 宗教記号 文化混同 sensitive attribute copy safety",
            domain="manga_lp_global_representation",
            expected_domain="manga_lp_global_representation",
        ),
        StageRetrievalQuery(
            name="qa_leakage",
            query="production label leakage OCR readability multilingual manga QA",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

SQUAD_BEYOND_UPLOAD_PREFLIGHT_PROFILE = StageRetrievalProfile(
    stage=SQUAD_BEYOND_UPLOAD_PREFLIGHT_STAGE,
    domains=(
        "squad_beyond_upload_ops",
        "manga_lp_qa_patterns",
        "marketing_strategy",
    ),
    queries=(
        StageRetrievalQuery(
            name="draft_upload_gate",
            query="Squad beyond draft upload gate article_uid upload_external_photos error_photo_data no publish",
            domain="squad_beyond_upload_ops",
            expected_domain="squad_beyond_upload_ops",
        ),
        StageRetrievalQuery(
            name="article_uid",
            query="article_uid concrete placeholder missing Squad beyond upload blocked",
            domain="squad_beyond_upload_ops",
            expected_domain="squad_beyond_upload_ops",
        ),
        StageRetrievalQuery(
            name="upload_mode",
            query="upload_mode external_url_draft squad_hosted_asset_import upload_external_photos derived",
            domain="squad_beyond_upload_ops",
            expected_domain="squad_beyond_upload_ops",
        ),
        StageRetrievalQuery(
            name="preview_token_hygiene",
            query="draft preview URL token hygiene no publish Squad beyond",
            domain="squad_beyond_upload_ops",
            expected_domain="squad_beyond_upload_ops",
        ),
        StageRetrievalQuery(
            name="no_post_overlay",
            query="image stack HTML hotspot no post overlay manga LP upload QA",
            domain="manga_lp_qa_patterns",
            expected_domain="manga_lp_qa_patterns",
        ),
        StageRetrievalQuery(
            name="dpro_boundary",
            query="DPro market_observation not outcome proof upload claim safety",
            domain="marketing_strategy",
            expected_domain="marketing_strategy",
        ),
    ),
    top_k=3,
    must_include_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
    blocked_rule_cluster_ids=BLOCKED_RULE_CLUSTER_IDS,
)

STAGE_RETRIEVAL_PROFILES = {
    SCRIPT_PREBRIEF_STAGE: SCRIPT_PREBRIEF_PROFILE,
    IMAGE2_PROMPT_PREBRIEF_STAGE: IMAGE2_PROMPT_PREBRIEF_PROFILE,
    POST_GENERATION_QA_STAGE: POST_GENERATION_QA_PROFILE,
    REGENERATION_DECISION_STAGE: REGENERATION_DECISION_PROFILE,
    MULTILINGUAL_QA_STAGE: MULTILINGUAL_QA_PROFILE,
    SQUAD_BEYOND_UPLOAD_PREFLIGHT_STAGE: SQUAD_BEYOND_UPLOAD_PREFLIGHT_PROFILE,
    SESSION_FINISH_LEARNING_STAGE: SESSION_FINISH_LEARNING_PROFILE,
}


def retrieve_manga_lp_stage_context(
    request: MangaLPStageRetrievalRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> MangaLPStageRetrievalResult:
    """Retrieve promoted manga LP learnings for one production stage."""

    profile = STAGE_RETRIEVAL_PROFILES.get(request.stage)
    if profile is None:
        raise ValueError(f"Unsupported manga LP retrieval stage: {request.stage}")
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        by_chunk_id: dict[str, dict[str, Any]] = {}
        query_results: list[dict[str, Any]] = []

        must_include_chunks = _promoted_chunks_by_cluster(
            metadata_store,
            request.learning_project_id,
            request.learning_product_id,
            profile.must_include_cluster_ids,
        )
        for chunk in must_include_chunks:
            _merge_item(by_chunk_id, _stage_item(chunk, retrieval_source="must_include"))

        for query in profile.queries:
            response = search_rag(
                SearchRequest(
                    query=query.query,
                    project_id=request.learning_project_id,
                    product_id=request.learning_product_id,
                    domain=query.domain,
                    top_k=query.top_k or profile.top_k,
                    allow_keyword_fallback=request.allow_keyword_fallback,
                ),
                config=runtime_config,
                store=metadata_store,
                log_tool_call=False,
            )
            query_chunk_ids: list[str] = []
            for result in response.useful_chunks:
                chunk = metadata_store.chunks.get(str(result["chunk_id"]))
                if chunk is None or not _is_promoted_final_learning(chunk):
                    continue
                item = _stage_item(
                    chunk,
                    retrieval_source=f"query:{query.name}",
                    score=result.get("score"),
                    match_type=result.get("match_type"),
                )
                _merge_item(by_chunk_id, item)
                query_chunk_ids.append(chunk.chunk_id)
            query_results.append(
                {
                    "name": query.name,
                    "query": query.query,
                    "domain": query.domain,
                    "expected_domain": query.expected_domain,
                    "result_chunk_ids": query_chunk_ids,
                    "result_count": len(query_chunk_ids),
                    "passed": bool(query_chunk_ids),
                }
            )

        items = sorted(
            by_chunk_id.values(),
            key=lambda item: (
                0 if item["cluster_id"] in profile.blocked_rule_cluster_ids else 1,
                profile.must_include_cluster_ids.index(item["cluster_id"])
                if item["cluster_id"] in profile.must_include_cluster_ids
                else 999,
                item["domain"],
                item["chunk_id"],
            ),
        )
        blocked_rule_items = [item for item in items if item["cluster_id"] in profile.blocked_rule_cluster_ids]
        audit = audit_manga_lp_stage_retrieval(profile=profile, items=items, query_results=query_results)
        return MangaLPStageRetrievalResult(
            stage=profile.stage,
            profile=_profile_dict(profile),
            project_scope={"project_id": request.project_id, "product_id": request.product_id},
            learning_scope={"project_id": request.learning_project_id, "product_id": request.learning_product_id},
            items=items,
            blocked_rule_items=blocked_rule_items,
            query_results=query_results,
            audit=audit,
        )
    finally:
        if close_store:
            metadata_store.close()


def audit_manga_lp_stage_retrieval(
    *,
    profile: StageRetrievalProfile,
    items: list[dict[str, Any]],
    query_results: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate whether required stage retrieval context is present."""

    cluster_ids = {str(item.get("cluster_id")) for item in items}
    missing_must_include = [cluster_id for cluster_id in profile.must_include_cluster_ids if cluster_id not in cluster_ids]
    missing_blocked = [cluster_id for cluster_id in profile.blocked_rule_cluster_ids if cluster_id not in cluster_ids]
    missing_query_domains = [
        result["expected_domain"]
        for result in query_results
        if not result.get("passed")
    ]
    status = "PASS"
    if missing_blocked or missing_must_include:
        status = "BLOCKED"
    elif missing_query_domains:
        status = "REVIEW"
    return {
        "status": status,
        "stage": profile.stage,
        "item_count": len(items),
        "blocked_rule_count": len([item for item in items if item.get("cluster_id") in profile.blocked_rule_cluster_ids]),
        "missing_must_include_cluster_ids": missing_must_include,
        "missing_blocked_rule_cluster_ids": missing_blocked,
        "missing_query_domains": sorted(set(missing_query_domains)),
        "query_pass_count": sum(1 for result in query_results if result.get("passed")),
        "query_count": len(query_results),
    }


def evaluate_manga_lp_stage_retrieval(
    request: MangaLPStageRetrievalRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> dict[str, Any]:
    """Run retrieval and return an eval report for the requested stage."""

    result = retrieve_manga_lp_stage_context(request, config=config, store=store)
    return {
        "status": result.audit["status"],
        "stage": result.stage,
        "project_scope": result.project_scope,
        "learning_scope": result.learning_scope,
        "audit": result.audit,
        "query_results": result.query_results,
        "blocked_rule_cluster_ids": [item["cluster_id"] for item in result.blocked_rule_items],
    }


def retrieve_all_manga_lp_stage_contexts(
    request: MangaLPStageRetrievalRequest,
    *,
    stages: list[str] | tuple[str, ...] | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> list[MangaLPStageRetrievalResult]:
    """Retrieve promoted learning context for all requested manga LP production stages."""

    stage_names = list(stages or STAGE_RETRIEVAL_PROFILES.keys())
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    try:
        results: list[MangaLPStageRetrievalResult] = []
        for stage in stage_names:
            results.append(
                retrieve_manga_lp_stage_context(
                    MangaLPStageRetrievalRequest(
                        project_id=request.project_id,
                        product_id=request.product_id,
                        stage=stage,
                        learning_project_id=request.learning_project_id,
                        learning_product_id=request.learning_product_id,
                        allow_keyword_fallback=request.allow_keyword_fallback,
                    ),
                    config=runtime_config,
                    store=metadata_store,
                )
            )
        return results
    finally:
        if close_store:
            metadata_store.close()


def evaluate_all_manga_lp_stage_retrieval(
    request: MangaLPStageRetrievalRequest,
    *,
    stages: list[str] | tuple[str, ...] | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
) -> dict[str, Any]:
    """Return a single health report across manga LP stage retrieval profiles."""

    results = retrieve_all_manga_lp_stage_contexts(request, stages=stages, config=config, store=store)
    return all_stage_retrieval_report_from_results(request=request, results=results)


def all_stage_retrieval_report_from_results(
    *,
    request: MangaLPStageRetrievalRequest,
    results: list[MangaLPStageRetrievalResult],
) -> dict[str, Any]:
    """Build an all-stage health report from already-retrieved stage contexts."""

    stage_reports = [
        {
            "status": result.audit["status"],
            "stage": result.stage,
            "project_scope": result.project_scope,
            "learning_scope": result.learning_scope,
            "audit": result.audit,
            "query_results": result.query_results,
            "blocked_rule_cluster_ids": [item["cluster_id"] for item in result.blocked_rule_items],
        }
        for result in results
    ]
    status_counts = {
        "PASS": sum(1 for item in stage_reports if item["status"] == "PASS"),
        "REVIEW": sum(1 for item in stage_reports if item["status"] == "REVIEW"),
        "BLOCKED": sum(1 for item in stage_reports if item["status"] == "BLOCKED"),
    }
    overall_status = "PASS"
    if status_counts["BLOCKED"]:
        overall_status = "BLOCKED"
    elif status_counts["REVIEW"]:
        overall_status = "REVIEW"
    return {
        "status": overall_status,
        "project_scope": {"project_id": request.project_id, "product_id": request.product_id},
        "learning_scope": {"project_id": request.learning_project_id, "product_id": request.learning_product_id},
        "stage_count": len(stage_reports),
        "stage_order": [item["stage"] for item in stage_reports],
        "pass_count": status_counts["PASS"],
        "review_count": status_counts["REVIEW"],
        "blocked_count": status_counts["BLOCKED"],
        "stages": stage_reports,
        "missing_query_domains_by_stage": {
            item["stage"]: item["audit"]["missing_query_domains"]
            for item in stage_reports
            if item["audit"]["missing_query_domains"]
        },
        "missing_must_include_cluster_ids_by_stage": {
            item["stage"]: item["audit"]["missing_must_include_cluster_ids"]
            for item in stage_reports
            if item["audit"]["missing_must_include_cluster_ids"]
        },
        "missing_blocked_rule_cluster_ids_by_stage": {
            item["stage"]: item["audit"]["missing_blocked_rule_cluster_ids"]
            for item in stage_reports
            if item["audit"]["missing_blocked_rule_cluster_ids"]
        },
    }


def write_stage_retrieval_outputs(
    *,
    result: MangaLPStageRetrievalResult,
    output_dir: Path,
) -> dict[str, str]:
    """Write local-only retrieval context and eval artifacts."""

    output_dir.mkdir(parents=True, exist_ok=True)
    paths = {
        "stage_retrieval_context": output_dir / "stage_retrieval_context.json",
        "retrieval_eval_report": output_dir / "retrieval_eval_report.json",
        "stage_retrieval_review": output_dir / "stage_retrieval_review.md",
    }
    _write_json(paths["stage_retrieval_context"], asdict(result))
    _write_json(
        paths["retrieval_eval_report"],
        {
            "status": result.audit["status"],
            "stage": result.stage,
            "project_scope": result.project_scope,
            "learning_scope": result.learning_scope,
            "audit": result.audit,
            "query_results": result.query_results,
        },
    )
    paths["stage_retrieval_review"].write_text(_review_markdown(result), encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}


def write_all_stage_retrieval_outputs(
    *,
    results: list[MangaLPStageRetrievalResult],
    report: dict[str, Any],
    output_dir: Path,
) -> dict[str, Any]:
    """Write all-stage retrieval eval artifacts and per-stage detail folders."""

    output_dir.mkdir(parents=True, exist_ok=True)
    stage_paths = {
        result.stage: write_stage_retrieval_outputs(result=result, output_dir=output_dir / result.stage)
        for result in results
    }
    paths = {
        "all_stage_retrieval_eval_report": output_dir / "all_stage_retrieval_eval_report.json",
        "all_stage_retrieval_review": output_dir / "all_stage_retrieval_review.md",
    }
    _write_json(paths["all_stage_retrieval_eval_report"], report)
    paths["all_stage_retrieval_review"].write_text(_all_stage_review_markdown(report), encoding="utf-8")
    return {
        "all_stage_retrieval_eval_report": str(paths["all_stage_retrieval_eval_report"]),
        "all_stage_retrieval_review": str(paths["all_stage_retrieval_review"]),
        "stage_outputs": stage_paths,
    }


def _promoted_chunks_by_cluster(
    store: SQLiteMetadataStore,
    project_id: str,
    product_id: str,
    cluster_ids: tuple[str, ...],
) -> list[Chunk]:
    wanted = set(cluster_ids)
    chunks = [
        chunk
        for chunk in store.chunks.list_all(project_id, product_id)
        if _is_promoted_final_learning(chunk) and str(chunk.metadata.get("cluster_id")) in wanted
    ]
    return sorted(chunks, key=lambda chunk: cluster_ids.index(str(chunk.metadata.get("cluster_id"))))


def _is_promoted_final_learning(chunk: Chunk) -> bool:
    metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}
    return metadata.get("promotion_decision") == PROMOTE and metadata.get("curation_decision") == PROMOTE_FINAL


def _stage_item(
    chunk: Chunk,
    *,
    retrieval_source: str,
    score: Any = None,
    match_type: Any = None,
) -> dict[str, Any]:
    metadata = chunk.metadata if isinstance(chunk.metadata, dict) else {}
    return {
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "project_id": chunk.project_id,
        "product_id": chunk.product_id,
        "domain": chunk.domain,
        "chunk_type": chunk.chunk_type,
        "cluster_id": str(metadata.get("cluster_id") or ""),
        "category": str(metadata.get("category") or ""),
        "rule_strength": str(metadata.get("rule_strength") or "qa_gate"),
        "blocked_if_failed": bool(metadata.get("blocked_if_failed")),
        "text": chunk.text,
        "prompt_update": str(metadata.get("prompt_update") or ""),
        "qa_update": str(metadata.get("qa_update") or ""),
        "next_run_prevention": str(metadata.get("next_run_prevention") or ""),
        "source_artifact_paths": metadata.get("source_artifact_paths", []),
        "retrieval_sources": [retrieval_source],
        "score": score,
        "match_type": match_type,
    }


def _merge_item(items: dict[str, dict[str, Any]], item: dict[str, Any]) -> None:
    existing = items.get(item["chunk_id"])
    if existing is None:
        items[item["chunk_id"]] = item
        return
    for source in item["retrieval_sources"]:
        if source not in existing["retrieval_sources"]:
            existing["retrieval_sources"].append(source)
    if existing.get("score") is None and item.get("score") is not None:
        existing["score"] = item["score"]
    if existing.get("match_type") is None and item.get("match_type") is not None:
        existing["match_type"] = item["match_type"]


def _profile_dict(profile: StageRetrievalProfile) -> dict[str, Any]:
    return {
        "stage": profile.stage,
        "domains": list(profile.domains),
        "queries": [asdict(query) for query in profile.queries],
        "top_k": profile.top_k,
        "must_include_cluster_ids": list(profile.must_include_cluster_ids),
        "blocked_rule_cluster_ids": list(profile.blocked_rule_cluster_ids),
    }


def _review_markdown(result: MangaLPStageRetrievalResult) -> str:
    lines = [
        "# Manga LP Stage Retrieval Eval",
        "",
        f"- Stage: `{result.stage}`",
        f"- Status: `{result.audit['status']}`",
        f"- Items: {result.audit['item_count']}",
        f"- BLOCKED rules: {result.audit['blocked_rule_count']}",
        f"- Missing must-include clusters: {len(result.audit['missing_must_include_cluster_ids'])}",
        f"- Query pass: {result.audit['query_pass_count']} / {result.audit['query_count']}",
        "",
        "## BLOCKED Rule Items",
        "",
    ]
    for item in result.blocked_rule_items:
        lines.append(f"- `{item['cluster_id']}` ({item['domain']}): {item['chunk_id']}")
    lines.extend(["", "## Query Results", ""])
    for query in result.query_results:
        status = "PASS" if query["passed"] else "MISS"
        lines.append(f"- `{query['name']}` {status}: {query['result_count']} chunks")
    return "\n".join(lines).rstrip() + "\n"


def _all_stage_review_markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Manga LP All-Stage Retrieval Eval",
        "",
        f"- Status: `{report['status']}`",
        f"- Stages: {report['stage_count']}",
        f"- PASS: {report['pass_count']}",
        f"- REVIEW: {report['review_count']}",
        f"- BLOCKED: {report['blocked_count']}",
        "",
        "## Stage Results",
        "",
    ]
    for item in report["stages"]:
        audit = item["audit"]
        lines.append(
            f"- `{item['stage']}`: `{item['status']}` "
            f"({audit['query_pass_count']}/{audit['query_count']} queries, "
            f"{audit['blocked_rule_count']} BLOCKED rules)"
        )
    if report["missing_query_domains_by_stage"]:
        lines.extend(["", "## Missing Query Domains", ""])
        for stage, domains in report["missing_query_domains_by_stage"].items():
            lines.append(f"- `{stage}`: {', '.join(domains)}")
    if report["missing_must_include_cluster_ids_by_stage"]:
        lines.extend(["", "## Missing Must-Include Clusters", ""])
        for stage, clusters in report["missing_must_include_cluster_ids_by_stage"].items():
            lines.append(f"- `{stage}`: {', '.join(clusters)}")
    return "\n".join(lines).rstrip() + "\n"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
