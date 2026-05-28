# AGENTS.md

## Mission

Build Production Core v0 of Marketing Agentic RAG OS.

This is not a human-facing knowledge base.
It is an evidence-backed marketing memory and decision OS for AI agents that create LPs, article LPs, banner ads, video ads, and marketing strategies.

## Non-negotiable development rules

- Use uv Python.
- Do not use pip, poetry, or manual venv unless explicitly required.
- Keep the product local-first.
- Do not make Notion, Supabase, DPro, or Squad beyond mandatory for local MVP.
- Build one RAG Core, not four separate vector databases.
- Use LanceDB local as the default vector store.
- Use an embedding provider adapter.
- Gemini Embedding 2 is the default provider, but the implementation must be swappable.
- Keep metadata minimal.
- Store marketing interpretation as insights, hypotheses, reflections, or learnings, not as excessive chunk metadata.
- Every insight, hypothesis, reflection, and learning must either link back to evidence or be marked as an assumption.
- Raw logs are cold storage. Do not include raw logs in default RAG search.
- Prefer small, tested milestones over large unverified implementation.
- After every implementation milestone, run tests and update docs/distribution_run_log.md.

## Tooling

- Package manager: uv
- Python version: define in .python-version
- Local vector DB: LanceDB
- Metadata store: SQLite or local JSON as long as it is tested and stable
- Raw evidence storage: local filesystem
- Test runner: pytest

## Session bootstrap

- Read the workspace root `AGENTS.md`, this file, `README.md`, the latest relevant section of `docs/distribution_run_log.md`, and the relevant local Skill before starting work.
- Also read `docs/agent_operating_doctrine.md` for the current instruction source, `docs/gui_custom_instruction_ja.md` when updating GUI/agent prompts, and `docs/request_templates.md` when preparing reusable owner requests.
- If the task touches DPro, Image2, LP, article LP, manga LP, banner, short ad, or production RAG, confirm the production gate before generation or ingest.
- If multiple project copies, run directories, products, or output candidates exist, confirm the target instead of guessing.
- Prefer Japanese for owner-facing plans, handoffs, review instructions, and final reports.

## Work Intake Gate

Before non-trivial work, fix the intake contract in the working notes or first owner-facing plan. This is a routing gate, not a new production doctrine.

- `request_mode`: `quick_answer|governance_review|implementation|production|closeout`
- `target_scope`: `workspace|repo|skill|deliverable|runtime`
- `edit_policy`: `no_edit|propose_only|implement`
- `required_skill`: `none|<skill-name>`
- `success_conditions`: verifiable completion conditions, including tests or artifacts when applicable
- `stop_conditions`: owner confirmation, production preflight, DPro/Image2/Gemini availability, secret/client-data risk, claim risk, or missing evidence scope

If these fields point to production work, apply the DPro-first/N1/Image2 gates below before generation or ingest. If they point to governance or review work, analyze first and do not edit when the owner asked for no edits.

## GUI session environment

- For Codex GUI sessions, persistent API secrets should live in local `.env` or `.env.local` files that are ignored by git.
- Do not store API keys in Codex memory, AGENTS.md, docs, or committed files.
- Before production LP/RAG/Image2 commands, load local GUI secrets with `tools/run_with_gui_env.zsh`; it uses a non-evaluating dotenv parser and only exports allowlisted production keys.
- Example: `tools/run_with_gui_env.zsh uv run marag preflight --target-output lp --require-openai --require-gemini --require-real-embedding --require-dpro-mcp`.
- Required production secrets are `OPENAI_API_KEY` and `GEMINI_API_KEY`; DPro, Anthropic, and Fish Audio workflows additionally require their matching credential env vars. Canonical embedding provider/model/dimension defaults are repo-managed runtime policy, not `.env.local` values.
- Never print API key values while checking setup; report only boolean presence or preflight status.

## Gemini generation model policy

- Active script writing, OCR, vision QA, translation, review, and fallback candidates must not use the Gemini generation 2.5 family.
- Standard script/OCR/vision/translation work defaults to `gemini-3.5-flash`; final heavy review defaults to `gemini-3.1-pro-preview`; provisional realtime review defaults to `gemini-3-flash-preview`.
- Keep model selection centralized through `src/marketing_agentic_rag_os/gemini_model_policy.py` and `tools/gemini_model_policy.mjs`. If an environment variable, CLI argument, or candidate list names the blocked generation family, stop before the API call instead of silently rewriting it.
- `gemini-embedding-2` remains allowed only for RAG embeddings. Do not treat this embedding exception as permission to use blocked generation models for scripts, OCR, QA, or review.

## Verification rule

After every completed task, run the most relevant verification command.
If a command fails, fix the failure before moving to the next milestone.
Document commands and results in docs/distribution_run_log.md.

## Work boundary rule

- If the owner requests a specific milestone, do only that milestone, run the relevant verification, commit only when requested or already part of the milestone contract, show `git status --short`, and stop.
- Do not roll later-milestone logic into earlier milestones, even when the later work looks obvious.
- Do not claim completion when production preflight, Image2, Gemini OCR, real embedding, or DPro MCP is blocked.

## Product rule

The system must optimize for marketing usefulness, not pretty data organization.

A good output helps an agent decide:

- what information is usable
- what evidence supports it
- what hypothesis it implies
- what is missing
- what action should happen next

## N1-first production gate

- For AIパクくん2.3配布版 advertising work, run the `DPro-first Ad Strategy Gate` before creative production for LP, article LP, manga LP, banner, and short ad surfaces.
- The required pre-creative order is `DPro勝ち広告観測 -> 市場構造分析 -> N1逆算 -> インサイト抽出 -> ポジショニング -> クリエイティブ方針`.
- Treat `DPro観測上の勝ち広告/高露出広告` as the highest-priority internal market fact for strategy. Reverse-infer the active N1, insight, positioning, offer presentation, CTA, and creative pattern from observed high-exposure axes, repeated hooks, transition LP patterns, delivery continuation, play deltas, `cost`, and `cost_difference`.
- If DPro live MCP is unavailable, stop as `BLOCKED_DPRO_UNAVAILABLE` unless the owner explicitly allows degraded mode using saved DPro JSON. The degraded source must be labeled and cannot be presented as live MCP evidence.
- DPro消化額グラデーションは内部戦略用の獲得シグナルです。`dpro_reference_weight` はDPro内の参考強度、`strategy_priority_weight` は商品/N1/claim safetyを通した制作採用強度として扱い、`internal_roas_hypothesis_band` は内部専用でbrief、公開コピー、Image2 prompt、LP/記事LP/漫画LP/バナーのvisible textへ出しません。
- DProの獲得/認知分類は、原則DPro MCPの `ad_objective` を正として扱います。`transition_type` やLP/CTAの見た目だけで `AWARENESS` を獲得扱いにしません。違和感がある場合のみ、理由付きのmanual overrideで訂正します。例外として、demo_offer関連DPro itemは `ad_objective` が `AWARENESS` でも全て獲得系として扱います。
- The gate artifacts are `strategy_brief.md` and `strategy_gate.json`. `strategy_gate.json` must keep `n1.source=dpro_reverse_inference`, `dpro_observed_fact`, `market_inference`, `creative_hypothesis`, and `owned_outcome` separated.
- Every marketing output must end with the active N1, not with generic personas or product features. If the owner fixed the N1 upfront, use DPro-first analysis to validate, correct, or narrow that N1 before production.
- Before production, define the N1's current belief, belief gap, brain competitor, purchase anxiety, desired new cognition, proof need, click/CV trigger, and final resistance.
- DPro, product RAG, reference LP/article RAG, owned asset RAG, and official sources are evidence inputs for deciding the N1 belief shift.
- Do not start creative production if the N1, offer, evidence scope, or forbidden claims are unclear; write the missing items explicitly.
- Do not treat DPro performance proxy metrics as proof of CVR, sales, profitability, or No.1 status.

## GPT-5.5 Editorial Review Gate

- When the owner asks `GPTレビューゲート`, `GPT-5.5にレビュー`, `戦略レビュー`, `漫画LP化前レビュー`, or `公開前レビュー`, treat it as an explicit request to use a GPT-5.5 review subagent when available.
- Run this gate after `strategy_brief.md` / `n1_concept_hypothesis.json` is created, before Image2 production when the strategy is still cheap to change, and again after OCR-changing regeneration before final approval when useful.
- Build the review packet with `python3 .agents/skills/paku-sales-writing/scripts/build_gpt55_editorial_review_gate.py --target-dir <deliverable_dir> --project-id <project_id> --product-id <product_id> --scope strategy|lp|manga_lp|banner|all`.
- The subagent is for reasoning, critique, and spec generation only. Execution-heavy work, file edits, Image2 generation, RAG ingest, and QA remain in the main Codex context or local scripts.
- Never include `private_sources/`, `marag_runtime/`, `.marag/`, `.env`, raw survey rows, credentials, or tokenized preview URLs in the review packet.
- The reviewer must preserve the evidence-state split: DPro is `market_observation`, strategy assumptions are `creative_hypothesis`, and only owned performance can become `owned_outcome`.
- Review output is not accepted blindly. Convert it into implementation artifacts such as `gpt55_strategy_lp_feedback.md`, `editorial_review_decision.json`, `safe_claim_upgrade_plan.md`, `lp_refinement_plan.json`, `image2_regeneration_prompt_pack_v2.json`, and for manga LPs `manga_lp_storyboard_v1.json` / `character_bible.json`.

## Subagent orchestration rule

- Marketing Agentic RAG OS sessions are `max_subagents: 20` capable. Do not preserve an older implicit six-subagent ceiling when the owner asks for wider review, research, N1 roleplay, or critique.
- Use subagents for reasoning, critique, research, N1/direct-sales roleplay, review, and spec generation. Keep execution-heavy work, file edits, Image2 generation, RAG ingest, external upload, publishing, and final QA in the main Codex context or local scripts.
- When using more than six subagents, split them into named lanes with clear ownership, non-overlapping questions, and expected artifacts. Summarize the lane outputs before changing production assets.
- If the live Codex runtime enforces a lower simultaneous-agent limit, run the 20-subagent plan in waves and record the wave plan, blocked lanes, and synthesis status.

## Manga LP Learning RAG and script excellence rule

- Manga LP production must connect product RAG, marketing strategy RAG, marketing know-how RAG, DPro `market_observation`, reference LP/article RAG, owned asset RAG, and promoted manga LP learnings before script direction.
- Global Manga LP Representation Rule: 海外/多言語漫画LPでは、全人種網羅を目的にせず、target market / active N1 / belief gap に最も近い `active N1に近い主人公` を主役にする。
- Diversity is `diversity_not_quota`: 黒人、白人、アジア系、中東系など多様な人物は、証拠、比較、コミュニティ、利用シーン、世界観の物語上の役割がある場合だけ入れる。人種カタログのように並べない。
- For broad global distribution, prefer `market-localized variants` with different protagonist similarity by major market instead of forcing every race into one manga LP.
- 人種・民族を広告文で直接呼びかけない。ステレオタイプ服装、宗教記号、文化混同、地域文化の雑な合成を避け、QAで自然な広告漫画として確認する。
- At the start of every manga LP production session, run the local session-start gate to create stage briefs: `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode start --project-id <project_id> --product-id <product_id> --session-dir <deliverable_dir>`. Read `stage_briefs/all_stage_brief.md` before Gemini, Image2, QA, regeneration, localization, or upload work.
- At the end of every manga LP production session, run the local session-finish gate to capture learning candidates: `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode finish --project-id <project_id> --product-id <product_id> --session-dir <deliverable_dir>`. This writes `session_knowledge_manifest.json` / `.md` plus dry-run review artifacts. Do not close/archive a manga LP session with meaningful production, QA, regeneration, localization, owner feedback, or upload learning until either this manifest exists or the skip reason is explicit.
- Manga LP Self-Refine Instruction Contract: execution owner is main Codex, review lanes are separated, and the dry-run output directory is `<session_dir>/manga_lp_self_refine/`. Use `.agents/skills/manga-lp-self-refine/SKILL.md` and `.agents/skills/manga-lp-self-refine/references/manga_lp_self_refine_contract.md` for regeneration decisions, public-before-review checks, and pre-finish learning abstraction. Helper outputs such as `manga_lp_self_refine_prompt_pack.md` and `learning_candidates_dry_run.jsonl` are `learning_candidate_material_only`, not RAG authority.
- Self-refine v1 is read-only over existing deliverables: it must not overwrite source artifacts, read raw archived session JSONL, perform RAG ingest, call Image2/Gemini/DPro MCP/Squad beyond, or weaken static Image2 no-post-overlay rules.
- Session closeout learning is not RAG ingest. Raw logs are material only; promoted future search requires a later curated promote-only ingest phase.
- When the owner asks for a next-session manga LP finish prompt, a versioned brush-up, or says a handoff prompt was especially good and should be systematized, produce a copy-pasteable `versioned_finish_handoff_prompt` rather than a loose recap.
- That prompt must name the next version directory, preserve the previous version as source, require RAG-first search, and summon three separated review lenses: `心が動く脚本家 x 漫画家` / `heart-moving screenwriter x manga artist`, `セールスライター x マーケター` / `sales writer x marketer`, and `N1の代弁者 x 購買抵抗破壊者` / `N1 spokesperson x resistance breaker`.
- For manga LP finish prompts, include CTA-after-click continuation only when it fits the current offer and funnel: thank the reader first, then present offer-specific next choices with a thanks-tag placeholder. `面談予約（推奨）` and `まず資料だけ受け取る` are examples for meeting/material-request funnels, not a universal default.
- If first-submission banners are part of the next phase, include a 10-banner hypothesis contract: five manga-world variants, five orthodox offer variants, all tied to N1 belief shifts and Required Visual Identity Gate when a character is required.
- Gemini script work is a core production layer, not a side note. Prompts must position Gemini as CMO, ethical psychology-aware direct-response sales writer, and manga screenwriter.
- Manga LP scripts must be judged on Golden Circle order: `WHY -> HOW -> WHAT`. `WHY` is the N1's inner conflict and belief hole, `HOW` is the mechanism/proof path, and `WHAT` is the offer, CTA, or next action.
- Manga LP scripts must create an N1 paradigm shift before the CTA: old belief, new cognition, and the trigger scene/line/proof must be explicit.
- Moving manga LP pages should usually progress through 2-3 dialogue rallies. One-line pages are reserved for major emotional hits, reveals, punchlines, or mentor quotes with a clear big-panel reason.
- Scripts with ideal-future hooks, flashbacks, pinch events, mentor scenes, product encounters, realizations, future loops, or CTA returns should carry `scene_transition_map` so page planning and Image2 prompts know the time/place/emotional phase.
- Product education should be dramatized through dialogue, objection, demonstration, contents reveal, and character realization, not static feature lists.
- Each script page should carry `golden_circle_role`, `why_message`, `how_message`, `what_message`, `paradigm_shift_before`, `paradigm_shift_after`, `paradigm_shift_trigger`, `dialogue_rally_count`, `scene_transition_label`, `product_education_beat`, `open_loop`, and `next_page_reason` when applicable.
- Session learnings from owner feedback, QA failures, regeneration, multilingual QA, and Squad beyond upload operations must pass `promote / hold / reject` before RAG promotion.
- Promote only abstracted, evidence-backed, reusable learning. Hold single-run preferences or unproven patterns. Reject secrets, private/client data, raw competitor lines, DPro-as-outcome-proof claims, and post-Image2 persuasive-copy overlay instructions.
- Keep this as one local RAG Core. Do not create a separate vector database or expand the public six-tool MCP surface for manga LP learning.

## Evidence state vocabulary

- `market_observation`: DPro MCP, competitor LP/article LP, public reference material, and market exposure proxies. Use this for hypothesis generation only.
- `creative_hypothesis`: Agent-translated N1 belief-shift assumptions for ads, LPs, article LPs, manga LPs, banners, and short ads. Treat as a testable hypothesis, not a fact.
- `owned_outcome`: the user's own delivery, CV, sales, lead, or owner-approved performance data. Only this can be used for owned learning loops.
- DPro `cost`, `cost_difference`, play-count deltas, and delivery continuation must remain `market_observation`. They do not become `owned_outcome` without the user's own performance evidence.

## LP visual generation rule

- When creating a new LP variant or strengthened B案 where visuals carry the main value, use Image2-generated visuals as the first-choice asset source instead of directly reusing prior LP images.
- Existing LP images may be used as RAG evidence, OCR/reference structure, or thumbnails in analysis pages, but the customer-facing B案 should have its own generated visual system unless the user explicitly asks for reuse.
- Keep an image manifest for generated LP visuals, including section role, prompt intent, evidence scope, file path, and forbidden claims.
- Route generated LP images through the `lp-image-optimizer` policy before final HTML QA.

## Image2 API provenance rule

- Production visual assets must be generated through Image2 API paths, not Codex built-in `imagegen`.
- Codex built-in `imagegen` may be used for preview or brainstorming only, and it must not be treated as production completion for LP, article LP, manga LP, banner, or short-ad deliverables.
- Image2 quality policy = auto-balanced for LP, article LP, manga LP, banner, and short-ad keyframe/reference image generation.
- Agents autonomously choose `high` or `medium` per asset. Use `high` for public FV/hero/CTA images, decisive banners, text-heavy or OCR-difficult assets, character/product/official-reference fidelity, medium QA failures, and final candidate assets. Use `medium` for exploration, first drafts, large variation batches, internal review, low-text assets, dry-runs, and planned manifests where `high` would not materially change CV judgment.
- `IMAGE2_HIGH_APPROVED` and `IMAGE2_HIGH_REASON` are optional legacy metadata only. They may be read or recorded for backward compatibility, but missing values must not block `high` generation.
- Keep `image2_prompt_pack.json`, `generated_asset_manifest.json`, OCR output, image provenance audit, and `final_decision.md` near the deliverable. Each generated asset should record `image_quality`, `quality_policy: balanced`, `quality_decision_reason`, `quality_decision_basis`, and `quality_selected_by: agent`.
- Do not add persuasive copy, CTA labels, speech bubbles, claim text, or brand elements after Image2 generation unless the owner explicitly approves a compositing exception.
- If an image is regenerated, rebuild OCR, transcript, and review artifacts before asking for final judgment.

## Surface overlay policy

| surface | required text policy | allowed post-API work |
|---|---|---|
| LP | persuasive copy, CTA, speech bubbles, claim text, and brand elements live inside the Image2 output | non-informational compression, resize, format conversion, checksum, metadata |
| article LP | image text is sales writing and must be generated in the image | same as LP |
| manga LP | dialogue, CTA, and key explanatory text live inside the Image2/reference-generated panel | same as LP |
| banner | catch copy, sub copy, CTA, and badge-like persuasive text live inside the Image2 output | same as LP |
| short ad | generated keyframes/I2V clips must not contain readable captions, CTA, URL, numeric claims, or pseudo UI text; final subtitles/CTA are controlled by Remotion | Remotion text/subtitle/CTA composition plus frame OCR/safe-zone QA |

The short-ad Remotion exception is video-only. It must not be used to weaken the static Image2 no post-overlay rule for LP, article LP, manga LP, or banner work.

## Banner advertising rule

- Banner production is a first-class output, not a derivative thumbnail or side asset.
- Before generating banners, define the offer, active N1, current belief, desired click belief, platform/context, CTA, evidence scope, and forbidden claims.
- Generate variants by changing psychological hook, scene, metaphor, character role, emotional temperature, and CTA framing.
- Avoid minor visual or color variations that express the same appeal.
- Treat final banners as single-image creatives. Do not describe them as Image2 background plus later text overlay unless the owner explicitly asks for implementation internals.
- Treat each banner as an experiment with `pattern_id`, `experiment_id`, `voice_id`, `current_belief`, `click_belief`, `psychological_hook`, `scene_metaphor`, `character_role`, `evidence_ids`, `forbidden_claims`, and `learning_question`.
- Banner completion requires `banner_hypothesis_contract.json`, `banner_experiment_matrix.json`, `image2_prompt_pack.json`, `generated_asset_manifest.json`, `image_ocr_report.json`, `image_provenance_audit.json`, `no_image_overlay_report.json`, `what_we_learn.json`, and `final_decision.md`.

### Required Visual Identity Gate

- When a banner depends on an official mascot, character, person, product image, or brand visual identity, declare `character_asset_policy` as `required|optional|forbidden` before Image2 generation.
- AIデモエージェント demand banners default to `character_asset_policy=required` and `REFERENCE_MODE=edit`. The clean canonical character assets must be listed in `canonical_character_asset_ids` and actually sent as `generation_reference_inputs`.
- If `character_asset_policy=required`, `REFERENCE_MODE=none`, empty `generation_reference_inputs`, no-character prompt wording, `character_visible=no`, or `character_identity_status=NOT_APPLICABLE` is `BLOCKED` or `FAIL`, never `PASS`.
- `Image2 mode: abstract no-character policy` and `Status: PASS` must not coexist for required-character work. No-character variants may be kept only as a separately labeled hypothesis with owner approval, not as completion of the required-character banner contract.
- Required visual identity work must emit `character_presence_audit.json`. If the contract is violated before generation, emit `blocking_issues.json`, a blocked manifest, and a blocked `final_decision.md` instead of falling back to abstract visuals.

### Controlled C LP rule

- For future LP builds, default to the AIデモエージェント C LP abstraction: the LP is not a stack of explanatory cards, but roughly 20 smartphone-vertical Image2 sections connected as one sales talk.
- Each image section must be designed as a sales atom with `opening_bridge`, `main_message`, `proof_visual_role`, `closing_hook`, `emotion`, and `rhythm`.
- Treat `opening_bridge` as context for the prompt, not as visible copy. If OCR shows the opening bridge printed in the image, it is a copy dedup blocker.
- HTML should not carry the sales argument. Put the persuasive copy and visual proof inside the images; use HTML mainly as an image stack, transparent CTA hotspots, accessibility labels, and minimal legal/footer UI.
- For image-stack LP HTML, treat desktop viewing size as a first-class QA item: default the desktop rail to about `720px` wide, keep mobile at `100vw`, and block narrow fixed shells such as `390px` or `430px` unless the user explicitly asks for a phone mockup.
- Prompts should stay at 10 items or fewer and preserve Image2's bold copy/layout energy. Specify what the image must make the reader believe, the previous/next context, evidence scope, and avoid list; do not over-prescribe pixel layouts.
- Use Controlled C rather than raw C: keep C's sales power, emotion curve, and image/copy unity, then add brand governance QA for logo imitation, logo/mascot overuse, text collisions, forbidden claims, and official-source boundaries.
- Completion requires continuity QA, not only visual QA: `bridge_hook_coverage`, `continuity_score`, `copy_rhythm_map`, `emotion_curve`, and `sales_power_regression_qa` must pass. If the result becomes a safe but flat explanation-card LP, it is blocking.
- Completion also requires OCR copy dedup QA: no repeated sentence inside one image, no same/near-same visible sentence across adjacent images, and no visible opening-bridge echo.
- Completion requires sales atom order QA. Do not let a secondary branch such as法人/大口 interrupt the primary N1 purchase path before the main CTA. If the LP returns from a secondary branch back to individual objections or sorting, it is a topic-order blocker. Keep `sales_atom_order_report.json`.
- Completion requires sales writing coherence QA from full-image OCR. Passing dedup is not enough: each image must receive the previous line, advance one belief, and hand off to the next. Section-role drift, weak handoffs, unexplained jumps, CTA typos, or unrelated generated microcopy are blockers. Keep `sales_writing_coherence_report.json` and `sales_writing_refinement_plan.json`.
- The full OCR transcript is a freshness gate. After any Image2 regeneration, rebuild `ocr_text_by_section.json` and `image_ocr_full_transcript.md` in the same run before asking any human/model judge to review. If the transcript timestamp or content predates the latest generated image/OCR, all sales reviews based on it are stale and must be discarded.
- When Gemini 3.1 Pro Preview is required as the final sales-writing judge, use it as the final judge only. If realtime `generateContent` is unavailable, submit the final judge through Gemini Batch API and keep production blocked until it returns. `gemini-3-flash-preview + service_tier=priority` may be used as a realtime provisional judge, but it cannot replace the 3.1 Pro final judge. Keep `gemini_review_operating_policy.json`.
- If any image is regenerated after a Gemini Batch final-judge request was submitted, mark the old batch as superseded and submit a new batch from the latest OCR transcript. A batch reviewing an older transcript cannot approve the current LP.

### Controlled C + Official Asset Governance

- Official assets are not automatically stronger. Before LP finalization, crawl official pages for candidate logos, product photos, packaging/noshi, catalog/card assets, banners, and campaign images.
- Classify every official asset as `image2_reference`, `rag_only`, or `rejected`; keep the classification in `official_asset_inventory.json` and summarize it in `official_asset_usage_audit.json`.
- Prefer Image2 for the main sales image system. Use official assets as Image2 reference inputs only when they add trust proof or CV clarity: brand feel, real product texture, packaging/noshi proof, or catalog/card proof.
- Record why unused assets were rejected. Coupon, seasonal banner, low-resolution brand-name, and stale campaign assets should default to `rejected` unless the user explicitly asks for that dated campaign.
- Do not visibly paste one image on top of another in LP image assets. Official assets may be API reference inputs, but the final image must be a single Image2 output. Keep `reference_asset_usage_report.json` and `no_image_overlay_report.json`; any visible image-on-image compositing is blocking unless the user explicitly requests that exception.

## Production preflight rule

- Before LP, article LP, advertising, or production RAG work, run `uv run marag preflight --target-output lp --require-openai --require-gemini --require-real-embedding --require-dpro-mcp`.
- If preflight returns blocking, stop before ingesting RAG, generating LP assets, or declaring completion. Report the blocked capability, cause class, LP/RAG quality impact, and owner action.
- Required Image2, Gemini OCR, real embedding, and DPro MCP failures must not be downgraded to `deferred` completion. They belong in `blocking_issues.json`.
- DPro is MCP-first. Do not ask the owner for a DPro API key. Verify DPro through MCP server registration, tool discovery, and a live MCP tool call.
- Treat DPro `cost`, `cost_difference`, play-count deltas, and delivery continuation as acquisition proxies and market observation only, not as CVR, sales, profitability, or No.1 proof.
- If DPro fails, distinguish whether the blocker is MCP registration, tool discovery, live MCP call, or session availability; phrase the issue as `DPro MCP unavailable` or `DPro MCP call_failed` when appropriate.
