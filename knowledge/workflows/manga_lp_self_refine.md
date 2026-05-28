# Workflow: Manga LP Self-Refine

## 目的

既存の漫画LPを読み取り専用でレビューし、再生成すべきページ、セリフ改善、CTA抵抗、Learning候補を整理します。

## 手順

1. 対象session directoryを確認する。
2. `stage_briefs/` があれば読む。
3. N1、脚本、CTA、ページクラフト、Image2 OCR、Learningの6レーンで見る。
4. 元artifactは上書きしない。
5. Image2/Gemini/DPro/Squad beyondはこのreview内では実行しない。
6. 改善案は「後載せコピー」ではなく、Image2再生成指示として書く。

## 出力

- `manga_lp_self_refine_report.json`
- `manga_lp_self_refine_review.md`
- 必要に応じて `learning_candidates_dry_run.jsonl`

