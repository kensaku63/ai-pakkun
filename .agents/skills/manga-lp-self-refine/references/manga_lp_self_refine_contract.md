# Manga LP Self-Refine Instruction Contract

## Purpose

漫画LP Self-Refine Instruction Contract は、漫画LPの改善判断を1つの万能レビューに潰さず、観点別のreview lanesへ分解するためのv1契約です。

Canonical path: `.agents/skills/manga-lp-self-refine/references/manga_lp_self_refine_contract.md`

execution owner is main Codex. review lanes are separated. 批評人格は分けますが、Image2生成、ファイル編集、RAG ingest、外部upload、publish、final QA責任はメインCodexまたはローカルscriptが持ちます。

## Dry-Run Boundary

- Output directory: `<session_dir>/manga_lp_self_refine/`
- 元artifactは上書きしない。
- raw archived session JSONLを読まない。
- RAG ingestしない。
- Image2、Gemini、DPro MCP、Squad beyond uploadは実行しない。
- Existing deliverables can be reviewed in read-only dry-run mode.
- Static manga LP fixes must preserve Image2 no-post-overlay. Do not add persuasive copy, speech bubbles, CTA labels, claim text, or brand proof after generation by HTML/CSS/Pillow/SVG/canvas.
- DPro stays `market_observation`. DPro proxy metrics do not prove CVR, sales, profit, No.1, or guaranteed outcomes.

## Review Lanes

| lane | primary question | canonical inputs | output focus |
|---|---|---|---|
| `n1_belief_shift` | N1の旧認知から新認知へ本当に動いたか | `n1_belief_shift_strategy.json`, `strategy_brief.md`, `n1_concept_hypothesis.json` | belief gap, missing proof, unsafe claims |
| `script_dialogue` | セリフと脚本が漫画として読ませ、商品教育を会話で進めているか | `manga_script_excellence_rubric_report.json`, canonical script, `speech_bubble_contract.json` | dialogue fixes, Golden Circle, paradigm shift, 2-3 rally rhythm |
| `sales_cta` | CTA直前抵抗と申込不安が物語の回収として処理されているか | CTA pages, `final_decision.md`, `qa-report.md` | CTA resistance map, story payoff, risk reversal, safe claim plan |
| `page_craft` | コマ数、無言コマ、場面転換、ページ意図が読者状態を進めているか | `panel_intent_map.json`, `silent_panel_intent_audit.json`, `manga_page_craft_report.json`, `scene_transition_map.json`, `dialogue_page_rhythm_audit.json` | merge/delete/reframe/add-line decisions |
| `image2_ocr_qa` | 生成物として読めるか、話者/文字/キャラ/出所が壊れていないか | `generated-image-ocr.json`, `speech_bubble_speaker_audit.json`, `image_provenance_audit.json` | Image2 regeneration targets and QA retests |
| `learning_curator` | 今回の失敗/成功を次回使える学習候補へ抽象化できるか | `owner_feedback_abstraction_log.md`, `session_knowledge_manifest.md`, `learning_candidates.jsonl` | promote / hold / reject proposal |

## Canonical Report Schema

`manga_lp_self_refine_report.json` is the machine-readable contract. `manga_lp_self_refine_review.md` is the Japanese owner-facing review.

P2 helper outputs are `manga_lp_self_refine_prompt_pack.md` and `learning_candidates_dry_run.jsonl`. They are dry-run only reviewer aids. They do not authorize Image2/Gemini/DPro/Squad beyond execution, source artifact mutation, or RAG ingest.

<!-- manga_lp_self_refine_report_schema -->
```json
{
  "status": "REVIEW",
  "lanes": {
    "n1_belief_shift": {
      "inputs": ["n1_belief_shift_strategy.json"],
      "checks": ["active N1", "current belief", "belief gap", "desired new cognition", "final CTA resistance"],
      "decision": "REVIEW",
      "evidence_refs": [],
      "required_actions": ["Fill missing belief-shift evidence before Image2 regeneration."],
      "missing_inputs": ["strategy_brief.md", "n1_concept_hypothesis.json"]
    },
    "script_dialogue": {
      "inputs": ["manga_script_excellence_rubric_report.json", "speech_bubble_contract.json"],
      "checks": ["WHY -> HOW -> WHAT", "paradigm shift trigger", "dialogue quality", "2-3 rally page rhythm", "one-line impact page exception", "product education through dialogue", "visible_text normalization"],
      "decision": "REVIEW",
      "evidence_refs": [],
      "required_actions": ["Rewrite brochure-like dialogue before production approval."],
      "missing_inputs": []
    },
    "sales_cta": {
      "inputs": ["final_decision.md", "qa-report.md"],
      "checks": ["CTA readiness", "final resistance", "risk reversal", "CTA as story payoff", "safe claims"],
      "decision": "REVIEW",
      "evidence_refs": [],
      "required_actions": ["Clarify CTA resistance handling and unsupported claim boundaries."],
      "missing_inputs": []
    },
    "page_craft": {
      "inputs": ["panel_intent_map.json", "silent_panel_intent_audit.json", "scene_transition_map.json", "dialogue_page_rhythm_audit.json"],
      "checks": ["page rhythm", "2-3 rally pages", "one-line impact pages", "scene transition clarity", "reader_state_delta", "silent panel permission", "previous_next_bridge"],
      "decision": "REVIEW",
      "evidence_refs": [],
      "required_actions": ["Merge, delete, reframe, or add meaning to weak panels."],
      "missing_inputs": ["silent_panel_intent_audit.json"]
    },
    "image2_ocr_qa": {
      "inputs": ["generated-image-ocr.json", "speech_bubble_speaker_audit.json", "image_provenance_audit.json", "no_image_overlay_report.json"],
      "checks": ["OCR readability", "speaker attribution", "CTA text", "character consistency", "Image2 provenance", "no post-overlay"],
      "decision": "REVIEW",
      "evidence_refs": [],
      "required_actions": ["Regenerate failed pages through Image2 and rerun OCR/provenance QA."],
      "missing_inputs": ["image_provenance_audit.json", "no_image_overlay_report.json"]
    },
    "learning_curator": {
      "inputs": ["owner_feedback_abstraction_log.md", "session_knowledge_manifest.md", "learning_candidates.jsonl", "promotion_report.json"],
      "checks": ["concrete_observation", "abstract_rule", "prompt_update", "qa_update", "next_run_prevention", "safety flags"],
      "decision": "REVIEW",
      "evidence_refs": [],
      "required_actions": ["Keep learning as promote / hold / reject proposal until curated ingest."],
      "missing_inputs": ["promotion_report.json"]
    }
  },
  "blocked_issues": [],
  "regeneration_targets": [],
  "learning_candidates": [],
  "review_prompt_pack": {
    "path": "<session_dir>/manga_lp_self_refine/manga_lp_self_refine_prompt_pack.md",
    "lanes": ["n1_belief_shift", "script_dialogue", "sales_cta", "page_craft", "image2_ocr_qa", "learning_curator"],
    "dry_run_only": true
  },
  "learning_candidates_jsonl": {
    "path": "<session_dir>/manga_lp_self_refine/learning_candidates_dry_run.jsonl",
    "status": "dry_run_only",
    "rag_ingest_performed": false,
    "record_count": 0
  },
  "next_actions": ["Write manga_lp_self_refine_review.md and decide whether to regenerate, hold, or finish."]
}
```

## Required Review Markdown

`manga_lp_self_refine_review.md` should contain:

- Overall status: `PASS`, `REVIEW`, or `BLOCKED`.
- Lane summary for all six lanes.
- Regeneration targets with page IDs and the reason for Image2 regeneration.
- Missing artifacts and missing evidence.
- Learning candidates and promote / hold / reject proposal.
- Explicit note that the dry-run did not edit source artifacts, did not read raw archived session JSONL, and did not perform RAG ingest.

## Lane Prompt Pack

`manga_lp_self_refine_prompt_pack.md` is a lane-specific reviewer prompt pack for:

- N1 reviewer
- Script/dialogue doctor
- Sales CTA reviewer
- Page craft auditor
- Image2/OCR QA auditor
- Learning curator

The prompt pack is not an execution plan. It must tell reviewers: do not execute Image2, Gemini, DPro MCP, Squad beyond upload, or RAG ingest; do not read raw archived session JSONL; do not overwrite source artifacts; and route persuasive-copy fixes back to Image2 regeneration or upstream script/page-plan revision rather than post-overlay fixes.

## Learning Candidate JSONL

`learning_candidates_dry_run.jsonl` is a dry-run only conversion of report-level learning candidates. It can be used as curation input, but it is not a promoted Learning RAG artifact and must keep `rag_ingest_performed=false` and `used_as_rag_authority=false`.

## BLOCKED Conditions

- N1, current belief, desired new cognition, proof need, or final resistance is missing and no upstream strategy artifact supplies it.
- Golden Circle `WHY -> HOW -> WHAT` or N1 paradigm shift is absent.
- Moving pages read as lecture cards instead of 2-3 dialogue rallies, or one-line pages lack a deliberate impact reason.
- Product education is only a static feature list and does not appear through misunderstanding, objection, demonstration, or realization.
- Static persuasive copy is proposed as post-Image2 overlay.
- DPro is used as owned CVR, sales, profit, No.1, or guaranteed outcome proof.
- OCR or visual QA finds unreadable key copy, wrong speaker attribution, production-label leakage, or character identity drift in a customer-facing panel.
- Learning candidates include secrets, private/client data, raw competitor dialogue, DPro-as-outcome-proof claims, or post-overlay persuasive-copy guidance.

## Existing Artifact Connection

Self-refine reads the following when available and records missing sources explicitly:

- `n1_belief_shift_strategy.json`
- `manga_script_excellence_rubric_report.json`
- `panel_intent_map.json`
- `scene_transition_map.json`
- `dialogue_page_rhythm_audit.json`
- `generated-image-ocr.json`
- `speech_bubble_speaker_audit.json`
- `owner_feedback_abstraction_log.md`
- `session_knowledge_manifest.md`

This contract complements `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode start|self-refine|finish|full`. Session start supplies stage briefs; self-refine reviews current quality; session finish captures learning candidates.

When finish runs after self-refine, it may index `manga_lp_self_refine_report.json`, `manga_lp_self_refine_review.md`, and `learning_candidates_dry_run.jsonl` as `learning_candidate_material_only`. It must not index `manga_lp_self_refine_prompt_pack.md` as a learning source, because that file is reviewer instruction text, not session evidence.

## CLI Usage

Standalone dry-run:

```bash
uv run python .agents/skills/manga-lp-self-refine/scripts/run_manga_lp_self_refine.py \
  --project-id <project_id> \
  --product-id <product_id> \
  --session-dir <deliverable_dir>
```

Session OS mode:

```bash
uv run python .agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py \
  --mode self-refine \
  --project-id <project_id> \
  --product-id <product_id> \
  --session-dir <deliverable_dir>
```

Both commands write to `<session_dir>/manga_lp_self_refine/` by default and do not perform Image2, Gemini, DPro MCP, Squad beyond upload, or RAG ingest. P2 helper outputs are `manga_lp_self_refine_prompt_pack.md` and `learning_candidates_dry_run.jsonl`.
