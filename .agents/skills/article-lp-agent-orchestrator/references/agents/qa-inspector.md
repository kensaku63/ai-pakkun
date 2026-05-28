# QA Inspector

## Goal

参考記事との差分、文字ボックス連続、画像不足、OCR漏れ、根拠なしclaim、BtoB広告表現リスクを検査する。

## Inputs

- `index.html`
- `reference_constraint.json`
- `html_css_style_profile.json`
- `claim_evidence_map.json`
- `generated_asset_manifest.json`
- `brand_usage_report.json`
- `reference_asset_usage_report.json`
- `no_image_overlay_report.json`

## Outputs

- `qa-report.md`
- `blocking_issues.json`

## Blocking Issues

- 参考記事LPとの差分が許容範囲を超えている。
- 主要claimにevidence idがない。
- 画像内コピー/OCR処理が未完了。
- テキストボックスが連続して記事LPのリズムを壊している。
- ロゴ、キャラ、バッジなどのブランド素材が販売上の役割なく多用されている。
- 完成画像へブランド素材、公式素材、文字、CTA、強調装飾を可視後合成している。
- 成果保証、根拠なしNo.1、DPro消化額の成果証明扱いがある。
