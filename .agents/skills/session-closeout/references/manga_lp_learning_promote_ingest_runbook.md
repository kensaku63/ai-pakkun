# Manga LP Learning Promote-Only Ingest Runbook

## Purpose

Curated `promote_final` 候補を、実RAG投入の前に dry run で確認する手順です。

この段階では、metadata store、vector store、MCP、API、公開URL、画像生成、Squad beyond upload には触れません。投入される予定のchunk、learning_record、insight、rollback対象ID、BLOCKED扱いの中核ルールだけをpreviewします。

## Decision Policy

今回のレビュー判断は以下です。

- 21件のcurated候補は、文言強化後に投入準備へ進める。
- `Golden Circle WHY -> HOW -> WHAT`、`N1 paradigm shift`、`DPro outcome proof禁止`、`post-overlay禁止`、`competitor raw copy禁止` は制作停止級の中核ルールにする。
- Geminiは脚本中核エンジンとして扱い、CMO判断、心理学、DRM sales writing、漫画脚本、ページターン、CTA直前抵抗突破まで責任を持たせる。
- 次フェーズは、実投入ではなく promote-only ingest dry run とする。

## Input

```text
deliverables/manga-lp-learning-curation-20260517/
├── curated_learning_candidates.jsonl
├── merge_groups.json
├── curated_learning_review.md
├── promote_final_preview.json
├── hold_after_curation.json
├── reject_after_curation.json
└── curation_report.json
```

## Command

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python .agents/skills/session-closeout/scripts/dry_run_promote_manga_lp_learning.py \
  --curation-dir deliverables/manga-lp-learning-curation-20260517 \
  --out-dir deliverables/manga-lp-learning-promote-only-dry-run-20260517 \
  --project-id manga-lp-learning-os \
  --product-id cross-project-learning
```

## Outputs

| file | purpose |
|---|---|
| `promote_only_ingest_plan.json` | 実投入前の実行方針と停止条件 |
| `promote_only_chunks.preview.json` | 実投入時にchunk化される予定内容 |
| `ingest_diff_preview.json` | source/chunk/learning_record/insight/vectorの作成予定数 |
| `rollback_manifest.json` | 実投入後にrollbackする場合の予定ID |
| `blocked_rule_manifest.json` | 制作停止級に扱う中核ルール |
| `promote_only_ingest_review.md` | 人間レビュー用サマリー |
| `dry_run_report.json` | 件数、状態、実行境界の機械可読report |

## BLOCKED Rules

以下は、次回制作で失敗時にQA warningではなくBLOCKEDとして扱います。

- `golden_circle.why_how_what_sequence`
- `belief_shift.n1_paradigm_shift`
- `safety.no_post_overlay_static_surfaces`
- `safety.dpro_market_observation_only`
- `safety.competitor_structure_only`
- secret / credential / private client data
- raw competitor dialogue or copy

## Validation

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run pytest \
  tests/test_manga_lp_learning_promote_dry_run.py \
  tests/test_manga_lp_learning_curation.py \
  tests/test_manga_lp_learning_harvest.py \
  tests/test_manga_lp_learning_rag.py -q

git diff --check
```

## Real Ingest Gate

実RAG投入に進む場合は、必ずこのdry-run成果物を人間レビューし、次の条件を満たしてから別フェーズで実行します。

- `dry_run_report.json` の `rag_ingest_performed` が `false`
- `blocked_event_count` が `0`
- `promote_only_chunks.preview.json` にhold/rejectが混ざっていない
- `rollback_manifest.json` がある
- オーナーが投入OKを明示している
