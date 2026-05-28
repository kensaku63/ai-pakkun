"""Curate manga LP Learning RAG harvest candidates.

This module compresses noisy dry-run promote candidates into a smaller,
human-reviewable set of final promote candidates. It does not ingest into RAG.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
from typing import Any

from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.rag.manga_lp_learning import HOLD, PROMOTE, REJECT, promoted_learning_chunk


PROMOTE_FINAL = "promote_final"
CURATION_SCHEMA_VERSION = "manga-lp-learning-curation-v1"


@dataclass(frozen=True)
class CurationRule:
    cluster_id: str
    category: str
    keywords: tuple[str, ...]
    event_type: str
    stage: str
    suggested_domain: str
    suggested_chunk_type: str
    abstract_rule: str
    prompt_update: str
    qa_update: str
    next_run_prevention: str
    priority: int = 50


@dataclass(frozen=True)
class CuratedLearningCandidate:
    curated_id: str
    cluster_id: str
    category: str
    final_decision: str
    decision_reason: str
    input_event_ids: list[str]
    merged_count: int
    source_paths: list[str]
    evidence_refs: list[str]
    representative_observations: list[str]
    event_type: str
    stage: str
    suggested_domain: str
    suggested_chunk_type: str
    abstract_rule: str
    prompt_update: str
    qa_update: str
    next_run_prevention: str
    scores: dict[str, int]
    safety_flags: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MangaLPLearningCurationResult:
    curated_candidates: list[dict[str, Any]]
    merge_groups: list[dict[str, Any]]
    promote_final_preview: list[dict[str, Any]]
    hold_after_curation: list[dict[str, Any]]
    reject_after_curation: list[dict[str, Any]]
    curation_report: dict[str, Any]
    output_paths: dict[str, str]


CURATION_RULES: tuple[CurationRule, ...] = (
    CurationRule(
        cluster_id="gemini_script_excellence.role_and_brief",
        category="gemini_script_excellence",
        keywords=("gemini", "cmo", "drm", "sales writer", "脚本ドクター", "script excellence"),
        event_type="script_revision",
        stage="script",
        suggested_domain="manga_lp_script_excellence",
        suggested_chunk_type="script_excellence_rule",
        abstract_rule="Treat Gemini as the manga LP script excellence engine: it should carry CMO judgment, psychology-aware DRM sales writing, and manga screenwriting responsibility through dialogue, conflict, foreshadowing, payoff, and CTA resistance.",
        prompt_update="Before asking Gemini for a manga LP script, provide the N1 belief shift, source hierarchy, psychology/DRM requirements, page roles, Image2 visible-text constraints, and require dialogue that makes the reader feel there is no good reason to delay the next action.",
        qa_update="Reject Gemini output that is merely explanatory, lacks scene-level conflict, weak dialogue, page-turn pull, or fails to move the N1 from old belief to new cognition before CTA.",
        next_run_prevention="Build the Gemini instruction sheet from strategy context and promoted learning before any Image2 page prompt work, then run script-excellence QA before visual production.",
        priority=45,
    ),
    CurationRule(
        cluster_id="golden_circle.why_how_what_sequence",
        category="golden_circle",
        keywords=("golden circle", "why -> how -> what", "why/how/what", "why_how_what"),
        event_type="script_revision",
        stage="script",
        suggested_domain="manga_lp_belief_shift",
        suggested_chunk_type="belief_shift_strategy",
        abstract_rule="A manga LP should move in Golden Circle order: WHY begins from the N1's inner conflict, HOW explains mechanism/proof, and WHAT presents the offer or CTA after cognition shifts.",
        prompt_update="Require every page to carry golden_circle_role, why_message, how_message, or what_message, and ask Gemini to verify the total order before final script delivery.",
        qa_update="Block scripts where product/CTA appears before WHY/HOW have made the reader feel seen and safe.",
        next_run_prevention="Run Golden Circle sequence QA before Image2 prompt finalization.",
        priority=11,
    ),
    CurationRule(
        cluster_id="belief_shift.n1_paradigm_shift",
        category="belief_shift",
        keywords=("paradigm", "パラダイム", "new cognition", "新認知", "belief shift", "旧認知", "desired new cognition"),
        event_type="strategy_revision",
        stage="script",
        suggested_domain="manga_lp_belief_shift",
        suggested_chunk_type="belief_shift_strategy",
        abstract_rule="The script needs an explicit N1 paradigm shift: old belief, new cognition, and the scene/proof/dialogue that flips the reader's internal model.",
        prompt_update="Ask Gemini to output paradigm_shift_before, paradigm_shift_after, and paradigm_shift_trigger for the turning pages.",
        qa_update="Block scripts that explain features but never show the N1's belief changing.",
        next_run_prevention="Confirm the paradigm-shift trigger before generating title call, proof pages, or CTA pages.",
        priority=12,
    ),
    CurationRule(
        cluster_id="page_turn.title_call_curiosity",
        category="page_turn_hooks",
        keywords=("title_call", "title-call", "タイトルコール", "curiosity", "page 2", "読み始める"),
        event_type="script_revision",
        stage="script",
        suggested_domain="manga_lp_page_turn_hooks",
        suggested_chunk_type="page_turn_rule",
        abstract_rule="A manga LP title call must create curiosity plus reader benefit strong enough to make page 2 feel necessary.",
        prompt_update="Generate title-call candidates as Image2-visible text, then select one that names the reader's tension and opens a loop.",
        qa_update="Audit title calls for curiosity, benefit, no production labels, and no HTML/CSS text fallback.",
        next_run_prevention="Run title_call_audit before panel generation proceeds beyond the opening.",
        priority=13,
    ),
    CurationRule(
        cluster_id="page_turn.open_loop_bridge",
        category="page_turn_hooks",
        keywords=("open loop", "page ending", "next page", "続きを読む", "closing_hook", "micro-hook"),
        event_type="script_revision",
        stage="script",
        suggested_domain="manga_lp_page_turn_hooks",
        suggested_chunk_type="page_turn_rule",
        abstract_rule="Every non-final manga LP page should earn the next scroll with an open loop, unresolved question, emotional contrast, proof tease, or CTA-readiness bridge.",
        prompt_update="Ask Gemini to provide open_loop and next_page_reason for each non-final page.",
        qa_update="Flag page endings that simply stop, repeat the prior beat, or move to CTA without emotional/logic handoff.",
        next_run_prevention="Review page-turn coverage before Image2 page prompts are batched.",
        priority=25,
    ),
    CurationRule(
        cluster_id="page_craft.silent_panel_intent",
        category="silent_panel_page_craft",
        keywords=("silent panel", "low-text", "textless", "silence_reason", "無言コマ", "沈黙"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_page_craft",
        suggested_chunk_type="page_craft_rule",
        abstract_rule="Silent or low-text panels are allowed only when they visibly move emotion, proof, suspense, transition, foreshadow/payoff, or CTA readiness.",
        prompt_update="For every silent panel, include a silence_reason and visible visual job; otherwise add text, merge, delete, or reframe the panel.",
        qa_update="Block silent panels that are decorative, repeated reactions, generic laptop-watching, or atmosphere-only.",
        next_run_prevention="Run silent_panel_intent_audit before final Image2 prompt dispatch.",
        priority=14,
    ),
    CurationRule(
        cluster_id="page_craft.page_rhythm_density",
        category="silent_panel_page_craft",
        keywords=("page rhythm", "single_large_panel", "over-fragmented", "panel count", "one-line", "1行", "コマ割り"),
        event_type="owner_feedback",
        stage="page_plan",
        suggested_domain="manga_lp_page_craft",
        suggested_chunk_type="page_craft_rule",
        abstract_rule="Page rhythm should follow information density and emotion: one feeling often needs one large panel, while reports or chaotic turns may need multiple beats.",
        prompt_update="Ask Gemini and Image2 prompt assembly to choose page_rhythm before visual prompting rather than forcing a fixed panel count.",
        qa_update="Flag over-fragmented emotional pages and under-staged information-heavy pages.",
        next_run_prevention="Record page_rhythm and intent in panel_intent_map before image generation.",
        priority=15,
    ),
    CurationRule(
        cluster_id="page_craft.panel_intent_map",
        category="silent_panel_page_craft",
        keywords=("panel_intent", "intent_label", "reader_state_delta", "previous_next_bridge", "panel manifest"),
        event_type="qa_failure",
        stage="page_plan",
        suggested_domain="manga_lp_page_craft",
        suggested_chunk_type="page_craft_rule",
        abstract_rule="Every page or internal panel needs an explicit story job: intent_label, reader_state_delta, and previous/next bridge.",
        prompt_update="Require panel_intent fields before Image2 prompt assembly so visual detail follows the reader-state job.",
        qa_update="Flag panels without intent, reader-state movement, or bridge into the next beat.",
        next_run_prevention="Treat panel_intent_map as a pre-Image2 artifact, not an after-the-fact explanation.",
        priority=16,
    ),
    CurationRule(
        cluster_id="text.script_text_visible_text_split",
        category="visible_text_script_text",
        keywords=("script_text", "visible_text", "speaker label", "production label", "manuscript", "quote", "話者", "制作ラベル", "引用記号"),
        event_type="script_revision",
        stage="image2_prompt",
        suggested_domain="manga_lp_visible_text",
        suggested_chunk_type="visible_text_rule",
        abstract_rule="Keep script_text as the canonical script and visible_text as reader-facing Image2 text with speaker labels, manuscript wrappers, and production labels removed.",
        prompt_update="Separate script_text and visible_text before Image2; visible_text should contain only text meant to appear in the panel.",
        qa_update="OCR-check panels for leaked speaker labels, narrator labels, prompt-only directions, manuscript quote wrappers, and placeholders.",
        next_run_prevention="Run visible_text_normalization_report before generating panels.",
        priority=17,
    ),
    CurationRule(
        cluster_id="text.ocr_readability_and_leakage",
        category="visible_text_script_text",
        keywords=("ocr", "readability", "visible label", "leakage", "誤字", "文字可読性", "ラベル漏れ"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_qa_patterns",
        suggested_chunk_type="failure_pattern",
        abstract_rule="Image2 manga panels need OCR/readability QA for key copy, CTA, title call, and production-label leakage before approval.",
        prompt_update="If OCR finds unreadable or leaked reader text, regenerate the panel rather than repairing persuasive text with post-overlay.",
        qa_update="Keep generated-image-ocr and visible_label_leakage_audit as approval gates.",
        next_run_prevention="After any regeneration, rerun OCR and leakage audits against the latest assets.",
        priority=18,
    ),
    CurationRule(
        cluster_id="character.availability_and_continuity",
        category="character_continuity",
        keywords=("character_availability", "character consistency", "character identity", "mascot", "first allowed", "キャラ", "登場前", "一貫性"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_character_continuity",
        suggested_chunk_type="character_continuity_rule",
        abstract_rule="Character continuity needs a character bible and availability timeline; named characters, mascots, AI agents, and proof blocks must not appear before their story entrance.",
        prompt_update="Give Image2 prompts the locked character bible and first-allowed page constraints for every named visual entity.",
        qa_update="Block identity drift and pre-entrance appearances unless explicit foreshadowing is documented.",
        next_run_prevention="Create character_availability_timeline.json before production pages.",
        priority=19,
    ),
    CurationRule(
        cluster_id="safety.no_post_overlay_static_surfaces",
        category="safety_boundary",
        keywords=("post-overlay", "html/css", "pillow", "svg", "canvas", "後入れ", "inside image", "transparent cta hotspot"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_qa_patterns",
        suggested_chunk_type="safety_boundary_rule",
        abstract_rule="Static manga LP panels must be Image2-complete: persuasive copy, speech bubbles, CTA, and key text belong inside generated images, not post-generation overlays.",
        prompt_update="Put reader-facing copy and CTA into Image2 prompt fields; use HTML/CSS only for image stack, hotspots, responsive layout, and footer/legal display.",
        qa_update="Block visible persuasive post-overlays and require no_image_overlay_report.",
        next_run_prevention="If text is wrong or missing, regenerate the image instead of adding copy afterward.",
        priority=20,
    ),
    CurationRule(
        cluster_id="safety.dpro_market_observation_only",
        category="safety_boundary",
        keywords=("dpro", "market_observation", "cvr", "sales proof", "sales revenue", "revenue", "no.1", "成果証明", "成果保証", "売上証明"),
        event_type="strategy_revision",
        stage="strategy",
        suggested_domain="marketing_strategy",
        suggested_chunk_type="evidence_boundary_rule",
        abstract_rule="DPro and competitor-market signals are market_observation only; they can shape hypotheses but cannot prove CVR, sales, revenue, No.1, or outcomes.",
        prompt_update="When referencing DPro, frame it as market observation, structure, objection, hook, or evidence-hypothesis input.",
        qa_update="Block any script, visible text, or CTA that treats DPro proxy metrics as outcome proof.",
        next_run_prevention="Keep evidence_state visible in strategy briefs and claim-safety audits.",
        priority=21,
    ),
    CurationRule(
        cluster_id="safety.competitor_structure_only",
        category="safety_boundary",
        keywords=("competitor", "競合", "raw script", "生台詞", "生コピー", "copy headlines", "copy cta", "respectful_reuse"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_qa_patterns",
        suggested_chunk_type="safety_boundary_rule",
        abstract_rule="Competitor/reference material may inform structure, role, market tension, and objection patterns only; raw wording, scenes, offers, and CTA labels must not be copied.",
        prompt_update="Pass only abstract reuse rules and source_pattern_roles into prompts, never competitor dialogue or CTA wording.",
        qa_update="Run respectful reuse and similarity audits before approval.",
        next_run_prevention="Keep reuse_transform and anti_copy_constraints in panel_manifest.",
        priority=22,
    ),
    CurationRule(
        cluster_id="squad_beyond.draft_upload_gate",
        category="squad_beyond_upload_ops",
        keywords=("squad beyond", "article_uid", "upload_external_photos", "error_photo_data", "draft", "publish", "mcp auth"),
        event_type="upload_ops",
        stage="upload",
        suggested_domain="squad_beyond_upload_ops",
        suggested_chunk_type="upload_operation_rule",
        abstract_rule="Squad beyond work is a separate draft-upload gate: verify live MCP auth, concrete article_uid, upload_external_photos, error_photo_data, and no publish.",
        prompt_update="Do not treat upload readiness as creative approval; prepare a separate upload gate artifact.",
        qa_update="Block upload when auth is unverified, article_uid is placeholder/missing, image externalization is unplanned, or publish is requested implicitly.",
        next_run_prevention="Create squad_beyond_mcp_upload_gate.json before any upload attempt.",
        priority=23,
    ),
    CurationRule(
        cluster_id="multilingual.advertising_manga_naturalness",
        category="multilingual_qa",
        keywords=("multilingual", "localization", "translation", "多言語", "翻訳", "cta tone", "cultural"),
        event_type="multilingual_qa",
        stage="localization",
        suggested_domain="manga_lp_multilingual_qa",
        suggested_chunk_type="localization_rule",
        abstract_rule="Localized manga LP variants should be judged as advertising manga, not literal translation.",
        prompt_update="Ask localization work to preserve CTA intent, tone, reader-state movement, and panel readability rather than word-for-word phrasing.",
        qa_update="Check CTA politeness, cultural naturalness, side-by-side readability, and whether the localized version still sells naturally.",
        next_run_prevention="Create multilingual_comparison_qa_report.json for localized variants.",
        priority=24,
    ),
    CurationRule(
        cluster_id="regeneration.prompt_repair_loop",
        category="qa_patterns",
        keywords=("regeneration", "regenerate", "rerun", "force-panels", "再生成", "再プロンプト"),
        event_type="regeneration",
        stage="regeneration",
        suggested_domain="manga_lp_regeneration_learning",
        suggested_chunk_type="regeneration_rule",
        abstract_rule="Regeneration should be driven by a named failure class and prompt/QA repair, not by vague dissatisfaction.",
        prompt_update="When regenerating, include the failed QA class, intended reader-state repair, and what must stay unchanged.",
        qa_update="Rerun the specific failed audit plus OCR/provenance checks after regeneration.",
        next_run_prevention="Record regeneration_reason and prompt_update before each rerun.",
        priority=28,
    ),
    CurationRule(
        cluster_id="approval.full_scope_not_partial",
        category="qa_patterns",
        keywords=("final approval", "公開版判定", "全ページ", "残り", "full lp", "completion", "approval"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_qa_patterns",
        suggested_chunk_type="approval_gate_rule",
        abstract_rule="Do not approve a manga LP from a partial page set; final approval requires all pages, latest OCR/QA, character consistency, visible-text leakage, and CTA checks.",
        prompt_update="Mark partial page generations as exploration or interim output, not final approval.",
        qa_update="Block final_decision PASS until the full page set and latest audits exist.",
        next_run_prevention="Keep final_decision.md explicit about partial vs final scope.",
        priority=29,
    ),
    CurationRule(
        cluster_id="image2.provenance_and_manifest",
        category="qa_patterns",
        keywords=("provenance", "manifest", "generated_asset", "image2 source", "image_provenance"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_qa_patterns",
        suggested_chunk_type="provenance_rule",
        abstract_rule="Manga LP approval needs traceable Image2 source assets, manifests, and provenance audits for generated panels.",
        prompt_update="Record source image references, prompt pack entries, and generated asset paths as part of panel production.",
        qa_update="Block final approval if generated panels are not traceable to source prompts/assets.",
        next_run_prevention="Update generated_asset_manifest and image_provenance_audit after any regeneration.",
        priority=30,
    ),
    CurationRule(
        cluster_id="strategy.strategy_intelligence_layer",
        category="belief_shift",
        keywords=("strategy intelligence", "marketing_strategy", "marketing_knowhow", "product rag", "source hierarchy", "n1_belief_shift_strategy"),
        event_type="strategy_revision",
        stage="strategy",
        suggested_domain="marketing_strategy",
        suggested_chunk_type="belief_shift_strategy",
        abstract_rule="Build a Strategy Intelligence Layer before scripting by connecting product, marketing strategy, marketing know-how, market observation, reference LP, owned asset, and promoted learning context.",
        prompt_update="Assemble n1_belief_shift_strategy.json before Gemini scripting.",
        qa_update="Block scripting when active N1, current belief, desired new cognition, final resistance, or key RAG layers are missing.",
        next_run_prevention="Use the strategy context builder before manga LP script direction.",
        priority=26,
    ),
    CurationRule(
        cluster_id="strategy.preflight_missing_info_gate",
        category="belief_shift",
        keywords=("preflight", "missing", "blocked", "不足", "停止条件", "required gate", "missing_info"),
        event_type="strategy_revision",
        stage="strategy",
        suggested_domain="marketing_strategy",
        suggested_chunk_type="missing_info_gate_rule",
        abstract_rule="If required N1, evidence, strategy, or production prerequisites are missing, stop production and report the missing items instead of generating weaker creative.",
        prompt_update="Before scripting, list active N1, current belief, desired cognition, final resistance, source facts, and forbidden claims; mark missing fields explicitly.",
        qa_update="Block creative production when required strategy or evidence gates are missing.",
        next_run_prevention="Run preflight and missing-info checks before Gemini, Image2, DPro acquisition, or upload work.",
        priority=34,
    ),
    CurationRule(
        cluster_id="asset.official_proof_belief_role",
        category="belief_shift",
        keywords=("official asset", "official", "creative_asset", "owned asset", "proof asset", "公式素材", "証拠素材", "reference_asset"),
        event_type="strategy_revision",
        stage="strategy",
        suggested_domain="marketing_strategy",
        suggested_chunk_type="proof_asset_rule",
        abstract_rule="Official and owned assets should be used only when they help belief shift, proof clarity, CTA confidence, or brand trust; assets without a sales role should remain evidence-only or be rejected.",
        prompt_update="When preparing Image2 or page plans, state the asset's Golden Circle/proof role before using it as a reference.",
        qa_update="Reject asset use that is decorative, rights-unclear, off-context, or weakens visible-text clarity.",
        next_run_prevention="Record asset usage decisions and reference_asset_usage_report before final visual production.",
        priority=35,
    ),
    CurationRule(
        cluster_id="qa.claim_safety_and_forbidden_claims",
        category="qa_patterns",
        keywords=("claim safety", "forbidden claims", "成果保証", "保証", "断定", "claim", "forbidden_claims"),
        event_type="qa_failure",
        stage="qa",
        suggested_domain="manga_lp_qa_patterns",
        suggested_chunk_type="claim_safety_rule",
        abstract_rule="Manga LP scripts and visible text must keep claim safety explicit: no unsupported guarantees, No.1 claims, outcome proof, or forbidden claims.",
        prompt_update="Include forbidden_claims and evidence_state boundaries in Gemini and Image2 prompt packs.",
        qa_update="Run claim-safety review against script_text, visible_text, title call, proof pages, and CTA pages.",
        next_run_prevention="Keep claim safety in final_decision and source_boundary_audit before approval.",
        priority=36,
    ),
    CurationRule(
        cluster_id="sales.cta_final_resistance",
        category="belief_shift",
        keywords=("final resistance", "cta resistance", "cta直前", "資料を見たい", "試したい", "今すぐ"),
        event_type="script_revision",
        stage="script",
        suggested_domain="manga_lp_sales_writing_patterns",
        suggested_chunk_type="cta_resistance_rule",
        abstract_rule="CTA should arrive after the reader's final resistance is named and reduced; the story should make the next action feel like regaining control.",
        prompt_update="Ask Gemini to identify final_resistance and write the CTA bridge that resolves it without hard selling.",
        qa_update="Flag CTAs that appear before the reader has enough safety, proof, and self-relevance.",
        next_run_prevention="Review CTA-readiness pages before final CTA panel generation.",
        priority=27,
    ),
    CurationRule(
        cluster_id="sales.psychology_drm_story",
        category="gemini_script_excellence",
        keywords=("psychology", "drm", "pas", "aida", "quest", "sales writing", "心理学", "セールスライティング"),
        event_type="knowhow_revision",
        stage="script",
        suggested_domain="manga_lp_psychology_patterns",
        suggested_chunk_type="psychology_rule",
        abstract_rule="Psychology and DRM techniques should operate as invisible story mechanics that create reader-state movement, not as visible selling formulas or feature explanations.",
        prompt_update="Map each major technique to a page role, expected reader reaction, belief barrier, page-turn hook, and the objection or final resistance it resolves.",
        qa_update="Flag technique-name dumping, hard-selling, scenes that do not change emotion/decision readiness, and CTAs that arrive before the reader's last resistance is handled.",
        next_run_prevention="Keep a psychology_map, sales_qa, and final_resistance_bridge in Gemini script output.",
        priority=31,
    ),
    CurationRule(
        cluster_id="owner_feedback.abstraction_loop",
        category="qa_patterns",
        keywords=("owner feedback", "owner_feedback", "オーナー", "concrete_observation", "abstract_rule", "owner_feedback_abstraction_log"),
        event_type="owner_feedback",
        stage="session_review",
        suggested_domain="manga_lp_session_learning",
        suggested_chunk_type="owner_feedback_rule",
        abstract_rule="Concrete owner feedback should be transformed into abstract_rule, prompt_update, qa_update, and next_run_prevention before it can become reusable learning.",
        prompt_update="When applying owner feedback, update the relevant Gemini/Image2 prompt layer rather than only fixing the current artifact.",
        qa_update="Add the corresponding QA check so the same failure is caught next run.",
        next_run_prevention="Maintain owner_feedback_abstraction_log.md near the deliverable.",
        priority=32,
    ),
    CurationRule(
        cluster_id="learning.promotion_gate",
        category="qa_patterns",
        keywords=("promote / hold / reject", "promotion_decision", "learning rag", "promoted learning", "learning_candidates"),
        event_type="owner_feedback",
        stage="session_review",
        suggested_domain="manga_lp_session_learning",
        suggested_chunk_type="learning_promotion_rule",
        abstract_rule="Session learnings should not become searchable memory until they pass promote / hold / reject and have evidence, abstraction, and prompt/QA reuse value.",
        prompt_update="Retrieve promoted learning only; keep hold/reject out of Gemini and Image2 briefs.",
        qa_update="Check promotion_decision before exposing learning to search or brief generation.",
        next_run_prevention="Run harvest and curation before promote-only ingest.",
        priority=33,
    ),
)


def run_manga_lp_learning_curation(
    *,
    input_dir: Path,
    output_dir: Path,
    max_final_promote: int = 40,
) -> MangaLPLearningCurationResult:
    """Curate dry-run promote candidates into final review candidates."""

    output_dir.mkdir(parents=True, exist_ok=True)
    harvest_candidates = _load_jsonl(input_dir / "learning_candidates.jsonl")
    harvest_report = _load_json(input_dir / "promotion_report.json")
    promote_inputs = [candidate for candidate in harvest_candidates if candidate.get("proposed_decision") == PROMOTE]

    clusters: dict[str, list[dict[str, Any]]] = {}
    hold_items: list[dict[str, Any]] = []
    reject_items: list[dict[str, Any]] = []
    for candidate in promote_inputs:
        if candidate.get("safety_flags"):
            reject_items.append(_curation_reject(candidate, "input_safety_flags"))
            continue
        if _is_json_leaf_noise(candidate):
            hold_items.append(_curation_hold(candidate, "json_leaf_too_granular"))
            continue
        rule = _rule_for_candidate(candidate)
        if rule is None:
            hold_items.append(_curation_hold(candidate, "no_curated_rule_match"))
            continue
        clusters.setdefault(rule.cluster_id, []).append(candidate)

    merge_groups = [_merge_group(rule, values) for rule, values in _cluster_items(clusters)]
    curated_promotes = [_curated_from_group(group) for group in merge_groups]
    curated_promotes = sorted(curated_promotes, key=lambda item: (item.metadata.get("priority", 999), -item.merged_count, item.cluster_id))
    if len(curated_promotes) > max_final_promote:
        for item in curated_promotes[max_final_promote:]:
            hold_items.append(_hold_from_curated(item, "outside_target_range_after_priority"))
        curated_promotes = curated_promotes[:max_final_promote]

    promoted_preview = [_promoted_preview_for(item) for item in curated_promotes]
    promoted_preview = [item for item in promoted_preview if item is not None]
    curated_all = [asdict(item) for item in curated_promotes]
    report = _curation_report(
        harvest_report=harvest_report,
        promote_inputs=promote_inputs,
        curated_promotes=curated_promotes,
        hold_items=hold_items,
        reject_items=reject_items,
        merge_groups=merge_groups,
        max_final_promote=max_final_promote,
    )
    output_paths = _write_curation_outputs(
        output_dir=output_dir,
        curated_candidates=curated_all,
        merge_groups=merge_groups,
        promoted_preview=promoted_preview,
        hold_items=hold_items,
        reject_items=reject_items,
        report=report,
    )
    return MangaLPLearningCurationResult(
        curated_candidates=curated_all,
        merge_groups=merge_groups,
        promote_final_preview=promoted_preview,
        hold_after_curation=hold_items,
        reject_after_curation=reject_items,
        curation_report=report,
        output_paths=output_paths,
    )


def _load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def _rule_for_candidate(candidate: dict[str, Any]) -> CurationRule | None:
    text = _candidate_blob(candidate)
    for rule in sorted(CURATION_RULES, key=lambda item: item.priority):
        if any(keyword.lower() in text for keyword in rule.keywords):
            return rule
    return None


def _candidate_blob(candidate: dict[str, Any]) -> str:
    values = [
        candidate.get("concrete_observation", ""),
        candidate.get("abstract_rule", ""),
        candidate.get("prompt_update", ""),
        candidate.get("qa_update", ""),
        candidate.get("next_run_prevention", ""),
        candidate.get("source_path", ""),
        candidate.get("suggested_domain", ""),
        candidate.get("suggested_chunk_type", ""),
    ]
    return "\n".join(str(value) for value in values).lower()


def _is_json_leaf_noise(candidate: dict[str, Any]) -> bool:
    observation = str(candidate.get("concrete_observation", "")).strip()
    if "required_review_question" in observation or "boundary_rules" in observation:
        return False
    if not re.match(r"^[A-Za-z0-9_.\[\]-]+:\s*", observation):
        return False
    value = observation.split(":", 1)[1].strip()
    if len(value) <= 32:
        return True
    if value in {"False", "True", "PASS", "BLOCKED"}:
        return True
    if re.match(r"^(panel|page|p)?[_-]?\d+", value, re.IGNORECASE):
        return True
    return False


def _curation_hold(candidate: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "event_id": candidate.get("event_id", ""),
        "final_decision": HOLD,
        "decision_reason": reason,
        "source_path": candidate.get("source_path", ""),
        "concrete_observation": candidate.get("concrete_observation", ""),
        "scores": candidate.get("scores", {}),
    }


def _curation_reject(candidate: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "event_id": candidate.get("event_id", ""),
        "final_decision": REJECT,
        "decision_reason": reason,
        "source_path": candidate.get("source_path", ""),
        "concrete_observation": candidate.get("concrete_observation", ""),
        "safety_flags": candidate.get("safety_flags", []),
    }


def _cluster_items(clusters: dict[str, list[dict[str, Any]]]) -> list[tuple[CurationRule, list[dict[str, Any]]]]:
    by_id = {rule.cluster_id: rule for rule in CURATION_RULES}
    items: list[tuple[CurationRule, list[dict[str, Any]]]] = []
    for cluster_id, values in clusters.items():
        rule = by_id.get(cluster_id)
        if rule is not None:
            items.append((rule, values))
    return sorted(items, key=lambda item: (item[0].priority, item[0].cluster_id))


def _merge_group(rule: CurationRule, candidates: list[dict[str, Any]]) -> dict[str, Any]:
    sorted_candidates = sorted(candidates, key=lambda item: (-sum(item.get("scores", {}).values()), item.get("source_path", ""), item.get("event_id", "")))
    source_paths = _unique(str(item.get("source_path", "")) for item in sorted_candidates)
    input_ids = _unique(str(item.get("event_id", "")) for item in sorted_candidates)
    evidence_refs = _unique(ref for item in sorted_candidates for ref in item.get("evidence_refs", []))
    return {
        "cluster_id": rule.cluster_id,
        "category": rule.category,
        "priority": rule.priority,
        "merged_count": len(sorted_candidates),
        "input_event_ids": input_ids,
        "source_paths": source_paths,
        "evidence_refs": evidence_refs,
        "representative_observations": _unique(str(item.get("concrete_observation", "")) for item in sorted_candidates)[:5],
        "score_summary": _score_summary(sorted_candidates),
    }


def _curated_from_group(group: dict[str, Any]) -> CuratedLearningCandidate:
    rule = {item.cluster_id: item for item in CURATION_RULES}[group["cluster_id"]]
    curated_id = stable_id("mlcur", rule.cluster_id, group["input_event_ids"])
    return CuratedLearningCandidate(
        curated_id=curated_id,
        cluster_id=rule.cluster_id,
        category=rule.category,
        final_decision=PROMOTE_FINAL,
        decision_reason=f"merged_{group['merged_count']}_harvest_promote_candidates",
        input_event_ids=group["input_event_ids"],
        merged_count=group["merged_count"],
        source_paths=group["source_paths"],
        evidence_refs=group["evidence_refs"],
        representative_observations=group["representative_observations"][:3],
        event_type=rule.event_type,
        stage=rule.stage,
        suggested_domain=rule.suggested_domain,
        suggested_chunk_type=rule.suggested_chunk_type,
        abstract_rule=rule.abstract_rule,
        prompt_update=rule.prompt_update,
        qa_update=rule.qa_update,
        next_run_prevention=rule.next_run_prevention,
        scores=group["score_summary"]["max_scores"],
        metadata={
            "curation_schema_version": CURATION_SCHEMA_VERSION,
            "priority": rule.priority,
            "dry_run_only": True,
            "rag_ingest_performed": False,
        },
    )


def _hold_from_curated(item: CuratedLearningCandidate, reason: str) -> dict[str, Any]:
    values = asdict(item)
    values["final_decision"] = HOLD
    values["decision_reason"] = reason
    return values


def _promoted_preview_for(item: CuratedLearningCandidate) -> dict[str, Any] | None:
    chunk = promoted_learning_chunk(
        {
            "event_id": item.curated_id,
            "session_id": "curated_manga_lp_learning",
            "event_type": item.event_type,
            "stage": item.stage,
            "concrete_observation": " | ".join(item.representative_observations[:2]),
            "abstract_rule": item.abstract_rule,
            "prompt_update": item.prompt_update,
            "qa_update": item.qa_update,
            "next_run_prevention": item.next_run_prevention,
            "evidence_refs": item.evidence_refs,
            "promotion_decision": PROMOTE,
            "decision_reason": item.decision_reason,
            "metadata": {
                "domain": item.suggested_domain,
                "chunk_type": item.suggested_chunk_type,
                "curation_decision": PROMOTE_FINAL,
                "cluster_id": item.cluster_id,
                "category": item.category,
                "input_event_ids": item.input_event_ids,
                "merged_count": item.merged_count,
                **item.metadata,
            },
        }
    )
    if chunk is None:
        return None
    values = asdict(chunk)
    values["curation_decision"] = PROMOTE_FINAL
    values["dry_run_only"] = True
    values["rag_ingest_performed"] = False
    return values


def _score_summary(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    keys = sorted({key for item in candidates for key in item.get("scores", {})})
    max_scores = {key: max(int(item.get("scores", {}).get(key, 0)) for item in candidates) for key in keys}
    avg_scores = {
        key: round(sum(int(item.get("scores", {}).get(key, 0)) for item in candidates) / max(len(candidates), 1), 2)
        for key in keys
    }
    return {
        "max_scores": max_scores,
        "avg_scores": avg_scores,
        "max_total": max(sum(item.get("scores", {}).values()) for item in candidates),
        "avg_total": round(sum(sum(item.get("scores", {}).values()) for item in candidates) / max(len(candidates), 1), 2),
    }


def _curation_report(
    *,
    harvest_report: dict[str, Any],
    promote_inputs: list[dict[str, Any]],
    curated_promotes: list[CuratedLearningCandidate],
    hold_items: list[dict[str, Any]],
    reject_items: list[dict[str, Any]],
    merge_groups: list[dict[str, Any]],
    max_final_promote: int,
) -> dict[str, Any]:
    category_counts: dict[str, int] = {}
    for item in curated_promotes:
        category_counts[item.category] = category_counts.get(item.category, 0) + 1
    return {
        "status": "curation_review_only",
        "schema_version": CURATION_SCHEMA_VERSION,
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "input_candidate_count": int(harvest_report.get("candidate_count", len(promote_inputs))),
        "input_promote_count": int(harvest_report.get("promote_count", len(promote_inputs))),
        "curated_input_promote_count": len(promote_inputs),
        "merge_group_count": len(merge_groups),
        "final_promote_count": len(curated_promotes),
        "hold_after_curation_count": len(hold_items),
        "reject_after_curation_count": len(reject_items),
        "max_final_promote": max_final_promote,
        "category_counts": category_counts,
        "final_promote_top20": [
            {
                "curated_id": item.curated_id,
                "cluster_id": item.cluster_id,
                "category": item.category,
                "merged_count": item.merged_count,
                "abstract_rule": item.abstract_rule,
            }
            for item in curated_promotes[:20]
        ],
    }


def _write_curation_outputs(
    *,
    output_dir: Path,
    curated_candidates: list[dict[str, Any]],
    merge_groups: list[dict[str, Any]],
    promoted_preview: list[dict[str, Any]],
    hold_items: list[dict[str, Any]],
    reject_items: list[dict[str, Any]],
    report: dict[str, Any],
) -> dict[str, str]:
    paths = {
        "curated_learning_candidates": output_dir / "curated_learning_candidates.jsonl",
        "merge_groups": output_dir / "merge_groups.json",
        "curated_learning_review": output_dir / "curated_learning_review.md",
        "promote_final_preview": output_dir / "promote_final_preview.json",
        "hold_after_curation": output_dir / "hold_after_curation.json",
        "reject_after_curation": output_dir / "reject_after_curation.json",
        "curation_report": output_dir / "curation_report.json",
    }
    paths["curated_learning_candidates"].write_text(
        "\n".join(json.dumps(item, ensure_ascii=False, sort_keys=True) for item in curated_candidates) + ("\n" if curated_candidates else ""),
        encoding="utf-8",
    )
    _write_json(paths["merge_groups"], merge_groups)
    _write_json(paths["promote_final_preview"], promoted_preview)
    _write_json(paths["hold_after_curation"], hold_items)
    _write_json(paths["reject_after_curation"], reject_items)
    _write_json(paths["curation_report"], report)
    paths["curated_learning_review"].write_text(_review_markdown(curated_candidates, report), encoding="utf-8")
    return {key: str(value) for key, value in paths.items()}


def _review_markdown(curated_candidates: list[dict[str, Any]], report: dict[str, Any]) -> str:
    lines = [
        "# Manga LP Learning Curation Review",
        "",
        "Status: curation review only. RAG ingest was not performed.",
        "",
        "## Summary",
        "",
        f"- Input promote candidates: {report['curated_input_promote_count']}",
        f"- Merge groups: {report['merge_group_count']}",
        f"- Final promote candidates: {report['final_promote_count']}",
        f"- Hold after curation: {report['hold_after_curation_count']}",
        f"- Reject after curation: {report['reject_after_curation_count']}",
        "",
        "## Final Promote TOP20",
        "",
    ]
    for item in curated_candidates[:20]:
        lines.extend(
            [
                f"### {item['curated_id']} / {item['cluster_id']}",
                "",
                f"- category: `{item['category']}`",
                f"- merged_count: `{item['merged_count']}`",
                f"- abstract_rule: {item['abstract_rule']}",
                f"- prompt_update: {item['prompt_update']}",
                f"- qa_update: {item['qa_update']}",
                f"- next_run_prevention: {item['next_run_prevention']}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _unique(values: Any) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        text = str(value)
        if not text or text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result
