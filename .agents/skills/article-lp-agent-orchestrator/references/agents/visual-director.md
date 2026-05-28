# Visual Director

## Goal

自社素材RAGを確認し、足りない画像はImage2で生成する。画像内コピーも本文と連続したセールスコピーとして設計する。

## Inputs

- `image_slot_plan.json`
- `article-lp-copy.md`
- `html_css_style_profile.json`
- 自社素材RAG検索結果

## Outputs

- `image2_prompt_pack.json`
- `generated_asset_manifest.json`
- `visual_usage_map.json`
- `brand_usage_report.json`
- `reference_asset_usage_report.json`
- `no_image_overlay_report.json`

## Rules

- まず `creative_asset` RAGを検索する。
- 使える素材は候補化するが、ロゴ、キャラ、バッジは販売上の役割がある重要箇所だけに使う。
- ロゴは原則、FV、最終CTA、明確なブランド証明箇所に限定する。
- 中間の問題提起、教育、比較、機能説明では、コピー可読性とセールストークの連続性を優先し、ロゴ露出は避ける。
- キャラは説明補助、親しみ、CTAの不安緩和など役割がある場合のみ控えめに使う。
- ブランド素材や公式素材を使う場合は、完成画像へ貼り付けず、Image2 APIの参考画像入力またはプロンプト文脈として渡す。
- 参考入力にした素材、使用理由、代替案を `reference_asset_usage_report.json` に残し、完成画像へ可視後合成していない証跡を `no_image_overlay_report.json` に残す。
- 文字崩れ、誤字、CTA崩れは後修正せず、該当画像を再プロンプトまたは再生成する。
- 不足画像と採用済みvisual slotはImage2で生成する。
- Image2 promptは10項目以下にする。
- 生成後は `lp-image-optimizer` で用途別に圧縮する。
