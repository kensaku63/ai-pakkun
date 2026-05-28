# Manga LP Learning Harvest Runbook

## Purpose

過去の制作セッション全体を俯瞰し、漫画LP Learning RAGへ将来promoteできる学び候補を安全に収穫・スコアリングするためのDry Run手順です。

このRunbookのゴールはRAG投入ではありません。`promotion_review.md` を作り、人間が確認できるpromote候補を出すところまでです。

## Boundary

- 実RAG ingestはしない。
- public MCP toolは増やさない。
- 既存LP、公開URL、MCP、API、画像生成、Squad beyond uploadには触らない。
- raw archived session jsonlは初回では読まない。`next_harvest_targets.md` に次フェーズ候補として列挙するだけにする。
- `hold` と `reject` は `promoted_rag_chunks.preview.json` に混ぜない。

## Source Tiers

Tier 1:

- `$HOME/.codex/memories/MEMORY.md`
- `docs/distribution_run_log.md`
- `.agents/skills/session-closeout/references/manga_lp_feedback_learning_playbook.md`
- `.agents/skills/manga-lp-orchestrator/references/manga_lp_learning_rag_design.md`
- `.agents/skills/manga-lp-orchestrator/references/manga_lp_script_excellence_rubric.md`
- `.agents/skills/market-analysis-rag-builder/references/marketing_strategy_rag_connection.md`

Tier 2:

- Tier 1から参照された `rollout_summaries/*.md`
- `deliverables/**/final_decision.md`
- `deliverables/**/qa-report.md`
- `deliverables/**/owner_feedback_abstraction_log.md`
- `deliverables/**/panel_intent_map.json`
- `deliverables/**/*audit*.json`
- `deliverables/**/multilingual_comparison_qa_report.json`
- `deliverables/**/squad_beyond_mcp_upload_gate.json`

Tier 3:

- raw archived session jsonl。初回対象外。

## Command

```bash
uv run python .agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py \
  --mode finish \
  --project-id <project-id> \
  --product-id <product-id> \
  --session-dir <session-dir> \
  --out-dir <session-dir>/manga_lp_session_os
```

## Outputs

| file | purpose |
|---|---|
| `learning_source_index.json` | どのソースをindex化したか。raw jsonlを読んでいないことも記録する |
| `learning_candidates.jsonl` | Learning Event候補の全行 |
| `learning_score_report.json` | score集計とpromote候補TOP |
| `promotion_review.md` | 人間レビュー用の読み物 |
| `promotion_report.json` | promote / hold / reject 件数と理由 |
| `promoted_rag_chunks.preview.json` | promote候補だけのRAG chunk preview。未投入 |
| `rejected_safety_findings.json` | safety gateでrejectした候補 |
| `next_harvest_targets.md` | 次に深掘りすべきrollout/deliverables/raw jsonl候補 |

## Scoring

Safety Gateを先に通します。以下は点数に関係なく `reject` です。

- secret/client/private data
- raw competitor dialogue/copy
- DPro outcome proof
- post-overlay persuasive copy
- unsupported one-off preference

残った候補を0-4点で評価します。

- `evidence_strength`
- `reuse_value`
- `actionability`
- `belief_shift_impact`
- `script_excellence_impact`
- `qa_prevention_value`
- `abstraction_quality`

Promote目安:

- safety flagsなし
- `evidence_strength >= 3`
- `reuse_value >= 3`
- `actionability >= 3`
- `abstraction_quality >= 3`
- `total >= 22`

## Review Steps

1. `promotion_review.md` のPromote Candidates TOP20を見る。
2. `rejected_safety_findings.json` で過検出/不足検出がないか確認する。
3. `promoted_rag_chunks.preview.json` にhold/rejectが混ざっていないことを確認する。
4. 人間確認後、別フェーズでpromote-only ingestを明示依頼する。

## Validation

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run pytest \
  tests/test_manga_lp_learning_harvest.py \
  tests/test_manga_lp_learning_rag.py \
  tests/test_manga_lp_script_excellence.py \
  tests/test_agent_instruction_governance.py -q

git diff --check
```
