# Skills Index

一次入口は `knowledge/skill-routing.md` です。本ファイルは表形式の補助インデックスです。`identity.md` → `knowledge/skill-routing.md` → `.agents/skills/<name>/SKILL.md` の3段ルーティングで作業を進めます。

各 Skill の正本は `.agents/skills/<name>/SKILL.md` です。SKILL.md の冒頭「関連資産」セクションに、そのSkillの `scripts/`, `references/`, `templates/`, `agents/`, `examples/` と共有資産（`tools/`, `knowledge/`, `templates/`, `docs/`）の場所が一覧されています。

| Skill | 前提 | 使う時 | 主な成果物 | 次Skill | 止まる条件 |
|---|---|---|---|---|---|
| `product-analysis-rag-builder` | 商品資料 | 商品理解RAGを作る | taxonomy、USP仮説、コアコンピタンス | `market-analysis-rag-builder` | 商品資料不足、claim risk |
| `market-analysis-rag-builder` | 商品RAGまたは市場keyword | DPro/市場観測から需要を整理する | STP、positioning、良需要セグメント | `n1-insight-strategy-refiner` | DPro MCP不足、観測不足 |
| `n1-insight-strategy-refiner` | 商品/市場の仮説 | N1、新認知、最後の抵抗を詰める | N1 cognition map、offer objection map | 制作入口Skill | N1が属性だけ |
| `article-ref-rag-builder` | 参考URL/HTML/承認済みsource | 参考記事LP/LPを構造化する | block sequence、構造テンプレ | `article-lp-agent-orchestrator` | token付きURL、権利不明素材 |
| `owned-asset-rag-builder` | 自社素材 | 自社素材をRAG化する | creative_asset chunks、asset manifest | 制作入口Skill | 顧客/人物許諾不明 |
| `article-lp-agent-orchestrator` | 商品/N1/参考構造 | 記事LP/LPを戦略から制作する | strategy brief、LP/article LP | QA/closeout | phase未固定、preflight blocking |
| `manga-lp-orchestrator` | 商品/N1/参考構造/素材 | 漫画LPを本番制作する | session start、脚本、Image2、QA | `manga-lp-self-refine` | N1/offer/evidence不足 |
| `manga-lp-strategy-rebuild` | 漫画LP制作前の戦略再構築 | 戦略から壁打ちして再構築する | 戦略決定資料、handoff brief | `manga-lp-orchestrator` | 公式flow不明、claim risk |
| `gemini-manga-lp-script-prompt-director` | stage brief | Geminiへ漫画LP脚本を書かせる | instruction sheet、send prompt | `review-manga-lp` | stage brief blocking |
| `review-manga-lp` | script draft | Geminiへ脚本レビューさせる | copy-paste review prompt | `manga-lp-orchestrator` | source script不足 |
| `manga-lp-self-refine` | 既存漫画LP成果物 | 漫画LPを読み取り専用で改善判断する | self-refine report、review | 再生成/closeout | Image2実行やRAG ingest要求 |
| `paku-sales-writing` | 元コピー / 戦略brief | パク流セールスライティングを書く・QAする | コピー案、QA、handoff prompt | LP/banner制作Skill | 内部チャット直接引用、なりすまし |
| `banner-generator` | 商品/N1/媒体/offer | バナーをImage2で作る | banner hypothesis contract、prompt pack | `lp-image-optimizer` | 必須slot不足、claim risk |
| `short-ad-generator` | 商品/N1/素材 | 縦型動画広告を作る | script、keyframe/I2V plan、QA | closeout | 音声/API/素材不足 |
| `lp-image-optimizer` | 生成済み画像 | LP画像をWeb最適化する | 圧縮画像、監査 | upload/closeout | 元画像不在 |
| `notion-bulk-insert` | source JSON / DBプリセット | Notion DBへ大量投入する | pages配列分割、投入結果 | closeout | プリセット不足、MCP不足 |
| `squad-beyond-draft-uploader` | 完成HTML/article_uid | Squad beyondへ下書きアップロードする | upload report、draft preview | closeout | article_uid不明、secret/token検出 |
| `session-closeout` | 作業成果物 | 作業終了・引き継ぎ | closeout report、next prompt | なし | 成果物/検証未整理 |

## 最初のおすすめ

- 何を作るか未確定: `n1-insight-strategy-refiner`
- 商品理解から始める: `product-analysis-rag-builder`
- 漫画LPを新規制作する: `manga-lp-orchestrator`
- 漫画LPのセリフを強くする: `manga-lp-self-refine` または `review-manga-lp`
- バナーを作る: `banner-generator`

## 関連

- `knowledge/skill-routing.md`: 目的別の入口（一次入口）
- `knowledge/workflows/`: 複数Skillをまたぐ手順
- `knowledge/operating-principles.md` / `knowledge/production-gates.md`: 運用原則と本番ゲート
- `docs/agent_operating_doctrine.md`: 現行運用正本
- `docs/request_templates.md`: 依頼テンプレ正本
