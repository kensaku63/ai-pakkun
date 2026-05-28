---
name: review-manga-lp
description: 漫画LP/記事LP漫画の脚本をGeminiにフィードバック、壁打ち、再構築してもらうためのコピペ用プロンプトを生成・表示するSkill。N1、新認知、商品教育、セリフ、場面転換、ページリズム、キャラクターの癖、CTA抵抗、Image2前提の画像内文字、安全claimをまとめ、特にセリフと漫画としての展開を最重要項目としてレビューさせる時に使う。
---

# review-manga-lp

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/review-manga-lp/scripts/` (build_prompt.py)
  - references: `.agents/skills/review-manga-lp/references/` (manga_lp_silent_panel_intent_audit_prompt.md, prompt_contract.md)
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/manga_lp_self_refine.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`
  - 近接Skill reference: `.agents/skills/manga-lp-orchestrator/references/manga_lp_script_excellence_rubric.md`

Use this skill when the owner wants Gemini feedback on a manga LP or article-LP manga script, especially when the feedback must judge both marketing strategy and manga craft. The most important review target is always the dialogue: whether the lines create character, conflict, product education, belief shift, page-turn momentum, and CTA readiness.

## Core Contract

- Output a copy-pasteable Gemini prompt. If the owner asks for a next-session finish prompt, versioned brush-up, or handoff, output a versioned startup prompt instead.
- Make Gemini act as a senior CMO, direct-response sales writer, ethical psychology-aware manga editor, and first-class screenwriter.
- Ask Gemini to give practical feedback, page/line references, and rewrite directions. Do not ask for internal chain-of-thought.
- Keep the prompt lean. Do not carry old one-off instructions that do not fit the current product, N1, offer, or requested output.
- If the owner asks for `セリフだけ`, do not force full `visible_text` or machine-readable QA sections. Still preserve Image2 reality by warning that final dialogue/CTA/important copy must be generated inside the image.
- If the owner asks for a full script review, include the full reader-facing script whenever available. If too long, preserve all dialogue and page transitions first; summarize lower-priority QA notes.
- Separate `fact`, `market_observation`, `creative_hypothesis`, `assumption`, and `missing_info`.
- Do not expose API keys, credentials, raw private URLs, client secrets, private customer data, or unapproved raw testimonials.
- DPro, competitor LPs, and public reference ads are `market_observation`, not proof of sales, CVR, profitability, or No.1.
- For static manga LP/Image2 surfaces, important copy, dialogue, CTA, speech bubbles, and visible labels must live inside generated images. Do not accept feedback that relies on later HTML/CSS/Pillow/SVG/canvas persuasive overlays.

## Rally-Derived Review Lens

When the owner provides a long back-and-forth like the demo_offer rent/video-book rally, extract the reusable learning instead of copying every instruction. The prompt should make Gemini check these points:

- **Dialogue drives progression**: the story should unfold through 2-3 natural rallies per page when useful. One-line pages are reserved for strong emotional hits, major reveals, or memorable quotes.
- **Scene transitions are explicit**: when time, place, emotional phase, or flashback changes, Gemini should label the transition and briefly state the scene.
- **Open with an aspirational or mysterious future when requested**: `自分でも信じられない...` -> `数ヶ月前...` can be strong if it creates curiosity and later payoff. It must not become an unsupported guaranteed future.
- **The protagonist has a memorable contradiction**: stylish but financially anxious, loving but self-blaming, cool outside but panicking inside, etc. The contradiction should create jokes, shame, desire, and action.
- **The protagonist is active and pressured**: add a real pinch event, deadline, social/romantic pressure, update notice, line message, or public/private gap that forces movement.
- **Guide character is not a lecturer**: the guide should have voice, charm, teasing, tenderness, or contradiction. They should reframe through conflict and care, not by reading a brochure.
- **Product education is dramatized**: the product/offer is taught through argument, misunderstanding, objection, demonstration, menu/contents reveal, and emotional realization, not a static feature list.
- **New cognition is built stepwise**: old belief -> discomfort -> contradiction -> reframing line -> concrete mechanism -> safe next action.
- **Comedy and emotion both work**: use catch lines, tsukkomi, callbacks, and big feelings, but keep the offer claim-safe.
- **Page count follows rhythm**: 18 pages, 60 pages, or 70-80 pages are all acceptable when requested. Gemini should compress or expand based on belief-shift rhythm, not arbitrary page count.
- **CTA is the story payoff**: the CTA should resolve the reader's unfinished feeling, not feel like a command pasted after the story.

## demo_offer / Home / Rent Claim Guardrails

Use this block only when the manga involves demo_offer, rent, home purchase, mortgage, real estate, or the video book `デモ資料`.

- Treat these as project-specific guardrails for this review skill. Do not propagate the demo_offer/rent wording into generic manga LP skills unless the target product is explicitly a rent, home, mortgage, or demo_offer offer.
- Primary CV is receiving the free video book on LINE. It is not home purchase, loan application, or appointment booking.
- The desired reader action is: `次の賃貸更新前に、知らないまま同じ選択をしないため、動画書籍で家賃の見方を確認する`.
- Let the character doubt the title. `家賃は払うな？怪しすぎるでしょ` is a useful skepticism beat.
- Reframe as: `買え`ではなく、`払う前に選択肢を知ろう`。
- Use the approved LINE anxiety treatment: `動画だけ見て終わってOK。相談は希望者だけ。`
- Avoid unverifiable no-contact guarantees such as `営業しません`, `強引な営業や勧誘はありません`, or `電話は来ません` unless source material explicitly supports them.
- Do not claim: 誰でも買える, 必ず得する, ローンが通る, 正社員なら通る, 初期費用0円, 住むだけで資産が増える, 家賃は完全にムダ, 賃貸は損, 買えば資産になる, NISAより確実, 副業より簡単, 家賃よりローンの方が安い, 将来値上がりする, 今買わないと損, 相談すれば必ず解決, あなただけの特別枠, 絶対, 確実, 最高, 完全, 誰でも, 必ず.
- Safer wording: `家賃を当たり前で終わらせない`, `払う前に選べるかを知る`, `買うかどうかの前に自分の場合を知る`, `得かどうかは人による。だから判断材料を持つ`.
- In feedback, ask Gemini to flag any ending where the reader feels forced to buy, book a meeting, or believe in a guaranteed better future. The correct endpoint is curiosity plus readiness to receive the video book first.

## Versioned Finish Handoff Prompt Contract

Use this mode when the owner says things like `次のセッションで仕上げ`, `ver1.2として作りたい`, `引き継ぎ書`, `最初に送るプロンプト`, or asks to make a strong manga LP brush-up prompt reusable.

The prompt must:

- state the previous version directory/RAG as source and the next version directory as destination;
- require RAG-first search of OCR, current story structure, CTA placement, N1 psychology, new cognition flow, proof/authority gaps, scene rhythm, and dialogue weaknesses;
- summon three separated wall-bounce role pairs:
  - `心が動く脚本家 x 漫画家`
  - `セールスライター x マーケター`
  - `N1の代弁者 x 購買抵抗破壊者`
- ask for a stronger manga LP, not a shallow microcopy patch;
- allow page additions, merges, and one-page full-impact panels when they improve belief shift, proof, CTA resistance handling, or manga entertainment;
- make dialogue refinement the highest-priority craft target;
- include CTA placement and CTA-after-click continuation only when relevant to the offer and current funnel;
- preserve evidence boundaries: DPro/competitors are `market_observation`, owner/current LP RAG is source context, and unproven claims remain hypotheses.

## Inputs To Gather

Prefer the nearest available project or run directory.

Priority sources:

- Strategy/RAG:
  - `n1_concept_hypothesis.json`
  - `manga_lp_rag_brief.md`
  - `evidence_map.md`
  - `missing_info.md`
  - `final_decision.md`
  - `manga_lp_strategy*.md`
  - `logline_and_character*.md`
  - `character_bible*.md`
  - `script_qa*.md`
- Canonical script/dialogue:
  - `manga_lp_script*_from_gemini.md`
  - `manga_lp_script*.md`
  - `image2_prompt_pack*.json`
  - `panel_manifest.json`
  - `speech_bubble_contract.json`
- Generated-copy checks:
  - OCR transcripts and QA reports may be used as generated-output evidence, but they are not the canonical script unless no better source exists.

If source files are missing, write the prompt with `missing_info_for_feedback` instead of inventing proof.

## Default Workflow

1. Confirm target project/run/script directory when multiple candidates exist.
2. Read strategy/RAG sources and script/dialogue sources.
3. Build a Gemini prompt in this order:
   - mission
   - role
   - source hierarchy and safety boundaries
   - product/offer context
   - N1 and desired new cognition
   - old belief, belief gap, brain competitor, purchase/CTA anxiety
   - story promise, protagonist contradiction, guide role, pressure event
   - dialogue/page rhythm rules from the rally-derived lens
   - full page-by-page script or dialogue-only script
   - required feedback output format
4. Require Gemini to review every important page and line. The response should include:
   - overall verdict: PASS / REVIEW / BLOCKED
   - strategy diagnosis
   - manga/story diagnosis
   - N1/new-cognition diagnosis
   - product education diagnosis
   - page-by-page review
   - dialogue line review as the most important section
   - scene transition and rhythm review
   - character voice and chemistry review
   - foreshadowing/payoff review
   - CTA readiness and safety fixes
   - top-priority rewrite instructions
   - a copy-pasteable regeneration prompt
5. Display the prompt to the owner. If long, also write it to a `.md` artifact and show the path.

## Helper Script

Use the included helper when the user asks to generate the prompt from local artifacts:

```bash
python3 .agents/skills/review-manga-lp/scripts/build_prompt.py \
  --project-dir /path/to/manga-lp-project \
  --out /path/to/gemini_manga_lp_feedback_prompt.md
```

Optional flags:

- `--run-dir /path/to/generated-run-or-script-dir`
- `--script-path /path/to/canonical-script-or-prompt-pack`
- `--title "Gemini manga LP feedback prompt"`
- `--max-source-chars 12000`
- `--prompt-kind review|next-session-brushup`
- `--version-label "ver1.2"`
- `--next-dir /path/to/next-version-output`

The helper performs light redaction and never calls external APIs.

## Quality Bar

- Gemini should understand the strategy before reviewing the script.
- Gemini should treat dialogue as the highest-priority conversion and entertainment layer.
- The review should make the script more dramatic, not merely safer.
- The first act should make the N1 feel seen before explaining the offer.
- The story should follow WHY -> HOW -> WHAT unless the owner explicitly requests a different structure.
- The N1 must experience a real paradigm shift before CTA.
- Product education should be embodied in scenes, objections, and character realization.
- Page endings should create micro-curiosity for the next page.
- The owner should be able to paste Gemini's review back into Codex and ask for a concrete revision plan.
