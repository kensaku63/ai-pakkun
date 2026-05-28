---
name: manga-lp-self-refine
description: 漫画LPセルフリファイン、self-refine、再生成判断、セリフ改善、ページクラフト改善、OCR QA、Learning化を、N1/脚本/CTA/ページクラフト/Image2 QA/学習化の6レーンで読み取り専用レビューする時に使う。
---

# manga-lp-self-refine

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/manga-lp-self-refine/scripts/` (run_manga_lp_self_refine.py)
  - references: `.agents/skills/manga-lp-self-refine/references/` (manga_lp_self_refine_contract.md)
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/manga_lp_self_refine.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`
  - 近接Skill: `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py`, `.agents/skills/review-manga-lp/`

Use this skill when the owner asks for 漫画LPセルフリファイン, self-refine, 再生成判断, セリフ改善, ページクラフト改善, OCR QA, Learning化, or a pre-finish review of a manga LP deliverable.

## Core Contract

- This skill is a review and instruction contract, not an execution owner.
- The execution owner is main Codex. Review lanes are separated, but Image2 generation, file edits, RAG ingest, upload, publish, and final QA ownership stay in the main Codex context or local scripts.
- Write outputs to `<session_dir>/manga_lp_self_refine/`.
- 元artifactは上書きしない. Existing deliverables are read-only inputs for v1 dry-run review.
- raw archived session JSONLを読まない. Use session-local deliverables and curated summaries only.
- RAG ingestしない. Learning output is a promote / hold / reject proposal only.
- Image2、Gemini、DPro MCP、Squad beyond uploadは実行しない in v1 self-refine dry-run.
- Preserve Image2 no-post-overlay: do not propose adding persuasive copy, speech bubbles, CTA labels, claim text, or brand proof after generation by HTML/CSS/Pillow/SVG/canvas.
- Keep DPro `market_observation` only. DPro proxy metrics do not prove CVR, sales, profit, No.1, or guaranteed outcomes.
- Read the relevant `stage_briefs/<stage>/stage_brief.json` before reviewing that lane when available. Use `script_prebrief`, `image2_prompt_prebrief`, `post_generation_qa`, `regeneration_decision`, and `session_finish_learning` as the retrieved principles source.
- `session_finish_learning` is required before closeout-style learning recommendations. It governs owner-feedback abstraction, promote / hold / reject, and safety rejection.

## Required Outputs

- `manga_lp_self_refine_report.json`
- `manga_lp_self_refine_review.md`
- Optional P2 helper outputs: `manga_lp_self_refine_prompt_pack.md` and `learning_candidates_dry_run.jsonl`

The prompt pack is a lane-specific reviewer aid only. The JSONL file is dry-run only curation input. Neither file authorizes Image2/Gemini/DPro/Squad beyond execution, source artifact mutation, or RAG ingest.

When `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode finish` runs after self-refine, it may treat `manga_lp_self_refine_report.json`, `manga_lp_self_refine_review.md`, and `learning_candidates_dry_run.jsonl` as `learning_candidate_material_only`. It must not treat `manga_lp_self_refine_prompt_pack.md` as learning evidence.

The report must contain:

- `status`
- `lanes`
- `blocked_issues`
- `regeneration_targets`
- `learning_candidates`
- `next_actions`

Each lane must contain:

- `inputs`
- `checks`
- `decision`
- `evidence_refs`
- `required_actions`

## Review Lanes

### n1_belief_shift

- Inputs: `n1_belief_shift_strategy.json`, `strategy_brief.md`, `n1_concept_hypothesis.json`, `panel_manifest.json`.
- Checks: active N1, current belief, belief gap, brain competitor, purchase anxiety, desired new cognition, proof need, final CTA resistance.
- BLOCKED if the reader can understand the product but no belief shift happens.
- Output: N1 rewrite direction, missing proof, unsafe claim notes, and regeneration targets when image text must change.

### script_dialogue

- Inputs: `manga_script_excellence_rubric_report.json`, canonical script, `speech_bubble_contract.json`, `panel_manifest.json`.
- Checks: Golden Circle `WHY -> HOW -> WHAT`, paradigm shift trigger, line quality, page-turn, character voice, human conflict, dialogue page rhythm, product education through dialogue, visible_text normalization.
- BLOCKED if dialogue reads like brochure copy, production labels leak into visible text, or the paradigm shift is absent.
- Output: dialogue refinement instructions and page-level script fixes.

### sales_cta

- Inputs: CTA pages, `panel_manifest.json`, `final_decision.md`, `qa-report.md`.
- Checks: CTA readiness, final resistance, risk reversal, proof timing, offer clarity, CTA as story payoff, unsupported claims.
- BLOCKED if CTA appears before the final resistance is handled or if DPro is used as outcome proof.
- Output: CTA resistance map, safe claim plan, and offer/CTA rewrite instructions.

### page_craft

- Inputs: `panel_intent_map.json`, `silent_panel_intent_audit.json`, `manga_page_craft_report.json`, `scene_transition_map.json`, `dialogue_page_rhythm_audit.json`, generated page list.
- Checks: page rhythm, 2-3 rally pages, one-line impact pages, scene transition clarity, internal panel intent, reader_state_delta, previous/next bridge, silent panel permission, low-text page strength.
- BLOCKED if panels are decorative, repeated reaction poses, generic laptop watching, or atmosphere-only scenes.
- Output: page merge/delete/reframe/add-line decisions and page-level regeneration targets.

### image2_ocr_qa

- Inputs: `generated-image-ocr.json`, `visible_label_leakage_audit.json`, `speech_bubble_speaker_audit.json`, `character_consistency_report.json`, `image_provenance_audit.json`, `no_image_overlay_report.json`.
- Checks: OCR readability, speaker attribution, CTA text, title-call text, character drift, provenance, no post-overlay.
- BLOCKED if key text is unreadable, bubble tails point to the wrong speaker, character identity drifts, or post-generation persuasive copy was added.
- Output: Image2 regeneration instructions and QA retest list.

### learning_curator

- Inputs: `owner_feedback_abstraction_log.md`, `qa-report.md`, `final_decision.md`, `session_knowledge_manifest.md`, `learning_candidates.jsonl`, `promotion_report.json`.
- Checks: concrete observation, abstract rule, prompt update, QA update, next-run prevention, evidence refs, safety flags.
- BLOCKED if proposed learning includes secrets, private/client data, raw competitor dialogue, DPro-as-outcome-proof claims, or post-overlay persuasive-copy guidance.
- Output: promote / hold / reject proposal and next-session prevention notes.

## Default Workflow

1. Confirm the target `<session_dir>` and do not mutate source artifacts.
2. Read available stage briefs from `<session_dir>/manga_lp_session_os/start/stage_briefs/` or the nearest `stage_briefs/` directory; mark missing briefs as `missing_info`, not invented evidence.
3. Read available lane inputs; mark missing inputs as `missing_info`, not invented evidence.
4. Produce `manga_lp_self_refine_report.json` with all six lanes even if some are `REVIEW` due to missing sources.
5. Produce `manga_lp_self_refine_review.md` in Japanese for owner-facing review.
6. Regeneration recommendations must point to Image2 regeneration, not post-overlay copy fixes.
7. Learning recommendations must apply `session_finish_learning` rules and remain dry-run until a separate curated promote-only ingest is requested.

## Stop Conditions

- Stop with `BLOCKED` if the request requires direct Image2/Gemini/DPro/Squad beyond execution inside this self-refine step.
- Stop with `BLOCKED` if the owner asks to treat DPro market observations as CVR, sales, profit, No.1, or guaranteed outcome proof.
- Stop with `BLOCKED` if required static persuasive copy would be added after Image2 generation without an explicit owner-approved exception.
