---
name: article-ref-rag-builder
description: 記事LP（ブリッジLP）の自社/競合記事をRAG化する。HTML取得→ブロック抽出→画像/動画OCR→Embedding 2 でベクトル化＋構造テンプレ抽出までを一気通貫。画像/動画/GIF内テキストもセールスコピーとして取り込み、「同じ構造で別記事を起こせる」 block sequence pattern も同時生成。Skill 3「記事LP&LP分析 Agentic RAG」の正規実装。
metadata:
  trigger_keywords:
    - 参考記事RAGを構築
    - 記事LP参考記事をベクトル化
    - 参考記事の画像内テキストを抽出
    - Squad beyond preview記事をRAG化
    - article-ref RAG
    - 参考記事OCR
    - 記事LP分析RAG
    - 自社記事LP分析
    - 競合記事LP分析
    - DPro売れ記事を分析
    - 構造テンプレ抽出
    - block sequence pattern
---

# article-ref-rag-builder

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/article-ref-rag-builder/scripts/` (dpro_winning_articles.py, embed_blocks.py, emit_template_yaml.py, extract_blocks_from_html.py, extract_structure_template.py, fetch_images.py, ocr_images.py, select_article_source.py, update_blocks_with_ocr.py)
  - 設定: `.agents/skills/article-ref-rag-builder/presets.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`

記事LP（ブリッジLP）の参考記事を、画像内テキストまで含めて RAG 化する Skill。
**ピボット契約5「画像/動画/GIF内テキストはRAGに必須」** の正規実装。

## 記事LP制作ゲート（必須）

記事LPを書く時は、必ず先にこのSkillで参考記事LPを1本以上RAG化する。参考記事LPなしで `get_marketing_brief(output_type="article_lp")` や本文制作に進まない。

合格条件:
- 参考記事LPが1本以上ある
- HTML本文、画像内文字、GIF内文字、動画内テロップ、字幕/音声文字起こしをチャンク化対象にしている
- 画像/GIF/動画/PDFごとに `ok` または `no_text` 判定がある
- 未処理メディア、OCR失敗、動画文字起こし未取得が残る場合は制作停止し、degradedで進めない
- 出力に `blocks_with_ocr.json`、`chunks.json`、`block_sequence_template.yaml`、`sales_technique_report.md`、`coverage_report.json` が揃う

構造抽出では `hook/problem/empathy/proof/offer/FAQ/CTA` だけでなく、セールステクニック、信念変換、CTA反復位置、画像内コピーの役割、GIF/動画コピーの役割を記録する。日本の記事LPでは画像内テキストが本文と一体のセールスライティングなので、テキストチャンクだけの分析は不合格。

漫画LPへ接続する場合、参考記事/記事LP RAGはStrategy Intelligence Layerに入る。抽出する構造はブロック順だけでなく、Golden CircleのWHY/HOW/WHAT、N1旧認知から新認知へのパラダイムシフト、CTA直前抵抗、ページターンの引きとして再利用できるように要約する。ただし競合の生台詞、生コピー、生シーン、CTA文言は構造-onlyに抽象化し、Gemini脚本promptやImage2 promptへ入れない。

## なぜ必要か（事故事例）

**検証ループ002〜003 前半（2026-04-25〜30）**:
- 旧 `step5v2_182blocks.py` が **完全ハードコード**
- 51 image ブロック × `ref_block_content="灰色プレースホルダー"` のまま
- 画像内に書かれた「東大院卒の医学博士と共同開発」「成長期は5年間だけ」「料理に混ぜるだけの『伸長する魔法の粉』」など **重要なセールスコピー**が完全に未抽出
- RAG 全体の 28%（51/183）が空ベクトル＝「みにいく」精度を落とす構造的ノイズ
- ループ002の本文執筆時、画像内コピーへの参照ができず、3割の素材を取りこぼし

**この Skill はその再発防止策**。

## いつ発火させる

- 新しい参考記事をRAG化したい時（loop004以降の別記事LP制作）
- 既存 `embeddings/article-ref-*/` に画像内テキストが含まれていないことが判明した時
- ユーザーが「参考記事RAGを構築」「画像内テキストも取り込んで」「記事LP分析」「構造テンプレ抽出」と言った時
- **自社記事LP**を Squad beyond MCP で分析したい時（own-article preset）
- **競合記事LP**のURLをオーナーから受領した時（competitor-direct-url preset）
- **DPro 売れ記事**を transition_url 経由で分析したい時（dpro-winning-article preset）
- 「同じ構造で別記事を起こす」ためのテンプレ抽出が必要な時

## ソース判定（select_article_source.py）

発火時に AskUserQuestion で**どのソース型を使うか**を確認:
- own (Squad beyond MCP `getArticleHtml`) → article_uid 必須
- competitor (オーナー指定の URL) → URL 必須・契約1で承認済み
- dpro_winning (DPro `read_transition_url_text_content`) → cost_difference 上位から選定 + オーナー1分確認
- preview (Squad beyond ドラフト URL) → token 付き URL

## いつ発火させない

- DPro CR のような「テキストデータ中心」の RAG 構築（画像なし）
- 既に画像内テキストが完備されている既存 RAG の追加更新
- 商品分析（→ Skill 1 product-analysis-rag-builder）
- 市場全体の俯瞰（→ Skill 2 market-analysis-rag-builder）

## 使い方（一気通貫）

```bash
# Step 1: HTML取得 + 画像ダウンロード
curl -sL "<参考記事URL>" -o assets/ref-articles/<slug>/html/raw.html
python3 .agents/skills/article-ref-rag-builder/scripts/fetch_images.py \
  --html assets/ref-articles/<slug>/html/raw.html \
  --out assets/ref-articles/<slug>/images \
  --mapping source/<slug>_image_mapping.json

# Step 2: Gemini Vision OCR
python3 .agents/skills/article-ref-rag-builder/scripts/ocr_images.py \
  --mapping source/<slug>_image_mapping.json \
  --out source/<slug>_image_texts.json

# Step 3: ブロック構造とOCR結果を統合
python3 .agents/skills/article-ref-rag-builder/scripts/update_blocks_with_ocr.py \
  --blocks source/<slug>_blocks.json \
  --ocr source/<slug>_image_texts.json \
  --backup source/_archive/<slug>_blocks_pre-ocr-<date>.json

# Step 4: Embedding 2 で再ベクトル化
python3 .agents/skills/article-ref-rag-builder/scripts/embed_blocks.py \
  --blocks source/<slug>_blocks.json \
  --out embeddings/<slug>/ \
  --mode all
```

## ファイル構成

```
.agents/skills/article-ref-rag-builder/
├── SKILL.md                ← このファイル
├── presets.yaml            ← 参考記事ソース別プリセット
├── scripts/
│   ├── fetch_images.py     ← HTML→img抽出→ダウンロード
│   ├── ocr_images.py       ← Gemini Vision OCR バッチ
│   ├── update_blocks_with_ocr.py ← blocks JSON 更新
│   └── embed_blocks.py     ← Embedding 2 で再embed
└── examples/
    └── example_agent-demo-loop-shintyou.md  ← デモ記事LPを例に
```

## 用途別プリセット（presets.yaml で宣言・契約3準拠）

```yaml
sources:
  squad-beyond-preview:
    html_format: server-side-rendered
    image_attribute: data-src     # lazy load 対応
    block_extraction: manual      # ブロック構造は手動定義（demo-loop 互換）

  generic-html:
    html_format: server-side-rendered
    image_attribute: src
    block_extraction: heading-based
```

## API モデル固定（契約2準拠）

| 用途 | モデル名 |
|---|---|
| 画像 OCR | `gemini-3-pro-preview` （Vision・推論力高・日本語精度高） |
| Embedding | `gemini-embedding-2` （3072次元） |

→ ハードコード1箇所、環境変数オーバーライド禁止。

## Image2 プロンプト指針（契約4準拠）

OCR プロンプトは日本語必須・コンテキスト含む・適切な抽象度：
- ✅ 「BtoB SaaS の記事LPに移植する参考素材です」と用途明示
- ✅ 「セールスライティング要素なので取りこぼし禁止」と意図明示
- ❌ ピクセル単位の具体指定はしない

詳細：`scripts/ocr_images.py` の `PROMPT` 定数。

## degraded mode 報告

OCR で「画像内テキスト無し」と判定された画像は、`image_text` を空にして `no_text` としてログ記録する。未処理・失敗・未判定を `no_text` にしない：

```
no_text  : 7件（人物写真・装飾のみ）  ← 想定内
fail     : 0件                        ← 失敗ゼロ目標
```

ループ002 の伸長記事では 53画像中 7件が no_text。装飾のみの画像なので想定内。

記事LP制作時は `fail > 0` または `unprocessed_media > 0` なら停止する。分析専用で暫定レポートを出す場合も、`coverage_report.json` に不足箇所と再取得方法を必ず残す。

## 標準出力契約

```
source/<slug>/
├── raw.html
├── blocks_with_ocr.json
├── chunks.json
├── block_sequence_template.yaml
├── sales_technique_report.md
└── coverage_report.json
```

`chunks.json` は本文/OCR/GIF/動画を同列に扱い、各チャンクに `modality` (`text`, `image_ocr`, `gif_ocr`, `video_ocr`, `video_transcript`) と `sales_role` を付ける。RAG OSへは `ingest_sources --domain article_lp` で投入する。

## KPI（demo-loop ループ末・2026-04-30 実績）

| 指標 | 目標 | demo-loop実績 |
|---|---|---|
| 元画像取得成功率 | ≥90% | 100% (53/53) |
| OCR 成功率 | ≥85% | 87% (46/53 ok, 7 no_text) |
| 再 embed 成功率 | 100% | 100% (51/51) |
| ノイズベクトル削減 | 51件削減 | 51件 → 0件 |

## 関連

- 現行運用正本：`marketing_agentic_rag_os_spec_pack/docs/agent_operating_doctrine.md`
- 契約2：API モデル固定（`api-models-current.md`）
- 契約3：用途別ルール YAML（`per-purpose-rules-as-yaml.md`）
- 契約4：Image2 プロンプト指針（`image-prompt-style.md`）
- 先行 Skill：`.agents/skills/lp-image-optimizer/`、`.agents/skills/notion-bulk-insert/`
