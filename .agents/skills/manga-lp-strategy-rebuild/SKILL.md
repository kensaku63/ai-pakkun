---
name: manga-lp-strategy-rebuild
description: 漫画LP制作前にマーケ戦略を壁打ちして再構築するSkill。N1抵抗、公式LP導線、offer presentation、Learning RAG、DPro market_observationを統合し、制作前の戦略決定資料を作る時に使う。
metadata:
  trigger_keywords:
    - 戦略から再構築
    - マーケ戦略の壁打ち
    - strategy_wall_bounce
    - manga_lp_strategy_rebuild
    - デモ診断オファー 2.5
    - デモ診断オファー 戦略壁打ち
---

# manga-lp-strategy-rebuild

## 関連資産

- このSkill固有:
  - agents: `.agents/skills/manga-lp-strategy-rebuild/agents/openai.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/manga_lp_production.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/work_order_examples.md`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`
  - 近接Skill reference: `.agents/skills/manga-lp-orchestrator/references/manga_lp_learning_rag_design.md`, `.agents/skills/owned-asset-rag-builder/references/owned_asset_rag_playbook.md`

Use this skill when the owner wants to rebuild a manga LP or article LP strategy before scripting, especially when the request says `戦略から再構築`, `マーケ戦略の壁打ち`, `strategy_wall_bounce`, or `manga_lp_strategy_rebuild`.

This skill is a pre-production strategy engine. It produces decision artifacts and a handoff brief. It does not generate Image2 panels, write the final manga script, upload to Squad beyond, or publish.

## Core Contract

- Follow the current workspace and repo rules before memory or old chat context.
- GUI users do not need CLI commands. Treat natural-language requests like `デモ診断オファーを戦略壁打ちモードで再構築して` as a valid trigger.
- Start from N1 psychology, not demographic targeting alone: current belief, belief gap, brain competitor, anxiety, proof need, desired new cognition, and final CTA resistance.
- The target CV must be specific. If the LP hands off to an official page, judge the reader's motivation and objections after the click, not only the click itself.
- Treat DPro and competitor examples as `market_observation` only. Never use them as proof of CVR, sales, profit, No.1, or guaranteed outcomes.
- Treat official product/LP/form flow, owner-approved assets, and current source material as higher authority than strategy hypotheses.
- For static LP, article LP, manga LP, and banner production, important copy, CTA, dialogue, and visible labels must be designed for Image2-visible output. Do not assume later HTML/CSS/Pillow/SVG/canvas overlays.
- Separate `fact`, `source_evidence`, `market_observation`, `learning_rag`, `creative_hypothesis`, `assumption`, and `missing_info`.
- If source evidence is stale or the official flow changed, stop with a blocked handoff or mark the exact diff gate before recommending production.
- When the owner provides a long creative rally or back-and-forth, abstract it before strategy synthesis. Extract the protagonist contradiction, pressure event, ideal-future or mystery opening, scene transition phases, dialogue rhythm, product-education ladder, new-cognition sequence, CTA payoff, and claim constraints. Do not copy every owner line into future prompts.

## DPro Objective Classification Policy

- DPro正式分類は `dpro_ad_objective_raw` として保存し、実制作で使う分類は `canonical_ad_objective` として分ける。
- 分類根拠は `dpro_objective_classification` に残す。
- 原則はDPro MCPの `ad_objective` を正とし、`transition_type`、LP形状、CTA、遷移URLだけで `AWARENESS` を獲得扱いにしない。
- 違和感がある場合のみ、`ad_objective_override` と `ad_objective_override_reason` をセットで残す。理由なしmanual overrideは無効。
- demo_offer / デモ住宅診断 / デモ診断オファー / `example-offer.test` / `example-offer.test` 関連itemは例外として、DPro側が `AWARENESS` でも `canonical_ad_objective=acquisition` とする。
- 戦略資料では、競合・周辺広告のitem-level `ad_objective` が未確認なら `canonical_ad_objective=unknown` または `unknown_from_transition_aggregate` と明記し、獲得扱いにしない。

## Required Inputs

Gather or derive these before making a production recommendation:

- product/project name and current offer;
- final conversion target, including the post-click action;
- N1 definition and the N1's current belief state;
- official LP / diagnosis / form / LINE / booking flow URL or current local capture;
- existing run artifacts such as `final_decision.md`, `n1_belief_shift_strategy.json`, `qa-report.md`, and closeout manifests;
- product or owned-asset RAG source package when available;
- promoted manga LP Learning RAG snippets relevant to CTA resistance, diagnosis flows, proof, phone/LINE/meeting anxiety, and page rhythm;
- allowed scope of change: copy only, offer presentation, official LP/form, sales flow, or product changes.

If one of these is missing, write it into `missing_info_for_strategy.md` and continue only when a conservative assumption is safe.

## Recommended Local Docs

Read these repo docs when the work is inside `marketing_agentic_rag_os_spec_pack`:

- `AGENTS.md`
- `docs/agent_operating_doctrine.md`
- `docs/request_templates.md`
- `docs/request_templates.md`
- `.agents/skills/manga-lp-orchestrator/references/manga_lp_learning_rag_design.md`

For manga LP production after strategy approval, hand off to `manga-lp-orchestrator` and, when Gemini scripting is needed, `gemini-manga-lp-script-prompt-director`.

## Workflow

1. Resolve the target project and output directory.
   - Prefer `deliverables/<project>-<product>-strategy-rebuild-YYYYMMDD/`.
   - If the owner asks for `資料だけ`, do not run image generation, browser upload, or publish steps.
2. Build the evidence map.
   - Read the current repo rules and relevant source artifacts.
   - Run or reuse local RAG searches where available.
   - Recheck the current official flow if a URL is central to the CTA.
3. Run the official-flow diff gate.
   - Compare old source assumptions with the current official LP/form/LINE/booking flow.
   - Mark differences as `official_flow_diff`, `copy_risk`, `cta_resistance_risk`, or `owner_confirmation_needed`.
4. Run wall-bounce rounds.
   - `N1 Resistance Critic`: why this N1 would not continue after the manga LP.
   - `Offer Presentation Strategist`: how to make the same offer feel safer, more urgent, and more personally relevant.
   - `Official Flow Friction Auditor`: where the post-click diagnosis/LINE/phone/meeting path loses motivation.
   - `Manga LP Story Strategist`: what belief shift and story arc would make the click feel like the obvious next action.
   - `Owner Rally Abstraction Editor`: what reusable manga craft rules should be extracted from owner feedback without importing product-specific or risky claim language.
   - `Evidence Boundary Auditor`: what cannot be claimed and what proof is missing.
5. Synthesize the strategy.
   - Define the old belief, new cognition, paradigm-shift trigger, core promise, proof type, CTA readiness condition, and forbidden claims.
   - Separate copy/strategy changes from product or flow changes that require owner action.
6. Emit the required artifact set.
7. Decide whether production can start.
   - `PASS_TO_PRODUCTION`: handoff can go to manga LP script and Image2 planning.
   - `REVISE_STRATEGY`: strategy is usable but needs one more wall-bounce loop.
   - `OWNER_DECISION_REQUIRED`: product, official flow, legal, URL, or offer changes require the owner.
   - `BLOCKED_SOURCE_STALE`: official source or RAG evidence is too stale to proceed.

## Required Artifact Set

Produce these as Markdown or JSON in the output directory:

- `strategy_wall_bounce_brief.md`: owner-readable summary of the rebuilt strategy.
- `evidence_map.md`: source hierarchy, used files, RAG snippets, and evidence boundaries.
- `official_flow_diff_gate.md`: old assumptions vs current official flow and the impact on CTA motivation.
- `n1_belief_shift_strategy_v2.json`: current belief, belief gap, brain competitor, anxiety, proof need, desired new cognition, final resistance, and CTA readiness.
- `wall_bounce_rounds.md`: objections, counter-hypotheses, and decision logs from each lens.
- `owner_rally_abstraction.md`: source feedback summary, abstract manga-craft rules, prompt impact, QA impact, and excluded one-off instructions when an owner rally exists.
- `offer_presentation_rebuild.md`: changes to framing, proof order, diagnosis positioning, CTA copy intent, and post-click expectation setting.
- `manga_lp_rebuild_brief.md`: story promise, page-role strategy, character direction, proof beats, CTA placements, and Image2-visible text principles.
- `missing_info_for_strategy.md`: unresolved facts, owner questions, and stop conditions.
- `production_handoff.md`: copy-pasteable handoff for `manga-lp-orchestrator` or Gemini prompt direction when approved.

## Demo Strategy Rebuild Defaults

Use these defaults only as a sanitized distribution example unless the owner provides a real brief:

- Project/product: `demo-housing-diagnosis` / `demo-offer`.
- Primary purpose: move the N1 from vague comparison fatigue to a low-pressure diagnosis action on the official LP.
- N1: a person stuck between current dissatisfaction and fear of being sold to.
- Owner-updated premise: do not invent post-click sales flow, eligibility, legal claims, or pricing. Treat missing official-flow facts as blocking questions.
- Allowed change scope: offer presentation and manga LP framing can change. Product/form/sales-flow changes must be listed separately for owner action.
- Strategy question: how to make the N1 feel, before clicking, that the diagnosis is useful exploration rather than a sales trap.

## Quality Bar

- The strategy must make the CTA emotionally and logically natural for the specific N1.
- The manga LP must have a real belief shift before the CTA, not just feature explanation.
- The post-click official flow must be accounted for in the pre-click promise.
- Unsupported claims must be downgraded to hypotheses or removed.
- The handoff must be concrete enough for another agent to start scripting without re-litigating the strategy.
- If production is not safe, the blocked reason must be more useful than a vague `情報不足`.

## Stop Conditions

Stop and report instead of proceeding to production when:

- the target CV or post-click flow is unknown;
- the official LP/form flow appears materially different from the source package;
- required claims depend on unverified sales, CVR, profit, ranking, or guarantee proof;
- owner confirmation is required for offer, sales-flow, legal, or official-page changes;
- the user explicitly asked for strategy materials only.
