---
name: product-analysis-rag-builder
description: 案件LP・参考資料から商品の「コアコンピタンス・USP（暗黙的価値含む）」を13軸タクソノミで構造化抽出し、Notion DB1 商品理解RAG に投入する Skill。起動直後に必ずリサーチ素材の選択肢をオーナーに提示する契約付き。Agentic RAGで自生成Wiki→DB1ベクトル検索→DPro軽スキャン→ナレッジ自生成の5段階パイプを回す。
metadata:
  trigger_keywords:
    - 商品分析RAG
    - 商品分析を構築
    - product-analysis
    - コアコンピタンス抽出
    - USP抽出
    - 13軸タクソノミ
    - 商品理解RAG構築
    - DB1構築
---

# product-analysis-rag-builder

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/product-analysis-rag-builder/scripts/` (ask_research_sources.py, build_product_chunks.py, dpro_competitor_scan.py, embed_chunks.py, emit_hypothesis.py, extract_taxonomy13.py, fetch_research_assets.py)
  - 設定: `.agents/skills/product-analysis-rag-builder/presets.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/rag_to_creative_pipeline.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`
  - 近接Skill: `.agents/skills/article-ref-rag-builder/scripts/extract_blocks_from_html.py` (内部で参照)

案件の商品を**愛して**、その本質的な価値を13軸タクソノミで構造化抽出するSkill。「コアコンピタンス（暗黙的なものまで）」と「USP」を最大化することを最優先とし、AI エージェントたちが**それぞれ自律的に参考にできる商品分析RAG**を構築する。

## なぜ必要か（事故シナリオ）

**典型的失敗**:
- 「商品分析やっといて」と頼む → Agent が表層的な機能列挙 RAG を作る
- 後段のセールスライティング Agent が RAG を引いても、「機能ベネフィット」と「コアコンピタンス」の区別がつかず、訴求軸が薄い
- 暗黙的価値観（ブランドストーリー・哲学）がチャンク化されておらず、世界観構築のフックが弱い
- USP が他社差分として定量化されておらず、「本当に独自なのか」がコピーから読めない

**根本原因**:
- 商品分析の軸が「機能列挙」止まりで、暗黙価値→コアコンピタンス→USP→ベネフィット→結果→理想未来の**意味の階層**を持っていない
- 競合との対比（DPro軽スキャン）が無いと、USP は「自称」止まり

**この Skill は**:
1. 13軸を YAML で宣言し、コードに if 文を書かない
2. 起動直後に必ず**リサーチ素材の選択肢**をオーナーに提示（参考記事LP/参考LP/公式LP/競合LP/顧客の声/営業資料）
3. DPro 軽スキャン20-30件で USP の他社差分を定量化
4. 5段階の Agentic RAG（自生成grep→DB1ベクトル→DPro→AskUserQuestion→自生成書き戻し）で確度を上げる

## いつ発火させる

以下のシグナルで本Skillを発火：

1. ユーザーが「商品分析」「商品理解RAG」「コアコンピタンス抽出」「USP抽出」「13軸」と言ったとき
2. 新案件の記事LP制作で**最初のフェーズ**として（Skill 2/3 の前提となる）
3. 既存の商品分析RAG が浅い（13軸のうち5軸以上が空 or 機能列挙のみ）と判明したとき

## いつ発火させない

- 市場全体の競合俯瞰・STP分析・ポジショニングマップ作成（→ Skill 2: market-analysis-rag-builder）
- 参考記事LPの構造抽出・ブロック単位 RAG（→ Skill 3: article-ref-rag-builder 拡張）
- ペルソナ単独の作成（→ Skill 2 の良需要セグメント抽出に統合）

## 必須スロット契約（最重要）

`presets.yaml: required_slots` がすべて埋まるまで `extract_taxonomy13` を実行しない。

| key | 意味 | 不足時の取得 |
|---|---|---|
| `project_slug` | 案件slug（kebab-case） | ask |
| `source_url` | 案件LP URL | ask |
| `research_sources` | 使用するリサーチ素材リスト | **ask（契約1：必須）** |
| `dpro_lite_scan_keywords` | DPro 軽スキャンの近傍keyword | **ask（契約1：必須）** |
| `known_seeds` | FV見出し・USP候補・弱点フラグ等 | default {} or ask |

## 起動契約：リサーチ素材の必須確認（契約1）

`scripts/ask_research_sources.py` を**最初の1ステップ**として走らせる。
オーナーへの提示メッセージは `presets.yaml: ask_research_sources_message` から読む：

> 商品分析を最大化するため、リサーチ素材を確認させてください。
> 参考LPや公式LPがあると、暗黙的価値・コアコンピタンス・USPの言語化精度が大きく上がります。

提示する選択肢（multiSelect）は `research_source_options` から：
- 案件LP（送られたURL）— 必須ベース、デフォルト選択
- 参考記事LP・参考LP（オーナー指定URLまたはDPro売れ記事候補）
- 公式サイト・公式LP・院長プロフィール
- 競合LPのURL（オーナー指定）
- 患者/顧客の声・口コミ・症例
- 医師/開発者インタビュー資料
- 既存のセールス資料・営業トーク
- ロゴ・バッジ・商品画像・過去バナー・動画広告などの自社素材

**重要**: 弱点シグナル（authority_missing 等）が `known_seeds` から読み取れる場合は、その軸を補強する素材を**個別に強く推奨**する文言を AskUserQuestion 内に追加する（degraded mode 事前報告の役割）。

画像・動画・GIF・PDFを含む資料は、自力でテキストだけ抜いて完了扱いにしない。参考記事LP/競合LP/自社記事LPは `article-ref-rag-builder`、ロゴ/バッジ/公式素材/動画広告/過去バナーは `owned-asset-rag-builder` に委譲し、OCR/文字起こし済みチャンクを使って13軸抽出する。

商品分析完了後は、必ず `market-analysis-rag-builder` のDPro 300+CR市場分析を次アクションとして提案する。

漫画LP/記事LPへ接続する場合、商品分析RAGはStrategy Intelligence Layerの土台になる。13軸は機能説明の材料ではなく、Golden CircleのWHY/HOW/WHATとN1パラダイムシフトに分解して渡す。

- WHY: N1の本音、信念の穴、放置コストに効く商品価値。
- HOW: コアコンピタンス、USP、仕組み、証拠、安心材料。
- WHAT: CTA、資料請求、無料相談、トライアルなど次の確認行動。

このSkill自体はLearning RAGへ自動昇格しない。後段の脚本、QA、オーナーFB、再生成判断で根拠が出たものだけが `promote / hold / reject` を通って漫画LP Learning RAGへ入る。

## 13軸タクソノミ（契約3：YAML駆動）

`presets.yaml: taxonomy13` で全13軸を宣言。`priority: max` がついているのは **コアコンピタンス・USP** の2軸のみで、これらは extract_taxonomy13 の LLM プロンプトでも最大化指示を入れる。

| # | 軸 | concept_level | priority |
|---|---|---|---|
| 1 | 暗黙的価値観 | lv3 | – |
| 2 | コアコンピタンス | lv2-lv3 | **max** |
| 3 | USP | lv2 | **max** |
| 4 | 機能ベネフィット | lv1 | – |
| 5 | 情緒ベネフィット | lv1-lv2 | – |
| 6 | 権威性 | lv1 | – |
| 7 | 安心感 | lv1 | – |
| 8 | 簡便性 | lv1 | – |
| 9 | 特典 | lv1 | – |
| 10 | 限定性 | lv1 | – |
| 11 | 得られる結果 | lv1-lv2 | – |
| 12 | 理想の未来 | lv2-lv3 | – |
| 13 | 実証 / 14 証拠 | lv1 | – |

ベネフィットを2副軸（機能/情緒）に分けるため項目数は14個になる。「13軸」は伝統的な命名のため踏襲。

## Agentic RAG 5段階プロトコル

`agentic-rag-protocol.md` の3段検索を商品分析向けに拡張した5段階パイプ。

**Stage 1 — 自生成Wikiの grep**
- `knowledge/macro/{slug}/H-MACRO-PRODUCT-*.md` を slug で grep（既往分析の継承）
- `knowledge/macro/*/H-MACRO-WINCOPY-*.md` から類似カテゴリの勝ちパターン参照

**Stage 2 — マクロ層 RAG ベクトル検索**
- `rag/macro/products/<類似slug>/embeddings.parquet` を query
- 類似カテゴリ商品（医療クリニック / レーザー治療 等）の既存チャンクを取得

**Stage 3 — DPro 軽スキャン（契約1で keyword 確認）**
- `dpro_competitor_scan.py` で 20-30件取得
- USP 候補の出現分布を集計し「他社にない要素」を抽出

**Stage 4 — AskUserQuestion で空欄補強**
- 13軸のうち confidence < 0.6 の軸をまとめて1問の AskUserQuestion に乗せる
- 「authority_missing」のような弱点フラグは degraded として明示

**Stage 5 — ナレッジ自生成書き戻し**
- 確度の高い仮説（confidence >= 0.7）を `knowledge/macro/<slug>/H-MACRO-PRODUCT-{NNN}.md` に YAML フロントマター付きで書き戻し
- 教材/サンプル（`examples/` 由来）は書き戻さない

## 5ピボット契約の遵守ポイント

| 契約 | 場所 | 実装 |
|---|---|---|
| 1 外部依存確認 | `ask_research_sources.py` `dpro_competitor_scan.py` | AskUserQuestion でリサーチ素材＋DPro近傍keyword承認 |
| 2 APIモデル固定 | 全スクリプト冒頭 | `assert preset.models.embedding == "gemini-embedding-2"` |
| 3 用途別はYAML | `presets.yaml` | taxonomy13 / sources / DPro filters / degraded_rules すべて宣言 |
| 4 Image2抽象 | OCR委譲時のみ | 既存 `article-ref-rag-builder/scripts/ocr_images.py` の日本語抽象プロンプト継承 |
| 5 画像内OCR必須 | 画像/動画発見時 | 参考記事LP/LPは `article-ref-rag-builder`、自社素材は `owned-asset-rag-builder` に**必ず**委譲 |

## 使い方（5 Steps）

```bash
# 環境準備
cd "$REPO_ROOT"

SLUG=hiroki-snore
SKILL=.agents/skills/product-analysis-rag-builder

# API accessが必要な本番コマンドは、raw env sourceではなく
# tools/run_with_gui_env.zsh を前置する。

# Step 1: リサーチ素材の確認（契約1）
python3 $SKILL/scripts/ask_research_sources.py \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --out source/$SLUG/research_brief.json

# Step 2: 素材取得（OCRはarticle-ref-rag-builderへ委譲）
python3 $SKILL/scripts/fetch_research_assets.py \
  --brief source/$SLUG/research_brief.json \
  --presets $SKILL/presets.yaml \
  --out source/$SLUG/

# Step 3: DPro 軽スキャン20-30件
python3 $SKILL/scripts/dpro_competitor_scan.py \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --out source/$SLUG/competitor_summary.json

# Step 4: 13軸抽出 → chunks → embed
python3 $SKILL/scripts/extract_taxonomy13.py \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --out source/$SLUG/taxonomy13.json
python3 $SKILL/scripts/build_product_chunks.py \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --out rag/macro/products/$SLUG/chunks.json
python3 $SKILL/scripts/embed_chunks.py \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --out rag/macro/products/$SLUG/embeddings.parquet

# Step 5: ナレッジ自生成（H-MACRO-PRODUCT-*）
python3 $SKILL/scripts/emit_hypothesis.py \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --out knowledge/macro/$SLUG/
```

## ファイル構成

```
.agents/skills/product-analysis-rag-builder/
├── SKILL.md                       ← このファイル
├── presets.yaml                   ← 13軸 + モデル + ソース + Notion ID
├── scripts/
│   ├── ask_research_sources.py    ← 契約1：起動直後のAskUserQuestion
│   ├── fetch_research_assets.py   ← URL/PDF/画像取り込み（OCR委譲）
│   ├── extract_taxonomy13.py      ← 13軸抽出（LLM call）
│   ├── dpro_competitor_scan.py    ← 軽スキャン20-30件
│   ├── build_product_chunks.py    ← DB1 chunks 生成
│   ├── embed_chunks.py            ← Embedding 2 / 3072D
│   └── emit_hypothesis.py         ← H-MACRO-PRODUCT-{NNN}.md
└── examples/
    └── hiroki-snore.md            ← 本案件の実行スナップショット（実行後に追加）
```

## 出力契約

```
source/<slug>/
├── research_brief.json
├── blocks_with_ocr.json          ← article-ref-rag-builderから委譲生成
├── taxonomy13.json
└── competitor_summary.json

rag/macro/products/<slug>/
├── chunks.json                    ← Notion DB1 投入対象
└── embeddings.parquet

knowledge/macro/<slug>/
├── H-MACRO-PRODUCT-001.md         ← コアコンピタンス仮説
├── H-MACRO-PRODUCT-002.md         ← USP定量化仮説
└── H-MACRO-PRODUCT-{NNN}.md       ← その他軸別仮説
```

`chunks.json` schema（DB1 互換）:
```json
{
  "chunks": [
    {
      "chunk_id": "<slug>-<axis_id>-<seq>",
      "text": "...",
      "concept_level": "lv1|lv2|lv3",
      "lp_section": "FV|本論|権威|CTA|...",
      "sl_elements": ["共感", "簡便性", ...],
      "source_url": "...",
      "target": ["BtoC", "中年男性", ...],
      "vector_id": "<chunk_id>",
      "confidence": 0.82,
      "degraded_flag": false,
      "axis": "core_competence"
    }
  ]
}
```

## degraded mode 報告契約

`presets.yaml: degraded_rules` のいずれかにヒットしたら：

1. `chunks.json` の該当チャンクに `degraded_flag: true` を立てる
2. `competitor_summary.json` または `taxonomy13.json` の `_meta.degraded` 配列に記録
3. **HANDOVER.md** に追記（オーナー指示2026-04-30）：
   - スキップした工程
   - 理由
   - 具体的対策
   - 品質差の見積もり

## やってはいけないこと

- **必須スロット未充足のまま `extract_taxonomy13` を叩く**
- 13軸を if 文で分岐実装する（必ず YAML 駆動）
- `gemini-embedding-2` 等のモデル ID を Python にハードコード（必ず `presets.yaml` 経由）
- 確信のない暗黙的価値観を勝手に脚色する（`confidence < 0.6` は必ず AskUserQuestion）
- 画像内テキストを取らずに extract_taxonomy13 を実行する（契約5：必ず article-ref-rag-builder 経由）
- 教材/サンプル（`examples/` 由来）の knowledge 書き戻し
- USP を「自称」のまま採用する（必ず DPro 軽スキャンで他社差分を定量化）
- DPro 軽スキャンの近傍keyword を勝手に決める（契約1：必ずオーナー1分確認）

## 拡張ポイント

- **Vision採点ループ**: chunks.json の生成チャンクを別 LLM に再採点 → confidence 補正
- **二層RAG ミクロ層連携**: 13軸チャンクを更にブロック粒度に分解して `rag/micro/product-elements/` に展開
- **Skill 2 自動 offer**: 完了時に「次は market-analysis-rag-builder で DPro 300件スキャン進める？」を提示
- **権威性自動補強**: authority軸が空のとき公式LP・医師経歴ページを WebSearch でクロール（オーナー承認後）

## 連携

- `article-ref-rag-builder`: 画像/動画/GIF発見時の OCR委譲（契約5）
- `notion-bulk-insert`: 完了後の DB1 一括投入（`example_agent-product-db1` プリセット）
- `market-analysis-rag-builder`（Skill 2）: 完了時に offer
- `preflight-loop003`: 起動時に5ピボット契約検証

## 関連ファイル

- `presets.yaml` — 13軸/モデル/Notion ID/プロジェクト設定の宣言核
- `marketing_agentic_rag_os_spec_pack/docs/agent_operating_doctrine.md` — 現行運用正本
- `marketing_agentic_rag_os_spec_pack/docs/request_templates.md` — 依頼テンプレ正本
- `marketing_agentic_rag_os_spec_pack/docs/distribution_run_log.md` — 履歴ログと検証記録
- 移植元: `$HOME/デモエージェント記事LPテスト/parks/scripts/rag_build/step1_product_rag.py`
