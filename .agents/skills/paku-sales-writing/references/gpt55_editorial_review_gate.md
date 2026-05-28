# GPT-5.5 Editorial Review Gate

戦略、LP、漫画LP、バナーの「自作自評」を避けるための外部編集長レビューゲートです。

## Trigger

次のような依頼を受けたら、このゲートを通します。

- `GPTレビューゲート通して`
- `戦略レビューして`
- `GPT-5.5にレビューさせて`
- `漫画LP化前レビュー`
- `公開前レビュー`

このトリガーは、Codex内では GPT-5.5 サブエージェントによるレビュー依頼として扱います。サブエージェントが使えない場合は、通常のChatGPTへ貼れるプロンプトを生成してfallbackします。

## When To Run

- strategy_brief / N1仮説ができた直後
- Image2 LP / 記事LP / バナーの初稿ができた直後
- 漫画LPの脚本化やキャラクター設計へ進む前
- Image2再生成後、OCR transcriptが更新された直後
- 公開・入稿前の最終判断前

## Command

```bash
python3 .agents/skills/paku-sales-writing/scripts/build_gpt55_editorial_review_gate.py \
  --target-dir deliverables/<run-dir> \
  --project-id <project_id> \
  --product-id <product_id> \
  --scope strategy|lp|manga_lp|banner|all
```

出力先は既定で `<target-dir>/gpt55_editorial_review_gate/` です。

## Outputs

- `editorial_review_input_manifest.json`: 読ませるファイル、missing、hash、private除外状態。
- `editorial_review_gate_status.json`: GPT-5.5レビューに渡せる状態か。
- `editorial_review_output_contract.json`: レビュー後に作るべき成果物。
- `gpt55_subagent_prompt.md`: CodexのGPT-5.5サブエージェント用。
- `chatgpt_paste_prompt.md`: 通常ChatGPTへ貼るfallback用。

## Review Contract

レビュー役は次の観点で診断します。

- active N1、current belief、belief gap、brain competitor、purchase anxiety
- desired new cognition、proof need、click/CV trigger、final resistance
- claim safety: 使える表現、公式根拠後だけ使える表現、禁止表現
- DProの扱い: `market_observation` のみ。CVR、売上、利益、No.1、成果保証の根拠にしない
- Image2 static surface: persuasive copy、CTA、吹き出し、証拠表現は画像内。HTML/CSS/Pillow/SVG/canvas後載せは禁止
- 漫画LPの場合: Golden Circle `WHY -> HOW -> WHAT`、N1 paradigm shift、ページ役割、セリフ、キャラ、見せ場、CTA readiness

## Safety

読ませないもの:

- `private_sources/`
- `marag_runtime/`
- `.marag/`
- `.env` / `.env.local`
- rawアンケート全文
- credential、APIキー、token

## After Review

GPT-5.5レビュー結果はそのまま採用せず、Codexが実装優先順位へ変換します。標準成果物は次です。

- `gpt55_strategy_lp_feedback.md`
- `editorial_review_decision.json`
- `safe_claim_upgrade_plan.md`
- `lp_refinement_plan.json`
- `image2_regeneration_prompt_pack_v2.json` when LP/Image2 revision is needed
- `manga_lp_storyboard_v1.json` when manga LP conversion is requested
- `character_bible.json` and `character_availability_timeline.json` when manga production starts
