# Manga LP Learning Curation Runbook

## Purpose

Harvest Dry Runで出たpromote候補を、そのままLearning RAGへ入れず、重複排除・抽象化・統合して、本当に次回制作へ効く `promote_final` 候補へ圧縮する手順です。

このRunbookのゴールはRAG投入ではありません。人間が確認できる curated promote候補を作るところまでです。

## Boundary

- 実RAG ingestはしない。
- raw archived session jsonlは読まない。
- 画像生成、MCP/API、公開URL、Squad beyond uploadには触らない。
- Dry Runのpromote候補をそのまま信じない。
- JSON pathだけの細かい候補は、人間が使える抽象ルールへ変換できない限りholdにする。
- `hold` と `reject` は `promote_final_preview.json` に混ぜない。

## Input

```text
deliverables/manga-lp-learning-harvest-dry-run-20260517/
├── learning_candidates.jsonl
├── promotion_report.json
├── promoted_rag_chunks.preview.json
└── promotion_review.md
```

## Command

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run python .agents/skills/session-closeout/scripts/curate_manga_lp_learning_candidates.py \
  --input-dir deliverables/manga-lp-learning-harvest-dry-run-20260517 \
  --out-dir deliverables/manga-lp-learning-curation-20260517 \
  --max-final-promote 40
```

## Curation Categories

- `gemini_script_excellence`
- `belief_shift`
- `golden_circle`
- `page_turn_hooks`
- `silent_panel_page_craft`
- `visible_text_script_text`
- `character_continuity`
- `qa_patterns`
- `multilingual_qa`
- `squad_beyond_upload_ops`
- `safety_boundary`

## Outputs

| file | purpose |
|---|---|
| `curated_learning_candidates.jsonl` | final promote候補だけを1行1候補で記録 |
| `merge_groups.json` | どのDry Run候補をどのclusterへ統合したか |
| `curated_learning_review.md` | 人間レビュー用の一覧 |
| `promote_final_preview.json` | RAG投入前preview。final promoteだけ |
| `hold_after_curation.json` | 細かすぎる候補、変換できない候補、優先度外候補 |
| `reject_after_curation.json` | safety等でrejectした候補 |
| `curation_report.json` | 件数、カテゴリ、TOP20 |

## Review Policy

`promote_final` は以下を満たす必要があります。

- 複数候補の重複が統合されている。
- `abstract_rule` が人間に読める制作ルールになっている。
- `prompt_update` がGemini/Image2/制作briefへ戻せる。
- `qa_update` が次回QAへ戻せる。
- `next_run_prevention` が次回工程で実行可能。
- `evidence_refs` と `input_event_ids` が残っている。

## Validation

```bash
UV_CACHE_DIR=/tmp/uv-cache uv run pytest \
  tests/test_manga_lp_learning_curation.py \
  tests/test_manga_lp_learning_harvest.py \
  tests/test_manga_lp_learning_rag.py -q

git diff --check
```
