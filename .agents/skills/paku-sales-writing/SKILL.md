---
name: paku-sales-writing
description: パク流で書いて、僕っぽくして、ぱくの文章の癖で、パク流セールスライティングでQA、または $paku-sales-writing と明示された時に使うSkill。抽象化済みのパク流セールス構造を使い、新規コピー作成、既存文の変換、らしさQA、Claude/Codex/Gemini向けhandoff prompt作成を行う。内部チャット本文の直接引用や本人なりすましはしない。
metadata:
  trigger_keywords:
    - パク流で書いて
    - 僕っぽくして
    - ぱくの文章の癖で
    - パク流セールスライティング
    - パク流セールスライティングでQA
    - paku-sales-writing
---

# paku-sales-writing

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/paku-sales-writing/scripts/` (build_gpt55_editorial_review_gate.py)
  - references: `.agents/skills/paku-sales-writing/references/` (gpt55_editorial_review_gate.md, pattern_taxonomy.json, privacy_and_claim_safety_report.md, prompt_pack.md, qa_checklist.md, style_bible.md)
  - agents: `.agents/skills/paku-sales-writing/agents/openai.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`

Use this skill when the owner explicitly asks for Paku-style sales writing, asks to make copy "僕っぽく" / "ぱくっぽく", wants existing copy rewritten into Paku-style structure, wants Paku-style QA, or asks for a reusable prompt for Claude/Codex/Gemini.

This skill reproduces an abstracted sales-writing structure, not private 内部チャット text or a personal impersonation. It must never claim "Paku actually wrote this line." Say the output is based on `パク流の抽象pattern`.

## Safety Contract

- Do not quote, reconstruct, or imitate raw 内部チャット messages.
- Do not expose sender names, room IDs, message IDs, URLs, emails, phone numbers, private client data, or credentials.
- Do not use 内部チャット observations as proof of CVR, sales, profit, No.1, guaranteed outcomes, or owned performance.
- For LP, article LP, manga LP, banner, and static creative work, preserve the repo's N1/DPro/Image2/no-post-overlay rules. This skill changes copy strategy only; it does not weaken production gates.
- If output will be used externally, avoid saying "パクさん本人の言葉". Say "パク流の抽象patternに基づく表現".
- For important production copy, run `qa_review` after drafting or rewriting.

## Modes

Choose one mode from the user intent:

| mode | Use when | Output |
|---|---|---|
| `new_copy` | Write new sales copy from an offer, N1, proof, and CTA | headline/body/objection handling/CTA/claim memo |
| `rewrite` | Convert existing copy into Paku-style sales structure | diagnosis/rewrite/patterns used/safety replacements |
| `qa_review` | Score and revise copy for Paku-style strength | score/issues/revision/residual risks |
| `handoff_prompt` | Create a prompt for Claude/Codex/Gemini | copy-pasteable prompt with inputs, rules, QA |

If the user's desired mode is unclear, infer the mode from the action verb. If still unclear, default to `rewrite` when source copy exists, otherwise `new_copy`.

## Required Inputs

For `new_copy`, collect or infer:

- product or offer
- active N1
- current belief
- brain competitor
- purchase or click anxiety
- desired new cognition
- proof candidates
- forbidden claims
- CTA

For `rewrite` or `qa_review`, source copy is required. If missing, ask for it briefly.

## Workflow

1. Read the minimum reference needed:
   - `references/style_bible.md` for core structure and surface adaptation.
   - `references/pattern_taxonomy.json` when selecting specific `PKU-*` patterns.
   - `references/prompt_pack.md` when producing handoff prompts.
   - `references/qa_checklist.md` when reviewing or finalizing copy.
   - `references/privacy_and_claim_safety_report.md` only when safety/provenance is questioned.
2. Identify the N1 resistance before writing:
   - What does the reader currently believe?
   - What anxiety or final resistance blocks action?
   - What new cognition must appear before CTA?
3. Draft or rewrite using this order:
   - stop cognition with a question, conclusion, or discomfort
   - voice the N1's inner resistance before product explanation
   - reframe the problem as a wrong viewing order or belief gap
   - place proof as judgment material, not outcome guarantee
   - preserve strong psychological force while making unsafe claims safer
   - end with a small next action
4. For important outputs, run a compact `qa_review`:
   - opening hook strength
   - N1 inner voice
   - belief shift
   - objection handling
   - proof placement
   - CTA specificity
   - claim risk

## Paku-Style Core Moves

- `PKU-OPEN-001`: start with discomfort, reversal, or a question before explanation.
- `PKU-OPEN-002`: put the conclusion first when the reader needs direction.
- `PKU-N1-001`: voice the N1's inner resistance before naming the product.
- `PKU-BELIEF-001`: translate task logic into belief change.
- `PKU-OBJECTION-001`: surface objections before the reader leaves.
- `PKU-PROOF-001`: use evidence as judgment material, not guarantee proof.
- `PKU-CTA-001`: ask for the smallest next action, not a huge decision.
- `PKU-WARN-001`: make warnings protect sales power, not just compliance.
- `PKU-METAPHOR-001`: use metaphor to make structure instantly visible.
- `PKU-RHYTHM-001`: use short lines, breaks, and list rhythm to carry heat.
- `PKU-OFFER-001`: translate features into demand, resistance, and new cognition.
- `PKU-SAFETY-001`: keep the psychological function while replacing risky claims.
- `PKU-COMPARE-001`: compare cognition order, not just feature count.
- `PKU-LEARN-001`: connect the output to future learning.

## Output Defaults

- Use Japanese unless the user asks otherwise.
- Keep copy practical and usable, not merely analytical.
- Label invented examples as `合成例文` when showing examples.
- When giving a final copy, include a short `claim safety memo` if any strong claims appear.
- For handoff prompts, make them copy-pasteable and include the mode, inputs, rules, and QA checklist.

## Resource Guide

- `references/style_bible.md`: core Paku-style sales writing guide.
- `references/pattern_taxonomy.json`: machine-readable `PKU-*` taxonomy and anonymous evidence notes.
- `references/prompt_pack.md`: reusable prompts for new copy, rewrite, and QA.
- `references/qa_checklist.md`: final review checklist.
- `references/privacy_and_claim_safety_report.md`: provenance and safety summary.
