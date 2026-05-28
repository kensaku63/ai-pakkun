# Workflow: Manga LP Production

## 目的

新規の漫画LPを、戦略、脚本、Image2生成計画、QA、Learning候補まで進める入口です。既存漫画LPのレビューだけをしたい場合は `knowledge/workflows/manga_lp_self_refine.md` を使います。

## 入口Skill

- 新規制作: `manga-lp-orchestrator`
- 制作前に戦略を疑う: `manga-lp-strategy-rebuild`
- Geminiへ脚本依頼を作る: `gemini-manga-lp-script-prompt-director`
- 脚本レビュー: `review-manga-lp`
- 既存成果物の読み取り専用改善: `manga-lp-self-refine`

## 必須入力

- `target_output: manga_lp`
- `phase: strategy|production`
- `offer.name`
- `offer.primary_cv`
- `offer.post_click_flow`
- active N1の8項目
- product RAGまたは商品資料
- reference LP/article LP RAG
- owned asset RAGまたは素材不足の記録
- DPro market_observation または unavailable reason

## 止まる条件

- 公式LP/フォーム導線が不明
- 商品claimの根拠がない
- N1が属性だけ
- Image2内文字とno-post-overlay方針に反する
- production preflightがBLOCKING

## 最初の依頼例

```text
漫画LPを新規制作したいです。
templates/work_order_minimum.yaml を埋めるために、不足しているN1、offer、evidence_scope、preflight条件を出してください。
新規制作なので self-refine ではなく manga-lp-orchestrator を入口にしてください。
```

## 出力期待

- strategy or blocked handoff
- manga LP session start brief
- page-role plan
- script draft or Gemini handoff prompt
- Image2 prompt policy and visible text plan
- OCR/QA plan
- final decision or blocked handoff
