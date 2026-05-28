---
name: lp-image-optimizer
description: 記事LP用に生成した画像（gpt-image-2 等）をWeb最適化する。ブロック種別（FV/本論メイン/装飾/口コミ/CTA/アイコン）ごとに用途別プリセット（解像度・JPEG品質）を使い分け、画質劣化を防ぎながらHTML容量を予算内（7MB/ファイル）に収める。Squad beyond等の入稿前に必ず通すべき圧縮パイプライン。
metadata:
  trigger_keywords:
    - LP画像を圧縮
    - 記事LPの画像最適化
    - HTMLにbase64で埋め込む
    - Squad beyond入稿前の画像処理
    - gpt-image-2 後処理
    - JPEG変換
    - 画像サイズ削減
---

# lp-image-optimizer

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/lp-image-optimizer/scripts/` (audit.py, audit_image2_quality_policy.py, compress.py)
  - references: `.agents/skills/lp-image-optimizer/references/` (lp_visual_generation_rules.md)
  - 設定: `.agents/skills/lp-image-optimizer/presets.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`

記事LP（特にスマホ・デスクトップ両対応のレスポンシブLP）用に、生成済み画像を**用途別プリセット**で圧縮する。

記事LP画像はImage2生成後に必ずこのSkillを通す。ロゴ・バッジ・公式素材・自社素材RAG由来の画像は、文字可読性と権利元が分かるmetadataを残したまま最適化する。

## なぜ必要か（事故事例）

**2026-04-28 検証ループ002 v3 で発生**:
- gpt-image-2-2026-04-21 で生成した1024×1536のFV画像を、`thumbnail((800,800))` + JPEG q=82 で一律圧縮
- → 533×800まで縮小されてしまい、デスクトップ全幅表示（~1080px）で**約2倍にアップスケールされ、明確に画質劣化**
- 原因: 「FVは目立つから高画質」「装飾は許容範囲」という用途別判断ルールがどこにも明示されていなかった

詳細は `examples/before_after.md` を参照。

## いつ発火させる

以下のシグナルで本Skillを発火：

1. ユーザーが「LP画像を圧縮」「記事LPの画像最適化」「HTMLにbase64で埋め込む」「Squad beyond入稿前の画像処理」と言ったとき
2. プロジェクト内で `gpt-image-2` / `gpt-image-1` で画像生成した直後の後処理段階
3. 既存スクリプト `compress_v3.py` のような「一律サイズで圧縮」コードを書こうとしたとき → **必ず本Skillに切替**

## 使い方

### Step 1: ブロック定義JSONを準備

各画像にブロック番号・section・salescopy（任意）を持たせたJSONを用意：

```json
[
  {"block_no": "002", "section": "FV", "image_path": "assets/images_v3/fv_a.png"},
  {"block_no": "068", "section": "商品紹介", "image_path": "assets/images_v3/068_dashboard_ui.png", "has_text": true},
  {"block_no": "117", "section": "社会証明", "image_path": "assets/images_v3/117_user_testimony1.png", "salescopy": "経営者画像"}
]
```

### Step 2: プリセット適用＆圧縮

```bash
python3 .agents/skills/lp-image-optimizer/scripts/compress.py \
  --blocks data/db4_v2_blocks.json \
  --src assets/images_v3 \
  --out assets/images_v3_compressed \
  --presets .agents/skills/lp-image-optimizer/presets.yaml
```

### Step 3: 結果を audit

```bash
python3 .agents/skills/lp-image-optimizer/scripts/audit.py \
  --compressed assets/images_v3_compressed \
  --html-budget-mb 7 \
  --report data/audit_report.json
```

警告が出たら、`presets.yaml` を調整するか、特定ブロックの上書き指定を行う。

## ブロック種別 → プリセット対応

| ブロック種別 | 判定ロジック | プリセット | 想定サイズ |
|---|---|---|---|
| **FV** | `block_no == "002"` または `section == "FV"` | 1024×1536原寸 / JPEG q=90 | 200-300KB |
| **CTA/価格バナー** | `section in {CTA, 価格訴求, オファー, 緊急性}` | 1024×768 / q=88 | 100-200KB |
| **本論メイン** | `section in {商品紹介, 科学根拠, 権威, 社会証明}` かつ画像内文字あり | 長辺1024 / q=85 | 100-150KB |
| **装飾・口コミ** | `section in {社会証明}` の口コミ枠 / 文字なし | 長辺800 / q=82 | 60-100KB |
| **アイコン・小物** | `salescopy長 < 30文字` | 長辺512 / q=80 | 20-50KB |

## サイズ予算

- **1HTML当たり目標**: 7MB以下（Squad beyond UI上限を考慮）
- **53画像合計でBASE64展開後 5MB前後**を目標
- 超過時は「装飾 → アイコン → 本論メイン」の順に降格（質を落とす）

## 圧縮前チェック（compress.py が自動実施）

1. 元PNG解像度を Pillow で取得し、想定表示幅（モバイル：480px / デスクトップ：1080px）の **2倍以上** あるか確認
2. 縦長(>1.2:1) / 横長 / 正方 を判定し、リサイズ時のアスペクト比を保持
3. **文字を含む画像（FV・図解・UI）は q=88以上 強制**（劣化が文字可読性に直結）
4. 自社素材RAG由来のロゴ/バッジ/権威素材は、極端なトリミングや読めない縮小をしない

## 圧縮後 audit（audit.py が自動実施）

- BASE64 換算で目標を超えるブロックを警告
- 全HTML容量試算（FV1+本論N×3パターン）→ 7MB超なら降格提案
- Vision採点が必要な画像は audit でフラグ（Vision採点ループは Subagent 化の余地として残す）

## やってはいけないこと

- ❌ 全画像一律で `thumbnail((800,800)) + q=82` で潰す（**v3で起きた事故そのもの**）
- ❌ FV を本論と同じ品質で扱う
- ❌ 文字入り画像を q=82 以下で圧縮（文字がボヤける）
- ❌ プリセットを通さず compress.py に直接サイズ・品質を指定する（hard-codeの再発防止）

## 拡張ポイント（次の進化）

1. **Vision採点ループ**：圧縮後の画像を gpt-4o-vision で「文字可読性」「不気味の谷」「色破綻」を採点し、閾値以下を再圧縮 or 再生成（Subagent 化）
2. **降格自動化**：HTML容量が予算超過したら、装飾→アイコンの順で品質を自動的に1段落とす
3. **MCP化**：記事LP以外（投資資料・営業提案書）でも使える汎用画像最適化MCP

## 関連スキル / 連携

- `example_agent-article-lp` プロジェクトの 10ステップ仕組みの **Step 8（HTMLビルド）の前段** で必ず通す
- `verify_no_duplicates.py` と組み合わせて「圧縮後ファイルが存在し、HTMLに正しく埋め込まれ、1記事内重複0」を保証
