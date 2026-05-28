---
name: owned-asset-rag-builder
description: 自社素材のAgentic RAGを構築するSkill。ロゴ、バッジ、公式HP/LP画像、商品画像、動画広告、過去バナー、口コミ画像、権威素材、比較表、PDF、フォルダ内画像/動画/GIFをOCR/文字起こしし、creative_asset domainへ投入する時に使う。LP、記事LP、動画広告、バナー制作前の必須チェックとして使い、使える素材がない場合はmissing記録と公式素材取得またはImage2生成提案まで行う。
---

# owned-asset-rag-builder

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/owned-asset-rag-builder/scripts/` (build_asset_manifest.py)
  - references: `.agents/skills/owned-asset-rag-builder/references/` (creative_asset_schema.md, owned_asset_rag_playbook.md)
  - agents: `.agents/skills/owned-asset-rag-builder/agents/openai.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/rag_to_creative_pipeline.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`

自社素材を「使える販売素材」として検索可能にするSkill。記事LP/LP/動画広告/バナー制作では、まずこのSkillで `creative_asset` RAGを確認する。ただしロゴ、キャラ、バッジなどのブランド素材は「見つかったら最大限使う」のではなく、販売上の役割がある重要箇所だけに使う。

記事LPでは原則を反転する。記事LPは画像内文字パーツを主役にして新認知を形成するブリッジLPなので、既存素材は原則採用しない。公式性、商品理解、信頼形成、CV上の役割、画像内文字の可読性をすべて満たす場合だけ例外採用し、迷う場合は `replace_with_image2` としてImage2で0から生成する。

## 素材採否原則

このSkillの目的は、素材を最大利用することではなく、**N1の信念変化に役立つ素材を使い、役割のない素材を使わない判断を残すこと**。

- LP、記事LP、漫画LP、バナー、ショート広告のすべてで、素材ごとに販売上の役割、権利、公式性、可読性、N1への効き方を確認する。
- バナーとショート広告でも、雰囲気素材、汎用人物素材、権利不明素材、販売上の役割がないロゴ/キャラ/バッジはrejectする。
- 採用しない判断も成果物であり、`owned_asset_decision.json` や各制作manifestに理由を残す。
- 迷う場合は、既存素材を完成画像へ貼り込まず、RAG evidenceまたはImage2 APIの参考入力に留める。
- 詳細なsurface別ルールは `marketing_agentic_rag_os_spec_pack/docs/agent_operating_doctrine.md` の Image2 Surface Policy に従う。
- 漫画LPで生成したタイトルコール、キャラクターシート、ページ画像、口コミカード、メタ証明ブロック、多言語比較ビューは、次回制作では `generated` または `evidence_only` の素材として扱う。完成画像をそのまま別LPへ貼り回すのではなく、N1の信念変化に効く場合だけRAG evidenceやImage2参考入力にする。
- 漫画LPのStrategy Intelligence Layerでは、素材をGolden Circleのどこに効かせるかを明示する。WHYは本音/葛藤の可視化、HOWは仕組み/証拠、WHATはCTA直前の安心材料として扱い、役割がない素材は採用しない。
- 自社素材の発見だけではLearning RAGへ自動昇格しない。オーナーFB、QA、修正差分などのLearning Eventを通し、`promote / hold / reject` で `promote` になった学びだけを次回検索対象にする。

## 必須ゲート

制作前に必ず `search_rag(domain=creative_asset)` を実行する。素材がある場合も、記事LPでは採用候補へ自動昇格しない。`usage_hint`、`best_for`、`recommended_frequency`、`avoid_when` に加えて、公式性、権利、販売上の役割、画像内文字の可読性を `owned_asset_decision.json` で判定する。素材がない場合は停止ではなく、`owned_assets` missing として記録し、Image2生成へ進む。

画像、GIF、動画、PDFは中の文字をすべて文字起こし対象にする。OCR/文字起こしが未完了の素材を「分析済み」と扱わない。文字がない素材は `no_text` 判定として明示すれば利用可。

## 対象素材

- ロゴ、ブランドマーク、認証バッジ、受賞バッジ
- 公式HP/LP画像、商品画像、UIスクリーンショット
- 動画広告、GIF、切り抜きフレーム、字幕、音声文字起こし
- 過去バナー、口コミ画像、権威素材、比較表
- PDF、営業資料、提案資料、ホワイトペーパー
- オーナー提供フォルダ内の画像/動画/ドキュメント

## ワークフロー

1. 素材候補を集める。
   - オーナー提供フォルダ、公式HP/LP、既存LP、過去広告、Squad beyond素材、ローカルブランドアセットを確認する。
2. メディア文字を起こす。
   - 画像/PDFはOCR、GIF/動画は代表フレームOCR、動画は字幕/音声文字起こしも取る。
   - OCR不可または未処理メディアがある場合は coverage report に `needs_ocr_or_transcript` として残す。
3. 素材manifestを作る。
   - `asset_type`、`usage_hint`、`reuse_permission`、`source_locator`、`best_for`、OCR/文字起こしテキストを付ける。
4. RAG OSへ投入する。
   - `ingest_sources --domain creative_asset --modality asset_description --metadata-path ...` を素材ごとに実行する。
5. 制作briefへ接続する。
   - `get_marketing_brief(output_type="article_lp")` の `usable_owned_assets` / `owned_asset_recommendations` を確認する。
   - 記事LPでは `owned_asset_decision.json` を作り、`use | reject | brand_only | evidence_only | replace_with_image2` を素材ごとに記録する。
   - 迷う素材、雰囲気素材、関係ない人物素材、汎用クリニック素材、権利不明素材、販売上の役割が弱い素材は `replace_with_image2` にする。
   - Image2 briefへ接続し、1プロンプト10項目以下で新規画像を作る。

## 補助スクリプト

`scripts/build_asset_manifest.py` は素材フォルダをスキャンし、RAG投入用のmanifestと素材別Markdown/metadata JSONを生成する。

```bash
python3 .agents/skills/owned-asset-rag-builder/scripts/build_asset_manifest.py \
  --input assets/owned \
  --project-slug example_agent \
  --reuse-permission owned \
  --out-dir source/owned_assets
```

出力:

```text
source/owned_assets/
├── manifest.json
├── coverage_report.json
├── rag_inputs/
│   ├── <asset>.md
│   └── <asset>.metadata.json
└── ingest_commands.sh
```

`ingest_commands.sh` は確認用のコマンド雛形。実行前にproject/product/pathが正しいか確認する。

## creative_asset metadata

各素材には最低限これを付ける。

```json
{
  "asset_type": "logo|badge|product_image|video_ad|banner|testimonial|authority|comparison|pdf|other",
  "usage_hint": "どのLPブロックでどう使うべきか",
  "reuse_permission": "owned|official|licensed|unknown|generated",
  "source_locator": "元ファイル、URL、Squad beyond IDなど",
  "best_for": ["brand", "authority", "proof", "first_view", "comparison", "cta"],
  "recommended_frequency": "high|medium|low|key_sections_only",
  "avoid_when": ["copy_readability_risk", "brand_overuse", "layout_collision"],
  "golden_circle_role": "why|how|what|evidence_only",
  "belief_shift_role": "old_belief_visualization|mechanism_proof|cta_confidence|none"
}
```

詳細スキーマは `references/creative_asset_schema.md` を必要時に読む。

## Image2-first連携

記事LPでは、自社素材RAGに良い素材があっても原則Image2で0から生成する。既存素材は、公式性、商品理解、信頼形成、CV上の役割、画像内文字の可読性をすべて満たす場合だけ例外採用する。

Image2 promptは最大10項目に収め、以下程度に絞る。

- 意図
- 参考素材
- キービジュアル方向
- 主要テキスト
- 補助テキスト
- ブランド資産
- 避ける表現
- 用途ブロック

生成後は `lp-image-optimizer` を使い、文字入り画像は可読性を優先して圧縮する。

記事LP向けの必須判定:

- `owned_asset_decision.json` のdefaultは `replace_with_image2`。
- `image2_first_asset_plan.json` で各visual slotの `image2_generation_required`、`sales_role`、`visual_copy`、`before_text_copy`、`after_text_copy`、`why_this_visual_exists` を記録する。
- 漫画LPでは、ページ画像を再利用する前に `character_availability_timeline.json` と `panel_intent_map.json` を確認し、登場前キャラ、意味のない無言コマ、文脈外のメタ証明ブロックを素材として再利用しない。
- 画像内日本語、CTA、強調装飾はImage2 APIの出力画像内で完成させる。
- 文字崩れ、誤字、CTA崩れがある場合は、Pillow/HTML/CSS/SVG/canvas等で後修正せず、該当画像を再プロンプトまたは再生成する。
- 許可される後処理は、情報を追加しない圧縮、リサイズ、形式変換、checksum/metadata記録のみ。
- 画像内文字がN1の新認知形成を担っていない画像は不合格。

## Brand Governance

- ロゴは原則、FV、最終CTA、明確なブランド証明箇所に限定する。
- 中間の問題提起、教育、比較、機能説明では、ロゴ露出よりも画像内コピーの読みやすさを優先する。
- キャラは親しみ、説明補助、不安緩和など役割がある場合だけ控えめに使う。
- バッジや権威素材は、信頼形成の証明として機能する箇所に限定する。
- 公式素材を使う場合は、完成画像へ貼り付けず、Image2 APIの参考画像入力またはプロンプト文脈として渡す。使用理由を `reference_asset_usage_report.json` に残し、完成画像へ可視後合成していない証跡を `no_image_overlay_report.json` に残す。

## やってはいけないこと

- 自社素材検索をせずに記事LP/LP/動画広告/バナー制作へ進む
- 画像内コピー、GIF内コピー、動画内テロップ、字幕をテキストチャンクから除外する
- OCR未処理素材を「文字なし」と偽って通す
- 権利不明素材を `owned` として扱う
- ロゴ、キャラ、バッジを販売上の役割なく多用する
- 完成画像へ後合成素材、文字、CTA、強調装飾を可視追加する
- 記事LPで、関係ない既存素材や雰囲気素材をImage2より優先する
- `owned_asset_decision.json` なしで既存素材を採用する
- 公式性、権利、CV上の役割、画像内文字可読性が不明な素材を `use` にする
- Image2 promptに要素を詰め込み、10項目を超える詳細指定にする
