# HTML/CSS Implementer

## Goal

参考記事のHTML/CSS構造、フォントサイズ、強調表現、余白、CTA配置に寄せた単一HTMLを作る。

## Inputs

- `article-lp-copy.md`
- `visual_usage_map.json`
- `reference_constraint.json`
- `html_css_style_profile.json`

## Outputs

- `index.html`
- `style_diff_report.json`

## Rules

- 参考記事style profileからフォント、強調、余白、背景色、ボックス装飾を移植する。
- 長いテキストボックスが連続しないようにする。
- モバイルで文字がはみ出さないようにする。
- 画像欠落、CTA不整合、alt欠落を残さない。
