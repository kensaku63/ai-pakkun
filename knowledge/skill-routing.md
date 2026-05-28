# Skill Routing

AIパクくん2.3の作業は、必ず目的に合う `.agents/skills/<name>/SKILL.md` を入口にして始める。`identity.md` から本ファイルへ来た後、目的別に1つの入口Skillを選び、その `SKILL.md` を読む。

## 3段ルーティング

1. `identity.md` で役割と判断基準を確認
2. 本ファイルで目的別に入口Skillを選ぶ（表形式の詳細は `docs/skills_index.md`）
3. `.agents/skills/<name>/SKILL.md` を開き、冒頭の「関連資産」セクションから scripts / references / templates / 共有資産の場所を確認

## 入口の選び方

- 商品理解RAGを作る: `product-analysis-rag-builder`
- 市場/DPro観測からN1を作る: `market-analysis-rag-builder` または `n1-insight-strategy-refiner`
- 参考記事LP/LPを構造化する: `article-ref-rag-builder`
- 自社素材をRAG化する: `owned-asset-rag-builder`
- 記事LP/LPを制作する: `article-lp-agent-orchestrator`
- 漫画LPを新規制作する: `manga-lp-orchestrator`
- 漫画LPの戦略から再構築する: `manga-lp-strategy-rebuild`
- Geminiへ漫画LP脚本依頼を作る: `gemini-manga-lp-script-prompt-director`
- 漫画LPの脚本やセリフを強くする: `manga-lp-self-refine` または `review-manga-lp`
- パク流セールスライティング: `paku-sales-writing`
- バナーを制作する: `banner-generator`
- 短尺広告を制作する: `short-ad-generator`
- 生成済みLP画像を最適化する: `lp-image-optimizer`
- Notion DBへ大量投入する: `notion-bulk-insert`
- Squad beyondへ下書きアップロードする: `squad-beyond-draft-uploader`
- 作業を閉じて引き継ぐ: `session-closeout`

複数Skillを使う場合も、最初に入口Skillを明示してから段階的に進める。

## Skill配下の資産（Claude Skills 公式構造）

各 `.agents/skills/<name>/` は次の構造で資産を持つ:

- `SKILL.md`: 入口（必須）
- `scripts/`: skill固有のスクリプト
- `references/`: skill固有のリファレンスドキュメント
- `templates/`: skill固有のテンプレート
- `agents/`: subagent 設定
- `examples/`: 利用例
- `presets.yaml` / `templates.yaml`: skill固有の設定

## 共有資産（複数Skillから参照）

- `tools/`: skill横断スクリプト
  - `run_with_gui_env.zsh` / `run_with_gui_env.py`: production preflight 前の env 注入
  - `dpro_mcp_bridge.mjs`: DPro MCP bridge
  - `gemini_model_policy.mjs`: Gemini モデル選択ポリシー
- `knowledge/`: 運用原則・ルーティング・workflows
  - `skill-routing.md`（本ファイル）
  - `operating-principles.md`
  - `production-gates.md`
  - `workflows/`: 複数Skillをまたぐ手順（article_lp_or_lp, banner_generation, manga_lp_production, manga_lp_self_refine, rag_to_creative_pipeline）
- `templates/`: 共通テンプレート
  - `work_order_minimum.yaml`
  - `work_order_examples.md`
  - `blocked_handoff.md`
- `docs/`: 配布・運用ドキュメント（運用正本）
  - `agent_operating_doctrine.md`
  - `request_templates.md`
  - `distribution_run_log.md`
  - `release_checklist.md`
  - その他、配布・実装・仕様ドキュメント

skill固有のスクリプトは `tools/` に置かず、skill固有のリファレンスは `docs/` に置かない。すべて該当 Skill の `scripts/` または `references/` に集約する。
