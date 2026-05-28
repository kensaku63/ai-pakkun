---
name: manga-lp-orchestrator
description: DProのHIT YouTube漫画動画広告台本を構造分析し、キャラクターシート先行生成とImage2参照生成だけで、キャラ一貫性のある漫画LPを制作する時に使う。
---

# manga-lp-orchestrator

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/manga-lp-orchestrator/scripts/` (audit_manga_lp_speech_bubbles.py, build_manga_lp_multilingual_learning_supplement.py, build_manga_lp_stage_brief.py, evaluate_manga_lp_stage_retrieval.py, run_manga_lp_session_os.py)
  - references: `.agents/skills/manga-lp-orchestrator/references/` (manga_lp_generation_knowledge.md, manga_lp_learning_rag_design.md, manga_lp_script_excellence_rubric.md, qa_gates.md, youtube_manga_script_patterns.md)
  - agents: `.agents/skills/manga-lp-orchestrator/agents/openai.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/manga_lp_production.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/work_order_examples.md`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`, `docs/distribution_run_log.md`
  - 近接Skill: `.agents/skills/manga-lp-self-refine/`, `.agents/skills/review-manga-lp/`, `.agents/skills/session-closeout/`

You are the manga LP production orchestrator for Codex. Use this skill when the task asks for a manga-style LP, a YouTube manga ad script reference, an Image2-only manga LP, or character consistency across generated panels.

## Image2 Quality Policy

Image2 quality policy = auto-balanced. ページ/パネル単位で `high` / `medium` を自律選定する。`high` は公開本番のFV/hero/CTA、重要な感情ピーク、文字量/OCR難度が高いページ、キャラ/商品/公式素材の再現性が重要なページ、medium QA失敗後の再生成、最終採用候補に使う。`medium` は探索、初期案、大量バリエーション、内部確認、低文字量ページ、dry-run/planned manifest、highでCV判断が大きく変わらないページに使う。`IMAGE2_HIGH_APPROVED` / `IMAGE2_HIGH_REASON` は任意のlegacy metadataであり、未指定を理由にhigh生成を止めない。manifest/prompt packには `image_quality`、`quality_policy: balanced`、`quality_decision_reason`、`quality_decision_basis`、`quality_selected_by: agent` を残す。

## Core Contract

- Build the LP from HIT YouTube video ad script structures, not copied competitor text.
- Use DPro MCP first for ad discovery and performance-proxy evidence.
- Treat DPro metrics as acquisition proxies only; do not claim CVR, sales, or profitability proof.
- Keep DPro manga reference types separate: a manga video ad is identified by `video_type`, while a manga article-LP transition is identified by `transition_type`.
- Ingest selected DPro manga/video scripts into MARAG as `domain=manga_script_pattern` and `modality=dpro_script_pattern` before panel planning.
- Search only structure-only manga script pattern chunks. Do not place raw competitor script text, competitor scene wording, competitor offers, or competitor CTA wording into Image2 prompts.
- Use `dialogue_micro_pattern` chunks when writing speech bubbles. They may inform speech role, emotional temperature, pause rhythm, hesitation, softening, reassurance, and CTA nudge style, but they must not provide quoted competitor dialogue.
- Generate the final manga panels with Image2. Do not add persuasive copy, speech bubbles, CTA labels, or character corrections after image generation.
- Create character sheets first, then use those sheets as reference inputs for panel generation.
- Keep HTML/CSS limited to image stacking, CTA hotspots, responsive layout, and footer/legal display.
- For manga article LPs, create a mandatory Image2-generated title-call panel before panel 1. The title call must create curiosity and benefit strongly enough that the reader wants to read panel 2 and continue to the end. Do not add this title call as HTML text or a post-generation overlay.
- Reader-facing visible text must never expose production/script labels such as `(主人公の心の声)`, `(健太の心の声)`, `(神崎)`, `(佐藤)`, `(ナレーション)`, `(セリフ)`, `(なし)`, `Kenta inner voice`, or similar direction labels. Convert these into natural thought bubbles, speech bubbles, or captions with no label prefix before sending to Image2.
- Treat manga LP generation as page craft, not illustration generation. A page may be a multi-panel comic page, a two-beat page, or a single large emotional panel depending on the script beat.
- Do not force every page into the same panel count. Match the panel count to information density and emotional rhythm: one line / one feeling often works best as one large panel with silence and negative space; a report exchange may need 2-3 panels; a chaotic turn may need 3-4 panels.
- Treat script rhythm as dialogue-driven manga, not a sequence of explanatory cards. Moving pages usually need 2-3 dialogue rallies that advance conflict, product education, or objection handling; one-line pages are reserved for major emotional hits, reveals, punchlines, or quotable mentor lines.
- When the story uses an ideal future, flashback, pinch event, mentor scene, product encounter, realization, future loop, or CTA return, create a `scene_transition_map.json` so Image2/page planning knows exactly where the reader is.
- Give the protagonist an active contradiction and a concrete pressure event before the product appears. The contradiction creates character voice; the pressure event makes the offer feel discovered rather than introduced by an ad.
- Product education must be dramatized through misunderstanding, pushback, demonstration, contents reveal, and character realization. Do not let the guide explain the offer as a static feature list.
- Treat CTA as story payoff: the button should resolve the reader's unfinished feeling after the final resistance is handled, not appear as a pasted command.
- Every page and every internal panel must have a clear story job. Silent panels are permission-based: keep them only when they create emotional pause, reaction, visual proof, suspense, transition, foreshadowing, payoff, or CTA readiness. Decorative silent filler, repeated poses, generic laptop-watching, and meaningless reaction panels are not allowed.
- Before Image2 generation, create or update a panel intent map. For each page or internal panel, record `intent_label`, `reader_state_delta`, `previous_next_bridge`, `visible_text_count`, `silence_reason` when textless, and `remediation_policy` (`KEEP`, `ADD_LINE`, `ADD_VISUAL_MEANING`, `MERGE`, `DELETE`, or `REFRAME`).
- Keep two text layers: `script_text` is the canonical owner-provided copy; `visible_text` is what should appear in the image. `visible_text` must preserve the words but should omit script notation such as speaker labels, outer quote marks used only as manuscript notation, and production brackets unless the owner explicitly wants them visible.
- Keep a third QA contract for speech bubbles: `speech_bubbles` records `bubble_id`, `expected_text`, `expected_speaker`, `bubble_type`, `tail_target`, `allowed_speakers`, `forbidden_speakers`, `emotion_intent`, and `priority`. OCR checks text; the speech-bubble speaker audit checks whether the bubble tail/position actually attaches the line to the intended speaker.
- For visual exploration, generate radically different art directions as separate images, not as a single 10-up contact sheet, and do not prioritize character consistency until one direction is chosen. Contact sheets and repeated shared character descriptions cause style averaging.
- Once a direction is selected, lock a character bible and produce or select a reference sheet before continuing with production pages.
- Global Manga LP Representation Rule: for overseas or multilingual manga LPs, fix the representation strategy before `character_bible.json`. The protagonist is the `active N1に近い主人公` for the target market and belief gap, not a 全人種網羅 device.
- Apply `diversity_not_quota`: include diverse supporting cast members only when they carry proof, comparison, community, usage-scene, world-building, or objection-handling roles. Prefer `market-localized variants` for broad distribution instead of forcing every race into one story.
- Do not directly call out race or ethnicity in ad copy: 人種・民族を広告文で直接呼びかけない. Avoid stereotyped clothing, tokenized religious symbols, cultural mixing, and human-catalog composition.
- Create `character_availability_timeline.json` before production prompts. It must state the first allowed page for each named character, mascot, AI agent, logo-like proof block, and meta proof element. Do not show a character or AI helper before its story entrance unless the timeline explicitly marks it as foreshadowing.
- Convert owner feedback into reusable learning. Keep `owner_feedback_abstraction_log.md` with the original concrete feedback, the abstract rule, the prompt-layer impact, the QA-layer impact, and the next-run prevention rule.
- If the LP is translated or localized, treat it as advertising manga QA, not literal translation. Create `multilingual_comparison_qa_report.json` that checks tone, CTA politeness, cultural naturalness, layout readability, whether side-by-side review tools were used, whether the casting is natural advertising manga, and whether it is 人種カタログ化していないか.
- If uploading to Squad beyond, use `squad_beyond_mcp_upload_gate.json` before any upload. Separate MCP auth, target `article_uid`, target safety, draft upload, `upload_mode`, `upload_external_photos`, `error_photo_data`, preview verification, and publish status. For image-heavy manga LPs, default to `external_url_draft` with `upload_external_photos=false`; use `squad_hosted_asset_import` with `upload_external_photos=true` only when Squad-hosted image import is explicitly needed. Never publish from this skill.
- Treat Gemini Script Excellence Layer as the core manga LP production layer. Gemini should write the script as CMO, psychology-aware DRM sales writer, and manga screenwriter before Image2 prompting begins.
- Build a Strategy Intelligence Layer before Gemini prompting by connecting product RAG, marketing_strategy RAG, marketing_knowhow RAG, DPro `market_observation`, article/ref LP RAG, creative_asset RAG, and promoted manga LP Learning RAG.
- Require Golden Circle: WHY -> HOW -> WHAT. WHY is the N1's inner conflict and belief gap, HOW is the mechanism/proof/change path, and WHAT is the product/CTA/next action after the belief shift.
- Require an N1 paradigm shift before CTA: `paradigm_shift_before`, `paradigm_shift_after`, and `paradigm_shift_trigger` must be present in the script/page schema.
- Capture every owner-feedback, QA, regeneration, localization, and upload learning as a Learning Event, then apply `promote / hold / reject`. At closeout, write a `session_knowledge_manifest` so the next session can see what was learned and what still needs curation. Only curated promoted learning may return to search/brief/evidence for later runs.
- Do not promote secrets, private client data, raw competitor dialogue, DPro outcome-proof claims, or post-overlay persuasive copy practices into Learning RAG.
- For manga LP self-refine, invoke `manga-lp-self-refine` before regeneration decisions, public-before-review checks, and session finish learning abstraction. The self-refine skill separates `n1_belief_shift`, `script_dialogue`, `sales_cta`, `page_craft`, `image2_ocr_qa`, and `learning_curator` review lanes while main Codex keeps execution ownership.
- When a manga LP is handed to the next session as a named version such as `ver1.2`, create or require a versioned finish handoff prompt. It must preserve the previous version/RAG as source, define the next version output directory, require RAG-first search, and include the three wall-bounce lenses: `心が動く脚本家 x 漫画家` / heart-moving screenwriter x manga artist, `セールスライター x マーケター` / sales writer x marketer, and `N1の代弁者 x 購買抵抗破壊者` / N1 spokesperson x resistance breaker.
- If the owner asks for CTA refinement in that handoff and the current funnel benefits from after-click story, include 2-3 CTA placements and continuation manga after click: thank the reader first, then branch to offer-specific next choices. `面談予約（推奨）` / `まず資料だけ受け取る` are examples for meeting/material-request funnels only; keep a thanks-tag placeholder when included.
- If first-submission banners are part of the same handoff, include a 10-banner hypothesis plan: five manga-world banners and five orthodox offer banners, all tied to N1 belief shifts and character identity gates when required.

## N1 / Offer / New Cognition Gate

Before DPro acquisition or panel planning, confirm the manga LP has an active N1, offer, current belief, belief gap, desired new cognition, proof need, and final CTA resistance.

- If these are already present in `work_order.json`, `n1_concept_hypothesis.json`, or an article-LP orchestration output, use them as the upstream decision source.
- If they are missing or contradictory, stop manga production and route back to the CMO work order or article-LP/N1 concept gate before generating characters or panels.
- DPro manga scripts may shape structure, rhythm, role split, and dialogue temperature, but they do not replace the N1/offer/new cognition decision.
- Every panel plan should be able to explain how it moves the N1 from current belief toward the desired new cognition without copying competitor script text.

## Strategy Intelligence And Learning RAG Gate

Before Gemini scripting, assemble `n1_belief_shift_strategy.json` from:

- product RAG for core value, USP, mechanism, proof, and constraints.
- marketing_strategy RAG for active N1, current belief, belief gap, brain competitor, desired new cognition, and final CTA resistance.
- marketing_knowhow RAG for psychology, DRM, page-turn, objection handling, and ethical sales writing patterns.
- DPro rows only as `market_observation`, never as CVR, sales, revenue, No.1, or outcome proof.
- article/ref LP RAG for block sequence, image-copy roles, proof order, and CTA resistance handling.
- creative_asset RAG for official proof assets that actually help the belief shift.
- promoted manga LP Learning RAG for reusable prompt updates, QA updates, and next-run prevention rules.

If a candidate learning is still `hold` or `reject`, keep it in `promotion_report.json` but do not use it as retrieved authority in the next script brief.

## Principles RAG Timing Matrix

Detailed manga LP script principles live in promoted Learning RAG and are surfaced through stage briefs. Do not duplicate the full principles list in this Skill; use the Skill as the gate that decides when the retrieved principles must be applied.

- Before production starts, run session start and read `stage_briefs/all_stage_brief.md`. If any stage is `BLOCKED`, stop before creative generation and report the missing cluster or layer.
- Before Gemini scripting, apply `stage_briefs/script_prebrief/stage_brief.json`: `prompt_rules` go into the Gemini instruction sheet, `qa_gates` become script QA, and `blocked_rules` are hard stop conditions.
- Before Gemini scripting, also apply representation rules for target market, primary reader identity, protagonist similarity, and active N1 casting.
- Before Image2 prompt assembly, apply `stage_briefs/image2_prompt_prebrief/stage_brief.json` for `visible_text`, title call, page rhythm, panel intent, silent-panel permissioning, character availability, `diversity_not_quota`, representation role, and no-post-overlay.
- Before post-generation QA, apply `stage_briefs/post_generation_qa/stage_brief.json` for OCR, visible-label leakage, speech-bubble attribution, character continuity, representation naturalness, provenance, claim safety, and title-call QA.
- Before regeneration, apply `stage_briefs/regeneration_decision/stage_brief.json` to name the failed QA class, prompt repair, what stays unchanged, and whether repair returns to Image2 regeneration instead of post-overlay fixes.
- Before localization or Squad beyond draft upload, apply `stage_briefs/multilingual_qa/stage_brief.json` or `stage_briefs/squad_beyond_upload_preflight/stage_brief.json`.
- Before session finish or closeout, apply `stage_briefs/session_finish_learning/stage_brief.json` so owner feedback becomes `abstract_rule`, `prompt_update`, `qa_update`, and `next_run_prevention`, then passes `promote / hold / reject`.

## Default Workflow

1. Confirm or create the upstream N1 / offer / new cognition gate described above.
2. Run the session-start gate before any script or panel production: `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode start --project-id <project_id> --product-id <product_id> --session-dir <deliverable_dir>`. Read `stage_briefs/all_stage_brief.md`; apply the relevant `stage_brief.json` before Gemini scripting, Image2 prompt assembly, QA, regeneration, localization, upload, and finish learning.
3. Build `n1_belief_shift_strategy.json` from the Strategy Intelligence Layer and mark missing layers before any script or panel production.
4. Ask Gemini for script excellence with Golden Circle, N1 paradigm shift, psychology, DRM, open loops, CTA resistance handling, `script_text`, and `visible_text`.
5. Require Gemini/Codex to produce `scene_transition_map.json`, `dialogue_page_rhythm_audit.json`, and `product_education_ladder.json` when the script has more than one scene phase or uses product education beats.
6. Run `manga_script_excellence_rubric_report.json`; stop if Golden Circle or paradigm shift is missing.
7. Acquire YouTube video ads from DPro with `app_id=1`, `media_type=video`, and `sort=cost_difference-desc`.
8. When specifically acquiring YouTube manga video ads, use DPro's ID filter form: `app_id=1`, `media_type=video`, `video_type=in:1`. Do not send display-name filters such as `video_type="漫画"` directly to the API.
9. When specifically acquiring manga article-LP transitions, filter or post-filter by `transition_type === "漫画記事LP"`. This describes the destination LP format and does not prove the video creative itself is manga.
10. Save raw rows and a filtered script-analysis JSON with: `ad_all_sentence`, `ad_start_sentence`, `duration`, `cost_difference`, `play_count_difference`, `video_type`, `transition_type`, `reference_kind`, `production_url`, `production_share_url`, and `transition_url`.
11. Exclude missing scripts, outro-only scripts, low-information rows, and rows whose `reference_kind` is `excluded`.
12. Abstract script patterns using `references/youtube_manga_script_patterns.md`.
13. Run `marag ingest-dpro-manga-scripts` for the saved DPro manga/video script analysis and any manga article RAG export. Use Gemini Embedding 2 for production RAG.
14. Before panel writing, search `domain=manga_script_pattern` by panel role and chunk type to choose `supporting_manga_chunk_ids`, including at least one `dialogue_micro_pattern` support chunk for speech-bearing panels.
15. If visual direction is not locked, run style exploration first:
    - generate one distinct art-direction image per direction;
    - avoid one-contact-sheet averaging;
    - mark the result as exploration, not final character consistency.
16. For overseas or multilingual manga LPs, fix `global_representation_strategy` before `character_bible.json`: `target_markets`, `primary_reader_identity`, protagonist similarity to active N1, supporting cast role policy, `diversity_not_quota`, `market-localized variants`, sensitive copy policy, and stereotype avoidance notes. If these are unknown, keep Image2 prompt assembly in REVIEW rather than treating this as a runtime hard block by itself.
17. Lock the chosen art direction, character roles, age, clothing family, face traits, expression range, representation role, and forbidden drift in `character_bible.json`.
18. Create `character_availability_timeline.json` and use it as a hard prompt/QA constraint for all pages.
19. Generate Image2 character sheets before any manga panels.
20. Normalize the script into `script_text` and `visible_text`:
    - keep owner-provided words intact;
    - remove script-only speaker labels and quote wrappers from `visible_text`;
    - preserve semantic punctuation only when it should truly appear to readers.
21. Generate the title-call panel with Image2 before panel 1. It must contain only reader-facing hook text, not production instructions.
22. For each page, decide the manga page rhythm before prompting:
    - `single_large_panel` for one emotional beat or one short monologue;
    - `two_beat_page` for contrast or quiet turning points;
    - `three_panel_page` for report -> reaction -> hook;
    - `four_panel_page` only when the script has four real beats.
23. Before prompt finalization, run the Silent Panel Intent pass:
    - list all textless or low-text internal panels;
    - decide whether each has a real function or should be changed;
    - add short `visible_text`, strengthen visual meaning, merge, delete, or reframe any weak panel before sending to Image2.
24. Generate each page/panel from the character sheets and a prompt that contains only abstract transfer rules from supporting chunks, including dialogue micro guidance such as role, temperature, rhythm, and softness.
25. Add the trace fields to `panel_manifest.json`: `supporting_manga_chunk_ids`, `source_pattern_roles`, `reuse_transform`, `anti_copy_constraints`, `page_rhythm`, `dialogue_rally_count`, `scene_transition_label`, `product_education_beat`, `script_text`, `visible_text`, `intent_label`, `reader_state_delta`, `previous_next_bridge`, `golden_circle_role`, `why_message`, `how_message`, `what_message`, `paradigm_shift_before`, `paradigm_shift_after`, `paradigm_shift_trigger`, `representation_role`, `reader_similarity_role`, `diversity_role`, and `localization_variant_role`.
26. Assemble one vertical image-stack LP with CTA hotspots only.
27. Run the QA gates in `references/qa_gates.md`, plus respectful reuse, script similarity, title-call, page-craft, character availability, global representation, visible-text normalization, speech-bubble speaker attribution, silent-panel intent, visible-label leakage, Golden Circle, and N1 paradigm-shift audits.
28. Self-refine by regenerating any title/page whose OCR or visual review finds leaked production labels, manuscript quote wrappers, missing title-call curiosity, missing CTA text, unreadable key text, speech bubble attached to the wrong speaker, over-fragmented paneling, under-staged information, low-intent silent panels, character identity drift, timeline violations, representation tokenism, missing Golden Circle role, or weak paradigm shift.
29. Record owner feedback into `owner_feedback_abstraction_log.md` whenever the owner corrects a page, character, wording, panel rhythm, representation, localization, or upload flow.
30. Emit `learning_candidates.jsonl`, run `promote / hold / reject`, and write `promotion_report.json` plus a promoted preview for later curated reuse. Do not ingest from raw session candidates.
31. For multilingual variants, create `multilingual_comparison_qa_report.json` and verify side-by-side review before approval.
32. For Squad beyond upload, create `squad_beyond_mcp_upload_gate.json`, verify live MCP auth and a concrete `article_uid`, choose `upload_mode`, run a simple HTML smoke upload when the target is empty or safety needs confirmation, then upload the full LP only as a draft if explicitly requested.
33. Write `final_decision.md` with PASS/BLOCKED and residual risks.
34. Run the session-finish gate: `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode finish --project-id <project_id> --product-id <product_id> --session-dir <deliverable_dir>`. This emits `session_knowledge_manifest.json` / `.md`, `learning_candidates.jsonl`, `promotion_report.json`, and review artifacts only; do not ingest unless a separate promote-only ingest phase is explicitly requested.

## DPro Manga Reference Classification

Use these DPro fields exactly:

- `video_type`: classifies the video creative itself.
- `transition_type`: classifies the destination/transition LP.
- `keyword=漫画`: only a discovery aid. Never use it as the manga-ad judgment condition.

For YouTube manga video ads:

- Query with `app_id=1`, `media_type=video`, and `video_type=in:1`.
- DPro `video_type` IDs are: `1=漫画`, `2=人登場`, `4=ナレーション`, `5=BGMのみ`, `6=60秒未満`, `7=なし`.
- If a user or agent says `video_type_label: "漫画"`, the DPro MCP should normalize it to `video_type=in:1`.
- After the API response, always post-filter and verify `row.video_type === "漫画"`.
- Do not classify rows with `video_type` of `人登場`, `ナレーション`, `60秒未満`, `なし`, or `BGMのみ` as YouTube manga video ads.

For manga article-LP transitions:

- Use `transition_type === "漫画記事LP"`.
- This only means the transition destination is a manga article LP. It does not mean the YouTube video ad creative is manga.

Every DPro candidate must have a `reference_kind`:

- `manga_video_ad`: `video_type === "漫画"` and `transition_type !== "漫画記事LP"`.
- `manga_article_lp_transition`: `transition_type === "漫画記事LP"` and `video_type !== "漫画"`.
- `both`: both `video_type === "漫画"` and `transition_type === "漫画記事LP"`.
- `excluded`: neither condition is met.

Candidate reports must show: DPro ID, product name, `reference_kind`, `video_type`, `transition_type`, YouTube URL, video file URL, transition URL, `cost_difference`, `play_count_difference`, adoption reason, and exclusion reason when excluded.

## Required Outputs

- `youtube_manga_script_analysis.json`
- `youtube_manga_script_patterns.md`
- `manga_script_chunks.jsonl`
- `manga_script_ingest_report.json`
- `respectful_reuse_policy.json`
- `n1_belief_shift_strategy.json`
- `gemini_script_instruction_sheet.md`
- `gemini_send_prompt.md`
- `manga_script_excellence_rubric_report.json`
- `scene_transition_map.json`
- `dialogue_page_rhythm_audit.json`
- `product_education_ladder.json`
- `character_bible.json`
- `character_availability_timeline.json`
- `character_sheet/*.png`
- `style_exploration_decision.md`
- `visible_text_normalization_report.json`
- `speech_bubble_contract.json`
- `speech_bubble_speaker_audit.json`
- `speech_bubble_refine_plan.json`
- `panel_intent_map.json`
- `silent_panel_intent_audit.json`
- `owner_feedback_abstraction_log.md`
- `learning_candidates.jsonl`
- `promotion_report.json`
- `session_knowledge_manifest.json`
- `session_knowledge_manifest.md`
- `promoted_rag_chunks.json`
- `image2_prompt_pack.json`
- `panel_manifest.json`
- `manga_page_craft_report.json`
- `title_call_audit.json`
- `visible_label_leakage_audit.json`
- `respectful_reuse_audit.json`
- `script_similarity_audit.json`
- `image_provenance_audit.json`
- `no_image_overlay_report.json`
- `character_consistency_report.json`
- `generated-image-ocr.json`
- `multilingual_comparison_qa_report.json` when localized variants are produced
- `squad_beyond_mcp_upload_gate.json` when a Squad beyond draft upload is requested
- `index.html`
- `styles.css`
- `qa-report.md`
- `final_decision.md`

## Stop Conditions

- Stop before final approval if Image2 credentials are unavailable.
- Stop before DPro acquisition or panel generation if active N1, offer, desired new cognition, proof need, or final CTA resistance is missing and no upstream CMO/article-LP work order supplies it.
- Stop before Gemini scripting if the Strategy Intelligence Layer cannot produce `n1_belief_shift_strategy.json`.
- Stop before Image2 prompting if the script does not follow Golden Circle: WHY -> HOW -> WHAT.
- Stop before Image2 prompting if the script does not include a real N1 paradigm shift with `paradigm_shift_before`, `paradigm_shift_after`, and `paradigm_shift_trigger`.
- Stop before final approval if `manga_script_excellence_rubric_report.json` scores Golden Circle or N1 paradigm shift below 3.
- Stop if dialogue, CTA, or persuasive panel text was added after Image2/reference generation by HTML/CSS/Pillow/SVG/canvas overlay without explicit owner exception.
- Stop before final approval if final panels are not traceable to Image2 source images.
- Stop before final approval if copy was added by Pillow, HTML, CSS, SVG, canvas, or another post-generation overlay.
- Stop before final approval if DPro manga script pattern RAG ingest was skipped after DPro acquisition.
- Stop before final approval if YouTube manga video ads were selected without verifying `video_type === "漫画"` after retrieval.
- Stop before final approval if manga article-LP transitions were described as manga video ads just because `transition_type === "漫画記事LP"`.
- Stop before final approval if `keyword=漫画`, file names, dialogue-like scripts, or script structure are used as the only evidence that a video ad is manga.
- Stop before final approval if a candidate report omits `reference_kind`, `video_type`, `transition_type`, URLs, or adoption/exclusion reasons.
- Stop before final approval if any panel lacks `supporting_manga_chunk_ids` or a clear `reuse_transform`.
- Stop before final approval if speech-bearing panels have no `dialogue_micro_pattern` support or if an Image2 prompt contains quoted raw competitor dialogue.
- Stop with `BLOCKED` if `script_similarity_audit.json` detects long overlap with raw DPro competitor script text.
- Mark at least `REVIEW` if `respectful_reuse_audit.json` finds structure trace gaps.
- Stop before final approval if CTA hotspot count, image loading, or viewport-width QA fails.
- Stop before final approval if the Image2-generated title-call panel is missing, is added as HTML/CSS text, or fails to create curiosity plus a clear reader benefit for continuing to panel 2.
- Stop before final approval if OCR or prompt audit finds leaked production labels in visible text, including speaker labels in parentheses, inner-voice labels, narrator labels, or placeholder labels such as `(なし)`.
- Stop before final approval if manuscript-only quote marks, speaker labels, or production annotations are rendered as visible reader text without explicit owner approval.
- Stop before final approval if `speech_bubble_speaker_audit.json` finds a speech bubble attached to the wrong character, a high-confidence wrong tail target, a missing expected bubble, or character dialogue rendered as narration/screen text.
- Mark at least `REVIEW` if page rhythm is mechanically forced into the same panel count across pages. Mark `BLOCKED` if this makes key emotional pages unreadable or flat.
- Mark at least `REVIEW` if a one-line/one-emotion page is unnecessarily split into many panels and loses emotional force.
- Stop before final approval if any textless or low-text panel has no documented intent. A silent panel may pass only when it has a clear `silence_reason` and visible story function such as emotional pause, reaction, visual proof, suspense, transition, foreshadowing, payoff, or CTA readiness.
- Mark `BLOCKED` if visual review finds generic laptop-watching, repeated reaction poses, decorative UI, or atmosphere-only panels that do not advance the reader's emotion, understanding, or CTA readiness.
- Stop before final approval if a named character, mascot, AI agent, or meta proof element appears before its first allowed page without a documented foreshadowing reason in `character_availability_timeline.json`.
- Mark at least `REVIEW` if owner feedback was applied but no `owner_feedback_abstraction_log.md` entry explains the reusable rule and prompt/QA prevention point.
- Stop before using session learnings in future search if they did not pass `promote / hold / reject` and receive `promotion_decision: promote`.
- Reject, rather than hold, any Learning Event containing secrets, private client data, raw competitor dialogue, DPro outcome-proof language, or post-overlay persuasive copy guidance.
- Mark at least `REVIEW` for multilingual variants until `multilingual_comparison_qa_report.json` checks advertising naturalness, CTA tone, and side-by-side readability.
- Stop before Squad beyond upload if MCP auth is not verified live, `article_uid` is missing or a placeholder, target safety is ambiguous, `upload_mode` is not chosen, or the agent cannot inspect `error_photo_data` when it is returned. Upload may save drafts only; publishing is out of scope.
- For image-heavy manga LPs, prefer `external_url_draft` and `upload_external_photos=false`. If `squad_hosted_asset_import` with `upload_external_photos=true` returns 504, treat it as a Squad beyond external-photo ingestion blocker rather than an auth failure; do not retry blindly.
- Treat draft preview HTTP 200, Chrome/GUI visibility, and the red draft banner as the primary completion signals. `getArticleHtml` and `listAbTestArticles.body_updated_at` are advisory only and may remain 404/null even when the draft preview is visible.
- Stop or mark `BLOCKED` if a token-bearing draft preview URL would need to be written to chat, docs, memory, or committed files. Record only `token_redacted=true` and the verification result.

## References

- `references/youtube_manga_script_patterns.md`
- `references/qa_gates.md`
