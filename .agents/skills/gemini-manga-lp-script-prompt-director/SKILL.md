---
name: gemini-manga-lp-script-prompt-director
description: Geminiに漫画LP・記事LP漫画脚本を書かせるための高精度な指示書と送信用プロンプトを作る。N1起点、マーケ戦略、セールス心理、伏線回収、タイトルコール、Image2前提のvisible text、DPro/RAG安全境界を反映した脚本依頼を作る時に使う。
---

# gemini-manga-lp-script-prompt-director

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/gemini-manga-lp-script-prompt-director/scripts/` (validate_manga_lp_script_prebrief_gate.py)
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/manga_lp_production.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`
  - 近接Skill reference: `.agents/skills/manga-lp-orchestrator/references/manga_lp_script_excellence_rubric.md`

Use this skill when the user wants a Gemini prompt or instruction sheet for manga LP scriptwriting, story improvement, title-call creation, page-by-page panel writing, or sales-oriented manga narrative direction.

## Core Contract

- The prompt must make Gemini behave as a senior CMO, direct-response sales writer, manga dramaturg, and first-class screenwriter.
- Default manga LP script requests to `gemini-3.5-flash`. Do not use `gemini-3.1-pro-preview` as the automatic default or fallback unless the owner explicitly asks for it.
- The output must be usable for sales, not just entertaining: every scene should move the N1 from current belief to desired new cognition and then to the CTA.
- Always include a title-call before page 1. It must create curiosity plus reader benefit and make page 2 feel necessary.
- Build narrative momentum with open loops, foreshadowing, reversals, objection handling, and payoffs. Track them explicitly.
- Use psychology ethically: empathy, cognitive dissonance, loss aversion, status quo bias, proof need, specificity, authority, commitment, Zeigarnik/open loops, contrast, and peak-end memory.
- For LP/article LP/manga LP static surfaces, dialogue, CTA, and key persuasive copy must be written as image-visible text for Image2 generation, not as later HTML/CSS/Pillow/SVG/canvas overlays.
- Treat DPro and competitor references as `market_observation` and structure-only inspiration. Do not ask Gemini to copy competitor wording, scenes, offers, CTA labels, numbers, or raw scripts.
- Do not allow CVR, sales, revenue, CPA, profitability, No.1, or guaranteed outcome claims unless the provided source explicitly proves and permits them.
- Require character availability constraints in manga LP prompts. Gemini must not introduce a guide, mascot, AI agent, or meta proof block before the page where the story allows it, except as explicitly named foreshadowing.
- Treat title-call, agent notice, video/sample insertion, case proof, and meta-epilogue as distinct LP blocks when the brief includes them. They are not generic manga pages and need their own reader-state job.
- Use the Strategy Intelligence Layer before scripting: product RAG, marketing_strategy RAG, marketing_knowhow RAG, DPro `market_observation`, article/ref LP RAG, creative_asset RAG, and promoted manga LP Learning RAG.
- Before drafting the Gemini prompt, read `stage_briefs/script_prebrief/stage_brief.json`. If its status is `BLOCKED`, do not ask Gemini for a script; return the missing or failed stage-brief rules first.
- Reflect `script_prebrief.prompt_rules`, `script_prebrief.qa_gates`, and `script_prebrief.blocked_rules` in the instruction sheet and send prompt. These retrieved principles are the current source of detailed manga LP script doctrine.
- Require Golden Circle: WHY -> HOW -> WHAT. WHY is the N1's inner conflict and belief gap, HOW is the mechanism/proof/change path, and WHAT is the product/CTA/next action only after belief shift.
- Require an N1 paradigm shift before CTA. Each page that participates in the shift must include `paradigm_shift_before`, `paradigm_shift_after`, and `paradigm_shift_trigger`.
- Gemini must output `golden_circle_role`, `why_message`, `how_message`, and `what_message` for every page so Codex can audit script order before Image2.

## Dialogue And Scene Rhythm Rules

Use these rules when the owner asks for stronger manga craft, long-form 60+ page scripts, `セリフだけ`, or a rally-style rewrite.

- Default page rhythm is 2-3 meaningful dialogue rallies per page when the scene is moving through conflict, education, or objection handling. A one-line page is reserved for a punchline, major emotional beat, reveal, or memorable quote.
- If the owner asks for an ideal-future hook, allow `自分でも信じられない...` -> `数ヶ月前...` as a future-to-flashback opening. Treat the future as an emotional promise, not a guaranteed outcome claim.
- Give the protagonist a contradiction that creates story pressure: polished outside but anxious inside, loving but self-blaming, expert-looking but stuck, or cool in public but panicking alone.
- Add a concrete pressure event before the offer appears: deadline, renewal notice, public/private shame gap, message from a desired person, social proof pressure, failed attempt, or money/time loss.
- The guide character must reframe through voice, teasing, care, contradiction, or lived perspective. Do not let the guide become a brochure reader.
- Product education must happen through dialogue, misunderstanding, pushback, demonstration, contents reveal, and realization. A static feature list is not enough.
- Require a `scene_transition_map` for any script with meaningful time/place/emotional phase changes. Label present, flashback, pinch event, mentor scene, product encounter, realization, future loop, and CTA when they exist.
- Require a `dialogue_page_rhythm_audit`: pages with 2-3 rallies, pages intentionally using one line, pages that should merge, and pages that need more conflict or product education.

## Required Inputs To Gather

Read the nearest available artifacts before writing the prompt:

- N1 / offer / desired new cognition: `n1_concept_hypothesis.json`, strategy brief, work order, or user brief.
- Primary facts: event/product source, CTA URL, date/time, speakers, offer, benefits, constraints.
- RAG validation and boundary files: `rag_search_validation.md`, `source_boundary_audit.json`, `rag_ingest_report.json`.
- Existing script or panel plan, if any: `manga_lp_script_v1.md`, `panel_manifest.json`, `image2_prompt_pack.json`.
- Relevant local rules: `AGENTS.md` and `manga-lp-orchestrator` when the work is manga LP or Image2-bound.
- Strategy and learning context: `n1_belief_shift_strategy.json`, promoted Learning RAG snippets, and any existing `manga_script_excellence_rubric_report.json`.
- Stage brief context: `manga_lp_session_os/start/stage_briefs/script_prebrief/stage_brief.json` or the nearest equivalent `stage_briefs/script_prebrief/stage_brief.json`. Use only `promote_final` learning returned through the stage brief as authority.

If an input is missing, mark it as a prompt assumption or next-step risk. Do not invent proof.

## Prompt Artifacts To Produce

Create two owner-facing files or sections:

1. `gemini_script_instruction_sheet.md`
   - purpose, role, source hierarchy, N1 strategy, sales promise, story requirements, psychology requirements, safety rules, output format, QA criteria.
2. `gemini_send_prompt.md`
   - a copy-pasteable prompt to send to Gemini.
   - It should include enough context to work standalone, but avoid dumping raw internal/private material.

When useful, also include a short `gemini_prompt_usage_note.md` with model/run guidance and what to paste back into Codex after Gemini responds.

## Model Guidance

- Standard model: `gemini-3.5-flash`.
- Runner defaults should prefer a single explicit Flash model, not a broad Pro-first cascade.
- If a project-specific script runner supports `*_GEMINI_SCRIPT_MODEL` or `*_GEMINI_SCRIPT_MODELS`, document the exact environment variable in `gemini_prompt_usage_note.md`.
- If Gemini 3.5 Flash adds risky safety/compliance text such as unconfirmed `free/short time/no sales contact` claims or excluded funnel routes, reject or soften those during Codex integration. The model choice does not override owner decisions or claim safety.

## Send Prompt Structure

Build the Gemini prompt in this order:

1. Mission: explain the exact deliverable and why it matters.
2. Role: assign CMO + sales writer + manga screenwriter + psychology-aware script doctor.
3. Hard goal: conversion target, CTA, and reader belief shift.
4. Stage brief: summarize `script_prebrief` status, prompt rules, blocked rules, QA gates, and next-run prevention. If it is `BLOCKED`, stop instead of generating a script prompt.
5. Strategy Intelligence Layer: product value, marketing strategy, marketing know-how, DPro market observation, article/ref LP structure, owned assets, and promoted manga LP learnings.
6. Source hierarchy: what is fact, what is hypothesis, what is market observation, what is forbidden.
7. N1: current belief, belief gap, brain competitor, anxieties, desired cognition, final resistance.
8. Golden Circle: force the story to move WHY -> HOW -> WHAT, with WHAT appearing after the reader's cognition has shifted.
9. Paradigm shift: define old cognition, new cognition, and the trigger scene/evidence/dialogue that flips the N1's internal model.
10. Story direction: title-call, page count, protagonist contradiction, pressure event, guide voice, conflict, reversals, proof beats, CTA.
11. Sales psychology requirements: specify techniques and where to use them.
12. Dialogue/page rhythm: specify 2-3 rally default, one-line impact page exceptions, scene transition map, and product education through conflict.
13. Character availability: list the first allowed page for every named character, mascot, AI agent, and meta proof element.
14. Foreshadow/payoff requirements: require a foreshadow map and payoff map.
15. Output format: request exact sections and machine-readable tables/JSON-like blocks where helpful.
16. QA/self-review: require Gemini to check sales usefulness, narrative pull, safety, no raw-copy reuse, Golden Circle, paradigm shift, and Image2 readiness.

## Output Requirements For Gemini

Ask Gemini to return:

- `strategy_read`: concise restatement of N1, belief shift, CTA, and key risks.
- `n1_belief_shift_strategy`: active N1, current belief, belief gap, brain competitor, desired new cognition, final resistance, Golden Circle path, and paradigm-shift trigger candidates.
- `title_call`: 3-7 candidate title-call lines, then one selected final version.
- `character_setup`: protagonist, guide, skeptic/pressure source, emotional role.
- `character_availability_timeline`: character or proof element, first allowed page, allowed foreshadowing, forbidden early appearance pages.
- `story_arc`: title-call plus the requested page count. Around 18-20 pages is acceptable for short LPs; 60 pages or 70-80 pages is acceptable when the owner requests a long manga script and the belief-shift rhythm supports it.
- `meta_proof_blocks`: when relevant, specify title-call, agent notice, embedded video/sample, case proof, CTA, and meta-epilogue as blocks with reader-state purpose.
- `scene_transition_map`: transition label, pages, place/time/emotional phase, why the transition exists, and what the reader should understand after it.
- `dialogue_page_rhythm_audit`: pages using 2-3 rallies, pages using one-line impact, pages needing merge, pages needing more conflict, and pages where product education is too static.
- `product_education_ladder`: misconception or old belief, scene/dialogue that challenges it, product mechanism taught, objection handled, and new cognition formed.
- `full_script`: for each page: page id, role, page rhythm, scene, scene transition label when relevant, emotional beat, dialogue rally count, `golden_circle_role`, `why_message`, `how_message`, `what_message`, `paradigm_shift_before`, `paradigm_shift_after`, `paradigm_shift_trigger`, `script_text`, `visible_text`, product education beat, panel intent, silent panel reason when any panel is textless, CTA or micro-hook, previous/next bridge, open loop, and next-page reason.
- `foreshadow_payoff_map`: planted detail, page planted, page paid off, payoff effect.
- `psychology_map`: technique, page, purpose, expected reader reaction.
- `objection_handling_map`: objection, page, answer, proof type.
- `sales_qa`: whether each page advances belief or CTA readiness, whether the total order is WHY -> HOW -> WHAT, and whether N1's brain has a real paradigm shift before CTA.
- `panel_intent_audit`: for every page or internal panel, identify its purpose; especially audit silent or low-text panels and choose `KEEP`, `ADD_LINE`, `ADD_VISUAL_MEANING`, `MERGE`, `DELETE`, or `REFRAME`.
- `image2_handoff_notes`: only reader-visible text and visual direction; no HTML overlay assumptions.

## Quality Bar

- The first 3 pages must make the N1 feel seen before explaining the product.
- The total story must follow Golden Circle: WHY -> HOW -> WHAT.
- The N1 must experience a paradigm shift before CTA; a feature explanation does not count.
- The midpoint must reframe the problem, not merely list features.
- Proof beats must feel like live demonstration and mechanism clarity, not hard claims.
- The CTA must answer the final resistance: "Will this work for my actual案件?"
- Page endings should create micro-curiosity for the next page.
- Dialogue should sound like a person under work pressure, not a brochure.
- Dialogue should advance the story through character conflict. Use 2-3 rallies on moving pages, and reserve one-line pages for a deliberate punch, quote, reveal, or emotional hit.
- Product education should be dramatized in scenes. If the reader learns only from a list, lecture, or static feature block, the script needs revision.
- CTA as story payoff: the CTA should resolve the reader's unfinished feeling after the final resistance is handled, not appear as a pasted command.
- Characters, mascots, AI agents, and proof blocks should appear only when their entrance advances the story. Early appearances without a clear foreshadowing role fail the prompt.
- One-line emotional pages should usually be one strong panel or two meaningful beats, not mechanically split into four panels.
- Silent panels are permission-based. Keep them only when they visibly create emotional pause, reaction, visual proof, suspense, transition, foreshadowing, payoff, or CTA readiness. If the silence would look like filler, generic laptop-watching, or a repeated reaction, add a short line, strengthen the visual meaning, merge, delete, or reframe it.
- If the script is safe but boring, it fails. If it is exciting but claim-risky, it also fails.

## Safety Red Lines

- No competitor script copy or close paraphrase.
- No DPro metrics as outcome proof.
- No confidential/private/client/internal numbers.
- No guaranteed improvement claims.
- No visible production labels such as speaker labels in parentheses, narrator labels, or prompt-only directions.
- No post-generation copy overlay assumption for static LP panels.
- No use of `hold` or `reject` learning as if it were promoted RAG evidence.
