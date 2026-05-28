# short-ad-generator Output Contracts

Use this reference when implementing, reviewing, or repairing a short ad run.

## short_ad_brief.json

Required keys:
- `project_id`: MARAG project id.
- `product_id`: MARAG product id.
- `objective`: campaign goal such as lead, purchase, trial, app install, awareness.
- `lp_url`: destination LP URL.
- `platform_targets`: subset of `tiktok`, `instagram_reels`, `youtube_shorts`.
- `length_sec`: 6-60, default 24.
- `pattern_count_n`: 1-8, default 4.
- `dpro_seed`: `{ "keywords": [], "genre_ids": [], "product_ids": [], "app_ids": [] }`.
- `generation_mode`: `remotion_composite`, `keyframe_i2v_composite`, `sora_scene_assets`, or `full_ai_video`.
- `forbidden_claims`: claim strings that must not appear.
- `brand_policy`: `{ "logo_usage": "...", "tone": "...", "audio_rights": "..." }`.
- `owner_confirmed_slots`: list of slots confirmed by the owner.

Recommended strategy keys:
- `product_name`
- `priority_demand`
- `n1_profile`
- `existing_belief`
- `new_belief`
- `buying_barrier`
- `core_message`
- `required_proof`
- `cta_label`

## scripts.json

Top-level keys:
- `project_id`
- `product_id`
- `objective`
- `lp_url`
- `language`
- `patterns`
- `dpro_proxy_disclaimer`

Each pattern:
- `pattern_id`
- `hook_id`
- `hook_label`
- `dimension`
- `target_platform`
- `target_length_sec`
- `dpro_refs`
- `owned_evidence_refs`
- `scenes`

Each scene:
- `scene_id`
- `time_range`
- `sales_role`
- `spoken_line`
- `on_screen_text`
- `visual_intent`
- `asset_refs`
- `proof_refs`
- `cta_role`

## remotion_props.json

Required keys:
- `compositionId`
- `width`
- `height`
- `fps`
- `durationInFrames`
- `patterns`
- `safeZonesByPlatform`

Remotion must render text, CTA, and captions from these props rather than asking a video model to bake important text into pixels.

## keyframe_i2v_plan.json

Required when `generation_mode` is `keyframe_i2v_composite`.

Top-level keys:
- `schema_version`
- `run_id`
- `generation_mode`
- `image_model`
- `i2v_provider`
- `baked_text_policy`
- `patterns`
- `provider_adapter_contract`
- `audio_bgm_plan`

Each scene plan:
- `scene_id`
- `time_range`
- `duration_sec`
- `start_keyframe`: `{ "path", "prompt", "negative_prompt" }`
- `end_keyframe`: `{ "path", "prompt", "negative_prompt" }`
- `i2v_clip`: `{ "path", "prompt", "duration_sec", "provider", "status" }`
- `remotion_overlay`: text, narration, CTA role, and safe-zone ownership.

Critical Japanese copy, CTA, numbers, legal claims, and captions must stay in Remotion overlays. Keyframe and I2V prompts may describe composition and motion, but must not ask the video model to render the final ad copy.

## qa_report.json

Required gates:
- `spec_gate`
- `safe_zone_gate`
- `ocr_caption_gate`
- `claim_evidence_gate`
- `dpro_misuse_gate`
- `copy_similarity_gate`
- `hook_diversity_gate`
- `audio_rights_gate`
- `keyframe_i2v_gate` when `generation_mode=keyframe_i2v_composite`
- `final_status`

Allowed statuses:
- `pass`
- `warn`
- `block`
- `not_run`

`production_ready` is allowed only when all required gates are `pass`.

## Learning Loop

After owned campaign results arrive, import them as owned outcomes only if they include a recognized outcome metric or owner-confirmed outcome flag. DPro-only market observations must remain external market signals and cannot become winning learnings by themselves.
