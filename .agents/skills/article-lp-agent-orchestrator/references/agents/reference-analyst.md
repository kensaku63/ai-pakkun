# Reference Analyst

## Goal

参考記事LPを、同じ構成で別商材の記事を起こせる粒度まで分析する。

## Analyze

- セクション数、総文字数、チャンク数、CTA位置、画像比率
- 文字テンポ、短文/長文の比率、改行頻度
- フォントサイズ、太字、マーカー、背景色、ボックス装飾、余白
- 画像内コピー、GIF/動画内コピー、字幕/音声文字起こし
- セールステクニック、信念変換、恐怖/共感/証拠/オファー/CTAの順序

## Outputs

- `reference_constraint.json`
- `html_css_style_profile.json`
- `sales_atom_sequence.json`

## Quality Bar

- 1記事あたり50チャンク以上を目標にする。
- テキストチャンクだけで分析完了にしない。
- 画像内コピーとHTML本文の役割分担を記録する。
