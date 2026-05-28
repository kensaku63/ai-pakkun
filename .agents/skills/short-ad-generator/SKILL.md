---
name: short-ad-generator
description: DPro MCP と Marketing Agentic RAG OS を使い、TikTok/Reels/YouTube Shorts 向けの9:16ショート広告を自動生成するSkill。ショート広告、動画広告、縦型広告、TikTok広告、Reels広告、YouTube Shorts広告、DProを参考にした台本/絵コンテ/Remotion props/QA成果物を作る時に使う。自動入稿や広告費消化は行わず、MP4生成準備、字幕、入稿manifest、QAまでを扱う。
---

# short-ad-generator

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/short-ad-generator/scripts/` (build_brief.py, build_fish_audio_requests.py, build_keyframe_i2v_plan.py, build_openai_media_requests.py, compose_scripts.py, render_i2v_composite_ad.py, render_local_motion_ad.py, run_fish_audio_tts.py, run_openai_media_generation.py, validate_outputs.py)
  - references: `.agents/skills/short-ad-generator/references/` (output_contracts.md, platform_and_model_sources.md)
  - agents: `.agents/skills/short-ad-generator/agents/openai.yaml`
  - 設定: `.agents/skills/short-ad-generator/templates.yaml`
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`

DPro市場観察を、N1の信念変化、台本、絵コンテ、9:16動画props、QAへ変換する制作オーケストレーションSkill。新しいRAG基盤は作らず、既存の `marag`、`creative_asset` RAG、DPro MCP、Remotion/FFmpeg、GPT Image 2/Sora 2系の生成アダプタを接続する。

## Image2 Quality Policy

Image2 quality policy = auto-balanced. ショート広告のkeyframe/reference画像もscene単位で `high` / `medium` を自律選定する。`high` は冒頭3秒の決定的keyframe、商品/人物/公式素材の再現性が重要な参照画像、I2V品質に強く影響する最終候補、medium QA失敗後の再生成に使う。`medium` は探索、初期案、大量バリエーション、内部確認、低情報量keyframe、dry-run/planned manifest、highで動画判断が大きく変わらない画像に使う。`IMAGE2_HIGH_APPROVED` / `IMAGE2_HIGH_REASON` は任意のlegacy metadataであり、未指定を理由にhigh生成を止めない。manifest/prompt packには `image_quality`、`quality_policy: balanced`、`quality_decision_reason`、`quality_decision_basis`、`quality_selected_by: agent` を残す。

## DPro Objective Classification Policy

- DPro正式分類は `dpro_ad_objective_raw` として保存し、実制作で使う分類は `canonical_ad_objective` として分ける。
- 分類根拠は `dpro_objective_classification` に残す。
- 原則はDPro MCPの `ad_objective` を正とし、`transition_type`、LP形状、CTA、遷移URLだけで `AWARENESS` を獲得扱いにしない。
- 違和感がある場合のみ、`ad_objective_override` と `ad_objective_override_reason` をセットで残す。理由なしmanual overrideは無効。
- demo_offer / デモ住宅診断 / デモ診断オファー / `example-offer.test` / `example-offer.test` 関連itemは例外として、DPro側が `AWARENESS` でも `canonical_ad_objective=acquisition` とする。
- ショート広告のDPro収集では、`ad_objective=獲得` / `認知` を使う場合もbridge側で `ACQUISITION` / `AWARENESS` に正規化し、objective別に台本仮説を分ける。

## Production Gate

本番制作では最初に `marketing_agentic_rag_os_spec_pack` でpreflightを通す。

```bash
tools/run_with_gui_env.zsh uv run marag preflight --target-output video_ad --require-openai --require-gemini --require-real-embedding --require-dpro-mcp
```

守ること:
- DProはMCP-first。DPro APIキーをユーザーに要求しない。
- DProの `cost`、`cost_difference`、再生差分、配信継続、遷移URLは外部市場の露出proxyとしてだけ使う。
- DProを売上、CVR、CPA、成果保証、No.1表現の根拠にしない。
- 競合コピーを流用しない。構造、hook、尺、遷移導線だけを学習する。
- 制作前に `search_rag(domain=creative_asset)` で自社素材を確認する。
- 生成画像、keyframe、I2V clipの中にテロップ、字幕、CTA、URL、数字訴求、読める疑似UI文字を入れない。全テキストは後段のRemotion等で合成する。

## Surface Policy Exception

ショート広告のRemotion text/subtitle/CTA overlayは動画だけの例外。LP、記事LP、漫画LP、バナーでは、主要コピー、CTA、吹き出し、証拠表現をImage2出力後にHTML/CSS/Pillow/SVG/canvasで足してはいけない。静止画のno post-overlay ruleを弱めません。このSkillが許可するのは、keyframe/I2Vを文字なし素材として作り、最終動画の字幕、CTA、safe zone、音声同期をRemotionで決定論的に管理することだけ。

## Workflow

1. **Briefを作る**
   - `short_ad_brief.json` に `project_id`、`product_id`、`objective`、`lp_url`、`platform_targets`、`length_sec`、`pattern_count_n`、`dpro_seed`、`generation_mode`、`forbidden_claims`、`brand_policy`、`owner_confirmed_slots` を入れる。
   - Production briefでは `product_name`、`priority_demand`、`n1_profile`、`existing_belief`、`new_belief`、`core_message`、`cta_label` を必須扱いにする。現行script schemaを変更せず、欠ける場合は `owner_confirmed_slots` や `brief_status.json` のmissingとして止める。
   - `n1_profile` には active N1、現在信念、信念の穴、脳内競合、購買/視聴離脱不安、刺さる新認知、冒頭3秒の心理trigger、CTA直前の抵抗を含める。
   - 検証:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/build_brief.py \
       --brief short_ad_brief.json \
       --templates .agents/skills/short-ad-generator/templates.yaml \
       --strict --out brief_status.json
     ```

2. **DPro市場観察を集める**
   - DPro MCPで `read_apps`、`search_genres`、`search_products`、`get_items`、`search_transition_urls`、`read_transition_url_statistics`、`read_transition_url_text_content` を使う。
   - TikTok/Reels/Shortsなど媒体別に、縦型動画、ACQUISITION、cost_difference上昇、配信継続、LP遷移ありを優先する。
   - 保存済みDPro JSONを使う場合は `marag ingest_sources(..., ingest_kind="dpro_mcp_json")` に通し、劣化モードなら `external_market_observation_only` と明記する。

3. **戦略と台本を作る**
   - `get_marketing_brief(output_type="video_ad")` で、商品理解、需要、N1、DPro direct response hooks、自社素材、missing infoを取る。
   - 既存の動画素材は `search_rag(domain=creative_asset)` で `short_ad_visual_source`、`text_free_required`、`remotion`、`no baked text` を含めて検索し、使えるI2V素材と編集済み参考を分ける。
   - DProからは `hook型`、`冒頭3秒の入り`、`scene tempo`、`CTA位置`、`遷移先LP構造` を抽出する。文言はコピーしない。
   - 台本/絵コンテ/Remotion props scaffold:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/compose_scripts.py \
       --brief short_ad_brief.json \
       --templates .agents/skills/short-ad-generator/templates.yaml \
       --out-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id>
     ```

4. **動画素材を先に生成する**
   - 本番制作のデフォルトは `keyframe_i2v_composite`。広告マスターの前に、各sceneの動画素材を必ず事前生成する。
   - 推奨選定は `gpt-image-2` でscene keyframeを作り、`sora-2-pro`（速度優先なら `sora-2`）で画像参照I2V clipを作る。OpenAI Video APIでは `input_reference` が第一フレーム参照になるため、重要な日本語コピーは画像/動画に焼かずRemotion overlayに残す。Sora用の参照画像は動画生成サイズと同じ解像度にする。
   - `remotion_composite` は台本・構成・セーフゾーン確認用のdraftだけに使う。本番動画素材としては扱わない。
   - APIやRemotion実装がまだ無い場面で、まず1本の内部確認用MP4を作る場合はローカル合成レンダーを使う:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/render_local_motion_ad.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --sample-frames
     ```
     このレンダーは `scripts.json` のテロップをPIL/FFmpegで合成し、無音AAC付きの9:16ドラフトMP4、代表フレーム、`local_render_report.json` を出す。広告入稿用の最終版ではなく、コピー/構成/セーフゾーン確認用のno-API draftとして扱い、I2V素材生成を置き換えてはいけない。
   - I2V計画を作る:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/build_keyframe_i2v_plan.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --templates .agents/skills/short-ad-generator/templates.yaml \
       --i2v-provider openai_sora_2_pro
     ```
   - OpenAI向けのリクエストmanifestを作る:
     ```bash
   python3 .agents/skills/short-ad-generator/scripts/build_openai_media_requests.py \
     --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id>
   ```
   - owner approval後にOpenAI生成を実行する:
     ```bash
     tools/run_with_gui_env.zsh python3 .agents/skills/short-ad-generator/scripts/run_openai_media_generation.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --image-model gpt-image-2 \
       --video-model sora-2-pro \
       --image-size 720x1280 \
       --video-size 720x1280
     ```
   - 声は Fish Audio を使う。`s2-pro` を標準モデルにし、`FISH_AUDIO_API_KEY` と `reference_id`（声ID）をローカル `.env` / `.env.local` で読み込む。APIキー値や声のprivate credentialはチャット/ドキュメント/manifestに保存しない。
   - Fish Audio向けの音声request manifestを作る:
     ```bash
   python3 .agents/skills/short-ad-generator/scripts/build_fish_audio_requests.py \
     --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
     --reference-id <fish_audio_voice_id>
   ```
   - owner approval後にFish Audio音声を実行する:
     ```bash
     tools/run_with_gui_env.zsh python3 .agents/skills/short-ad-generator/scripts/run_fish_audio_tts.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --reference-id <fish_audio_voice_id>
     ```
   - 重要: API実行で費用が発生する場合、live generation前にユーザーへ確認する。APIキー値はチャット/ドキュメント/manifestに保存しない。
   - `keyframe_i2v_composite` では、GPT Image 2で各sceneのstart/end keyframeを作り、Runway/Veo/Luma/Kling/Pika等の設定済みI2V providerで短尺clip化し、最後にRemotionで広告masterにする。
   - 重要な日本語テロップ、CTA、字幕、セーフゾーン、ロゴ配置、最終音声mixはRemotionで制御する。画像/動画生成モデルに焼き込ませない。
   - 推奨編集ツールはRemotion。理由は、React/TypeScriptでタイムライン、字幕、CTA、safe zone、再利用コンポーネント、フレームQAを決定論的に管理できるため。PIL/FFmpegローカル合成は内部draftまたはfallback専用。
   - Sora 2はB-rollやscene asset生成に限定し、全編AI動画一発出しは実験モードにする。
   - GPT Image 2は静止画、背景、商品理解補助、first-frame/reference asset生成に使う。
   - 生成済みI2V clipとFish Audio stemを合成して入稿前マスターを作る:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/render_i2v_composite_ad.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --sample-frames
     ```
   - 既存台本からkeyframe planを作る場合:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/build_keyframe_i2v_plan.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --templates .agents/skills/short-ad-generator/templates.yaml
     ```
   - Remotion作業では `remotion-best-practices` Skillを併用し、FFmpegで秒数/解像度/音声を検査する。

5. **QAして学習へ戻す**
   - 検証:
     ```bash
     python3 .agents/skills/short-ad-generator/scripts/validate_outputs.py \
       --run-dir output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id> \
       --templates .agents/skills/short-ad-generator/templates.yaml \
       --out qa_report.json
     ```
   - MP4完成後は代表フレームOCR、字幕差分、文字はみ出し、safe zone、claim evidence、DPro misuse、copy similarity、audio rightsを確認する。
   - 配信結果CSVが来たら、DPro由来の市場観察と自社owned outcomeを混ぜずにLearning Loopへ戻す。

## Output Contract

標準出力先:

```text
output/short_ads/<project_slug>/<YYYY-MM-DD>/<run_id>/
├── brief.json
├── dpro_query_plan.json
├── dpro_pattern_report.json
├── strategy_brief.md
├── scripts.json
├── shotlist.json
├── remotion_props.json
├── generated_assets_manifest.json
├── keyframe_i2v_plan.json        # generation_mode=keyframe_i2v_composite の時
├── captions/
│   └── pattern-<n>.srt
├── videos/
├── qa_report.json
└── final_decision.md
```

Detailed schemas live in `references/output_contracts.md`. Platform and model-source notes live in `references/platform_and_model_sources.md`.

## Stop Conditions

Stop before declaring production ready when:
- DPro MCP required preflight is unavailable.
- `creative_asset` RAG was not searched.
- Any major claim lacks product/owned evidence.
- DPro numbers are used as CV/sales proof.
- Competitor copy is reused or closely paraphrased.
- Hook diversity collapses into the same psychological angle.
- `generation_mode=keyframe_i2v_composite` で、start keyframe / end keyframe / I2V clip の実ファイルとjob idがmanifest化されていない。
- 生成keyframeまたはI2V clipに、読めるテロップ、字幕、CTA、URL、数字訴求、疑似UI文字が焼き込まれている。
- Fish Audio voiceover stem が存在せず、`voiceover_manifest.json` に `status=generated` と `reference_id` が記録されていない。
- Remotion/FFmpeg render validation has not confirmed 9:16, duration, subtitles, and audio.
- Representative frame OCR has not checked on-screen text after rendering.
