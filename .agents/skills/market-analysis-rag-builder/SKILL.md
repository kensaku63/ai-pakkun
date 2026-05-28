---
name: market-analysis-rag-builder
description: Skill 1 の商品分析RAGを起点に、DPro MCP から 300+ CR を取得して STP分析・ポジショニングマップ・良需要セグメントを生成し、Notion DB2 + DB3 へ投入する Skill。売れ／不売／消化額の3軸でフィルタし、appeal_axes・positioning_axes は YAML駆動。Skill 1 完了時に自動 offer される。
metadata:
  trigger_keywords:
    - 市場分析RAG
    - market-analysis
    - STP分析
    - ポジショニングマップ
    - 需要セグメント
    - DPro 300件スキャン
    - 良い需要を見つける
    - 脳内未占拠
---

# market-analysis-rag-builder

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/market-analysis-rag-builder/scripts/` (dpro_full_scan.py, embed_dpro.py, emit_segment_yaml.py, good_demand_segments.py, positioning_map.py, stp_segments.py, tag_appeal_axes.py)
  - references: `.agents/skills/market-analysis-rag-builder/references/` (dpro_first_ad_strategy_gate.md, marketing_strategy_rag_connection.md)
  - 設定: `.agents/skills/market-analysis-rag-builder/presets.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/rag_to_creative_pipeline.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`

Skill 1（product-analysis-rag-builder）の出力（コアコンピタンス・USP）を起点に、市場全体を俯瞰してSTP分析を行い、自社商品が売るべき**良い需要**を発見するSkill。「マクロ層 二層RAG」（`two-layer-rag-spec.md`）の中核実装。

## なぜ必要か（事故シナリオ）

**典型的失敗**:
- 商品分析だけで満足し、市場の俯瞰なしにLP/バナーを起こす → 競合と同じ訴求軸に落ちて配信母数が薄い
- 競合をDProで調べたが、cost_difference 上位だけ見て「売れているコピーをコピー」する → 飽和市場で消耗戦
- N1（メインターゲット）が抽象的なまま「30-50代男性」のような大雑把な定義で進む → 訴求が散漫

**根本原因**:
- 「市場全体の勝ちパターン」と「自社の暗黙的価値観」を**独立して**観察し、その差から良需要を発見するプロセスがない
- segment が cost_difference だけで決まり、「脳内占拠率」「競合密度」「新興性」の観点が欠ける

**この Skill は**:
1. DPro MCPから競合・潜在競合・類似商品の300+CRを「売れる／不売／消化額」3軸でフィルタ収集
2. appeal_axes（訴求軸）と positioning_axes（ポジショニング軸）を YAML 駆動で機械的に分類
3. K-Means + LLM 命名でセグメンテーション
4. Skill 1 の暗黙的価値観チャンクと意味マッチして「自社が売るべき良需要」を抽出
5. 結果を DB2（ミニDPro RAG）+ DB3（需要セグメント）に投入

## Downstream N1 / Creative Connection

このSkillの出力は、article LP、manga LP、banner、short ad の制作前に、active N1と需要選定を決めるための入力として使う。

- `priority_demand.json` とセグメント知見は、N1の現在信念、脳内競合、購買不安、刺さる新認知、クリック/CV triggerへ翻訳する。
- バナーでは、需要セグメントごとに心理フック、Scene / Metaphor / Character role、CTA framing を分岐させる。
- 漫画LPとショート広告では、DProから構造、hook、尺、役割分担、遷移導線を学び、文言や競合オファーはコピーしない。
- DProの `cost`、`cost_difference`、再生差分、配信継続は市場露出proxyであり、CVR、売上、利益、No.1表現の根拠にしない。

## DPro Objective Classification Policy

- DPro正式分類は `dpro_ad_objective_raw` として保存し、実制作で使う分類は `canonical_ad_objective` として分ける。
- 分類根拠は `dpro_objective_classification` に残す。
- 原則はDPro MCPの `ad_objective` を正とし、`transition_type`、LP形状、CTA、遷移URLだけで `AWARENESS` を獲得扱いにしない。
- 違和感がある場合のみ、`ad_objective_override` と `ad_objective_override_reason` をセットで残す。理由なしmanual overrideは無効。
- demo_offer / デモ住宅診断 / デモ診断オファー / `example-offer.test` / `example-offer.test` 関連itemは例外として、DPro側が `AWARENESS` でも `canonical_ad_objective=acquisition` とする。
- 市場分析出力では、獲得/認知/unknownを混ぜず、objective別の件数と採用理由を残す。

## いつ発火させる

- Skill 1 完了直後（offer されたタイミング）
- ユーザーが「市場分析」「STP」「ポジショニングマップ」「需要セグメント」と言ったとき
- 過去の市場分析が古く（90日以上）、再分析が必要なとき

## いつ発火させない

- 商品単独の分析（→ Skill 1）
- 特定LPの構造抽出（→ Skill 3 = article-ref-rag-builder 拡張）
- 単発のセールスコピー生成（→ banner-generator）

## 必須スロット契約

`presets.yaml: skill1_connection.required_inputs` がすべて存在しないと発火しない:

| key | 由来 |
|---|---|
| `rag/macro/products/{slug}/chunks.json` | Skill 1 |
| `knowledge/macro/{slug}/H-MACRO-PRODUCT-*.md` | Skill 1 |
| `source/{slug}/competitor_summary.json` | Skill 1 |
| `dpro_neighbor_genre_keywords` | **AskUserQuestion**（契約1） |

## Agentic RAG 5段階プロトコル（market 拡張版）

**Stage 1 — Skill 1 出力の grep**
- `knowledge/macro/{slug}/H-MACRO-PRODUCT-*.md` を読み、core_competence / usp / implicit_values / authority の各軸チャンクを起点クエリに整形

**Stage 2 — Skill 1 軽スキャン product_id の継承**
- `competitor_summary.json` の上位広告主・上位 transition_url から product_id を抽出 → 直接競合候補とする

**Stage 3 — DPro 300+CR フル取得**
- 直接競合 product_id ＋ オーナー承認近傍 genre で並列取得
- 「売れる（min_play 100K + min_cost 100K）」「不売（max_play 5K + max_cost 10K）」「消化額（min_cost 500K）」3軸で分類
- `cost` / `cost_difference` は売上証明ではなく配信規模・市場露出のproxyとしてのみ扱う。成果断定やNo.1表現の根拠に使わない

**Stage 4 — appeal_axes タグ付け + K-Means セグメンテーション**
- ルール（YAML）+ LLM 補完のハイブリッドで appeal_axes 多重ラベル
- 3072D embedding + cost/play/digg メタ で K-Means k=10
- LLM でクラスタ命名（n1_attr / virtual_enemy / winning_axes）

**Stage 5 — 良需要セグメント抽出 + ナレッジ自生成**
- `good_demand_rules` で「脳内未占拠」「新興」「Skill 1 暗黙価値観マッチ」セグメントを抽出
- 新しい結論は必ず商品RAG、DPro live CR、参考記事LP RAGのいずれか複数の根拠に接続する
- 過去分析は仮説として参照してよいが、最新結論の根拠にはしない
- `H-MACRO-SEGMENT-{NNN}.md` として書き戻し
- DB2（CR 単位）+ DB3（セグメント単位）に notion-bulk-insert

## ファイル構成

```
.agents/skills/market-analysis-rag-builder/
├── SKILL.md                      ← このファイル
├── presets.yaml                  ← appeal_axes / positioning_axes / フィルタ
├── scripts/
│   ├── dpro_full_scan.py         ← 300+CR 並列取得 (MCP query plan emit + aggregate)
│   ├── tag_appeal_axes.py        ← ルール+LLM のハイブリッドタグ
│   ├── stp_segments.py           ← K-Means セグメンテーション
│   ├── positioning_map.py        ← 2軸選定→プロット座標
│   ├── good_demand_segments.py   ← 良需要 3 ルール適用
│   ├── embed_dpro.py             ← Embedding 2 / 3072D
│   └── emit_segment_yaml.py      ← H-MACRO-SEGMENT-{NNN}.md 生成
└── examples/
    └── hiroki-snore-market.md    ← 本案件の実行スナップショット（実行後に追加）
```

## 使い方（5 Steps）

```bash
cd "$REPO_ROOT"

SLUG=hiroki-snore
SKILL=.agents/skills/market-analysis-rag-builder

# API accessが必要な本番コマンドは、raw env sourceではなく
# tools/run_with_gui_env.zsh を前置する。

# Step 1: DPro 300+CR query plan 生成 (近傍genre/keyword は AskUserQuestion で確認)
python3 $SKILL/scripts/dpro_full_scan.py --phase plan \
  --slug $SLUG --presets $SKILL/presets.yaml \
  --skill1-summary source/$SLUG/competitor_summary.json \
  --out source/$SLUG/dpro_full_query_plan.json

# 親 Codex が plan に従って MCP を順次叩き、source/$SLUG/dpro_full_raw.jsonl に書き込む

# Step 2: appeal_axes タグ付け
python3 $SKILL/scripts/tag_appeal_axes.py \
  --raw source/$SLUG/dpro_full_raw.jsonl --presets $SKILL/presets.yaml \
  --out source/$SLUG/dpro_tagged.jsonl

# Step 3: Embedding + K-Means セグメンテーション
python3 $SKILL/scripts/embed_dpro.py --tagged source/$SLUG/dpro_tagged.jsonl \
  --out rag/macro/market/$SLUG/embeddings.parquet
python3 $SKILL/scripts/stp_segments.py --embeddings rag/macro/market/$SLUG/embeddings.parquet \
  --presets $SKILL/presets.yaml --out source/$SLUG/stp.json

# Step 4: ポジショニングマップ + 良需要抽出
python3 $SKILL/scripts/positioning_map.py --stp source/$SLUG/stp.json \
  --skill1-knowledge knowledge/macro/$SLUG/ --presets $SKILL/presets.yaml \
  --out source/$SLUG/positioning_map.json
python3 $SKILL/scripts/good_demand_segments.py --stp source/$SLUG/stp.json \
  --positioning source/$SLUG/positioning_map.json --skill1-knowledge knowledge/macro/$SLUG/ \
  --presets $SKILL/presets.yaml --out source/$SLUG/good_segments.json

# Step 5: ナレッジ自生成
python3 $SKILL/scripts/emit_segment_yaml.py --good source/$SLUG/good_segments.json \
  --presets $SKILL/presets.yaml --out-dir knowledge/macro/$SLUG/
```

## 5ピボット契約の遵守ポイント

| 契約 | 場所 | 実装 |
|---|---|---|
| 1 外部依存確認 | `dpro_full_scan.py` | DPro 近傍 genre 選定で AskUserQuestion |
| 2 APIモデル固定 | 全スクリプト冒頭 | `assert preset.models.embedding == "gemini-embedding-2"` |
| 3 用途別はYAML | `presets.yaml` | appeal_axes / positioning_axes_pool / good_demand_rules すべて宣言 |
| 4 Image2抽象 | OCR委譲時のみ | 該当軽（基本的にDProの文字データ中心） |
| 5 画像内OCR必須 | DPro ad の thumbnail OCR が必要な場合 | article-ref-rag-builder 委譲 |

## ナレッジ自生成フォーマット

```yaml
---
hypothesis_id: H-MACRO-SEGMENT-003
type: stp-good-demand
project: <slug>
source_refs:
  - rag/macro/market/<slug>/segment_03
  - rag/macro/market/<slug>/dpro_<item_id>
  - knowledge/macro/<slug>/H-MACRO-PRODUCT-004.md   # Skill 1 暗黙価値観マッチ
confidence: 0.74
generated_at: 2026-05-01
generated_by: Codex-opus-4-7
---
## 観察
DPro 312件中、「家族関係修復軸（仮想敵=家族の不仲・関係冷却）」セグメント密度=8件、cost_diff_avg=85K。競合は「健康改善軸」中心で、関係性軸は脳内未占拠。
## 仮説
ヒロキは Skill 1 で抽出した暗黙価値観「家族関係修復装置」が、市場全体で脳内未占拠の良需要セグメントと一致する。FV を「家族」フレームに振ることで配信母数を伸ばせる。
## 反証/検証
1ヶ月後の同軸検索で他社の参入があれば部分棄却。検証は配信開始後 2 週間の母数比較。
```

## やってはいけないこと

- DPro 300件未満で本格発火する（近傍keywordを広げても不足する場合は停止し、不足件数を報告）
- appeal_axes ルールを Python に if 文で書く（すべて YAML）
- N1 を「30-50代男性」レベルで止める（必ず concept_lv2 以上の信念粒度）
- 良需要を「cost_difference 上位」だけで決める（必ず3ルール全評価）
- Skill 1 の暗黙価値観を無視して市場側だけで segment 命名する
- `cost` / `cost_difference` を売上・成果保証・優良性の証明として書く
- 参考記事LP RAGなしで記事LP用の市場結論を制作briefへ渡す

## 拡張ポイント

- **時系列分析**: DPro `interval` を 7 / 30 / 90 日で並列取得し、新興軸の検出
- **ペルソナ画像生成**: 各セグメントに代表 N1 のビジュアル（gpt-image-2）を作る連携（banner-generator経由）
- **アラート**: 月次で再スキャンし、新軸が出てきたら HANDOVER に報告

## 連携

- `product-analysis-rag-builder`（Skill 1）: 上流。本Skillの起動条件
- `article-ref-rag-builder`（Skill 3 拡張）: DPro 売れ記事の transition_url 取得時に連携
- `notion-bulk-insert`: DB2 + DB3 投入
- `banner-generator`: セグメント別 N1 訴求のバナー生成

## 関連ファイル

- `presets.yaml`
- 移植元: `parks/scripts/rag_build/step2_dpro_rag.py`、`step3_segment_map.py`
- 現行運用正本: `marketing_agentic_rag_os_spec_pack/docs/agent_operating_doctrine.md`
