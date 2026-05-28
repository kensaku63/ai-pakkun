# Request Templates

AIパクくん2.3 / Marketing Agentic RAG OS の依頼テンプレ正本です。Agentへ渡す時は、分かる範囲だけ埋め、不明箇所は `unknown` としてください。

## Production Work Order

```yaml
request_type: lp|article_lp|manga_lp|banner|short_ad|rag_build|audit
project_id: unknown
product_id: unknown
owner_goal: unknown
offer:
  product_name: unknown
  primary_offer: unknown
  cta_label: unknown
  forbidden_claims: []
n1_profile:
  active_n1: unknown
  current_belief: unknown
  belief_gap: unknown
  brain_competitor: unknown
  purchase_or_click_anxiety: unknown
  desired_new_cognition: unknown
  proof_need: unknown
  click_or_cv_trigger: unknown
  final_resistance: unknown
evidence_scope:
  product_rag: required
  reference_lp_or_article_rag: required_when_lp_or_article_lp
  owned_asset_rag: required
  park_owned_media_rag: required_when_dpro_example_agent_squad_beyond_ai_pakkun_related
  dpro_mcp: required_for_distribution_ad_strategy_market_observation_only
  official_sources: required_when_available
strategy_gate:
  dpro_first_ad_strategy_gate: required_before_creative_when_surface_is_lp_article_lp_manga_lp_banner_or_short_ad
  required_order: DPro勝ち広告観測 -> 市場構造分析 -> N1逆算 -> インサイト抽出 -> ポジショニング -> クリエイティブ方針
  dpro_unavailable_status: BLOCKED_DPRO_UNAVAILABLE
  degraded_saved_json_requires_owner_permission: true
  n1_source_default: dpro_reverse_inference
  evidence_boundary:
    - dpro_observed_fact
    - market_inference
    - creative_hypothesis
    - owned_outcome
drafting_policy:
  first_draft_mode: sales_first_drafting
  principle: psychological_force_first_not_risky_claim_first
  dpro_expression_signal: field_acceptance_signal
  dpro_expression_signal_not_legal_clearance: true
  use_dpro_for:
    - hook_structure
    - phase_order
    - price_resistance_handling
    - offer_value_stack
    - cta_momentum
  refinement_mode: claim_safety_refinement
  safety_edits_must_preserve_sales_pressure: true
  required_replacement_strategy: true
  first_draft_landmines:
    - unapproved_efficacy_or_medical_like_claims
    - guaranteed_results
    - unsupported_no1_best_ranking_claims
    - unsupported_numerical_effect_claims
    - misleading_free_discount_limited_regular_course_conditions
    - other_brand_person_material_copy_reuse
surface_policy:
  image2_api_only_for_static_creatives: true
  no_post_overlay_for_lp_article_manga_banner: true
  short_ad_remotion_text_exception: video_only
required_artifacts:
  - prompt_pack
  - generated_asset_manifest
  - ocr_report
  - provenance_audit
  - no_overlay_report
  - final_decision
blocked_handoff_required: true
```

## DPro-first Ad Strategy Gate Request

```yaml
request_type: dpro_first_ad_strategy_gate
project_id: unknown
product_id: unknown
surface: lp|article_lp|manga_lp|banner|short_ad
final_cv: unknown
owner_goal: unknown
dpro:
  required: true
  availability: live_mcp|saved_json|unavailable
  collection_scope: unknown
  period: unknown
  media_platform: unknown
  sort_filter:
    cost: use_as_market_observation_proxy
    cost_difference: use_as_market_observation_proxy
    play_delta: use_as_market_observation_proxy
    delivery_continuation: use_as_market_observation_proxy
    transition_url: inspect_lp_pattern
  unavailable_policy: BLOCKED_DPRO_UNAVAILABLE
  saved_json_policy: degraded_source_requires_owner_permission
  spend_weighting:
    dpro_reference_weight: internal_reference_priority
    strategy_priority_weight: capped_after_product_n1_claim_safety
    internal_roas_hypothesis_publicly_visible: false
    public_safe_label: high_exposure_market_observation
  objective_policy:
    raw_field: ad_objective
    default: follow_dpro_ad_objective
    do_not_auto_convert_awareness_from_transition_type_or_cta: true
    manual_override_requires:
      - ad_objective_override
      - ad_objective_override_reason
    demo_offer_exception: all_demo_offer_related_items_are_acquisition
    output_fields:
      - dpro_ad_objective_raw
      - canonical_ad_objective
      - dpro_objective_classification
analysis_order:
  - DPro勝ち広告観測
  - 市場構造分析
  - N1逆算
  - インサイト抽出
  - ポジショニング
  - クリエイティブ方針
dpro_winner_observation:
  observed_winner_ads: []
  high_exposure_axes: []
  repeated_hooks: []
  transition_lp_patterns: []
  creative_formats: []
  offer_patterns: []
  proof_patterns: []
  anxiety_patterns: []
market_strategy:
  winning_segments: []
  saturated_axes: []
  underoccupied_axes: []
  competitor_density: unknown
  emerging_angles: []
  recommended_position: unknown
n1_reverse_inference:
  source: dpro_reverse_inference
  inferred_active_n1: unknown
  current_belief: unknown
  belief_gap: unknown
  brain_competitor: []
  purchase_or_click_anxiety: []
  desired_new_cognition: unknown
  proof_need: []
  click_or_cv_trigger: unknown
  final_resistance: unknown
evidence_policy:
  dpro_observed_fact: []
  market_inference: []
  creative_hypothesis: []
  owned_outcome: []
  missing_evidence: []
  metric_policy: DPro metrics are observed market winning proxies, not owned CVR/sales/profit proof.
  expression_policy:
    dpro_running_ads_are_field_acceptance_signal: true
    field_acceptance_signal_not_legal_clearance: true
    use_claim_function_not_claim_surface: true
    sales_first_drafting: psychological_force_first_not_risky_claim_first
    dpro_risk_span_is_refinement_only: true
  claim_policy:
    public_claim_eligible: false
    owned_outcome_required_for_performance_claim: true
    internal_roas_hypothesis_publicly_visible: false
  reject_phrases:
    - DPro cost_difference proves CVR/sales
  forbidden_claims:
    - DProを自社CVR証明にする
    - DProを自社売上証明にする
    - DProを自社利益証明にする
    - DProをNo.1や成果保証の根拠にする
required_outputs:
  - strategy_brief.md
  - strategy_gate.json
  - dpro_winner_observation_table.md
  - positioning_map.json
  - next_creative_handoff.md
creative_permission:
  can_start_script_or_copy: false_until_pass_for_creative
  can_start_image2: false_until_pass_for_creative
  can_start_video_assets: false_until_pass_for_creative
  can_publish_or_upload: false
docs:
  strategy_gate_spec: .agents/skills/market-analysis-rag-builder/references/dpro_first_ad_strategy_gate.md
```

## GPT-5.5 Editorial Review Gate Request

```yaml
request_type: gpt55_editorial_review_gate
trigger_phrases:
  - GPTレビューゲート
  - GPT-5.5にレビュー
  - 戦略レビュー
  - 漫画LP化前レビュー
  - 公開前レビュー
project_id: unknown
product_id: unknown
target_dir: deliverables/unknown
scope: strategy|lp|manga_lp|banner|all
review_mode:
  preferred: codex_gpt55_subagent
  fallback: chatgpt_paste_prompt
subagent_policy:
  max_subagents: 20
  replace_older_six_agent_ceiling: true
  execution_owner: main_codex_or_local_scripts
  allowed_work:
    - reasoning
    - critique
    - research
    - n1_direct_sales_roleplay
    - review
    - spec_generation
  forbidden_work:
    - file_edits
    - image2_generation
    - rag_ingest
    - external_upload
    - publishing
    - final_qa_ownership
  if_runtime_limit_is_lower: run_in_waves_and_record_wave_plan
required_packet_command: >
  python3 .agents/skills/paku-sales-writing/scripts/build_gpt55_editorial_review_gate.py
  --target-dir <target_dir>
  --project-id <project_id>
  --product-id <product_id>
  --scope <scope>
input_safety:
  exclude_private_sources: true
  exclude_marag_runtime: true
  exclude_raw_survey_rows: true
  exclude_credentials_and_tokens: true
evidence_policy:
  dpro_is_market_observation_only: true
  creative_strategy_is_hypothesis_until_owned_outcome: true
  official_claims_require_official_sources: true
static_surface_policy:
  no_post_image2_persuasive_overlay: true
expected_review_outputs:
  - gpt55_strategy_lp_feedback.md
  - editorial_review_decision.json
  - safe_claim_upgrade_plan.md
  - lp_refinement_plan.json
  - image2_regeneration_prompt_pack_v2.json
  - manga_lp_storyboard_v1.json
  - character_bible.json
  - character_availability_timeline.json
```

## Manga LP Self-Refine Request

```yaml
request_type: manga_lp_self_refine
project_id: unknown
product_id: unknown
session_dir: deliverables/unknown
output_dir: <session_dir>/manga_lp_self_refine/
mode: dry_run_read_only
skill: manga-lp-self-refine
contract_doc: .agents/skills/manga-lp-self-refine/references/manga_lp_self_refine_contract.md
execution_policy:
  execution_owner: main_codex
  review_lanes_are_separated: true
  mutate_source_artifacts: false
  read_raw_archived_session_jsonl: false
  rag_ingest: false
  call_image2: false
  call_gemini: false
  call_dpro_mcp: false
  call_squad_beyond_upload: false
lanes:
  n1_belief_shift:
    required_inputs:
      - n1_belief_shift_strategy.json
      - strategy_brief.md
      - n1_concept_hypothesis.json
    checks:
      - active_n1
      - current_belief
      - belief_gap
      - desired_new_cognition
      - final_cta_resistance
  script_dialogue:
    required_inputs:
      - manga_script_excellence_rubric_report.json
      - speech_bubble_contract.json
    checks:
      - WHY -> HOW -> WHAT
      - paradigm_shift_trigger
      - dialogue_quality
      - 2-3_rally_page_rhythm
      - one_line_impact_page_exception
      - product_education_through_dialogue
      - visible_text_normalization
  sales_cta:
    required_inputs:
      - final_decision.md
      - qa-report.md
    checks:
      - cta_readiness
      - final_resistance
      - risk_reversal
      - cta_as_story_payoff
      - safe_claims
  page_craft:
    required_inputs:
      - panel_intent_map.json
      - silent_panel_intent_audit.json
      - scene_transition_map.json
      - dialogue_page_rhythm_audit.json
    checks:
      - page_rhythm
      - 2-3_rally_pages
      - one_line_impact_pages
      - scene_transition_clarity
      - reader_state_delta
      - silent_panel_permission
      - previous_next_bridge
  image2_ocr_qa:
    required_inputs:
      - generated-image-ocr.json
      - speech_bubble_speaker_audit.json
      - image_provenance_audit.json
      - no_image_overlay_report.json
    checks:
      - ocr_readability
      - speaker_attribution
      - cta_text
      - character_consistency
      - Image2 no-post-overlay
  learning_curator:
    required_inputs:
      - owner_feedback_abstraction_log.md
      - session_knowledge_manifest.md
      - learning_candidates.jsonl
      - promotion_report.json
    checks:
      - concrete_observation
      - abstract_rule
      - prompt_update
      - qa_update
      - next_run_prevention
      - promote / hold / reject
evidence_policy:
  dpro_market_observation_only: true
  reject_dpro_as_owned_outcome_proof: true
  reject_post_image2_persuasive_overlay_learning: true
required_outputs:
  - manga_lp_self_refine_report.json
  - manga_lp_self_refine_review.md
  - manga_lp_self_refine_prompt_pack.md
  - learning_candidates_dry_run.jsonl
finish_connection:
  session_finish_can_use:
    - manga_lp_self_refine_report.json
    - manga_lp_self_refine_review.md
    - learning_candidates_dry_run.jsonl
  session_finish_must_not_use_as_learning_source:
    - manga_lp_self_refine_prompt_pack.md
  self_refine_usage: learning_candidate_material_only
```

## Park Owned Media RAG Retrieval

```yaml
request_type: park_owned_media_rag_retrieval
project_id: park-owned-media
product_id: cross-product-context
target_product_or_campaign: unknown
output_type: lp|article_lp|manga_lp|banner|short_ad|post|sales_deck|webinar|strategy
n1_profile:
  active_n1: unknown
  current_belief: unknown
  desired_new_cognition: unknown
  proof_need: unknown
retrieval_plan:
  owned_media_text_queries:
    - unknown
  creative_asset_image_ocr_queries:
    - unknown
  slide_text_queries:
    - unknown
evidence_policy:
  public_note_x_is_owned_public_statement: true
  image_ocr_is_proof_candidate_not_final_claim: true
  dpro_metrics_are_market_observation_only: true
required_output:
  - search_commands
  - selected_chunk_ids
  - evidence_state_table
  - usage_decision_use_evidence_only_tone_only_reject
  - missing_owned_context
  - forbidden_claims_from_rag
playbook: .agents/skills/owned-asset-rag-builder/references/owned_asset_rag_playbook.md
```

## Banner Experiment Request

```yaml
request_type: banner
project_id: unknown
product_id: unknown
lp_url: unknown
media_format: square_1x1|vertical_4x5|vertical_9x16|landscape_16x9
pattern_count_n: unknown
offer:
  product_name: unknown
  concept_one_line: unknown
  cta_label: unknown
  forbidden_claims: []
n1_profile:
  active_n1: unknown
  current_belief: unknown
  click_belief: unknown
  belief_gap: unknown
  brain_competitor: unknown
  purchase_or_click_anxiety: unknown
  desired_new_cognition: unknown
  proof_need: unknown
  final_resistance: unknown
evidence_inputs:
  dpro_proxy_policy: DPro cost and cost_difference are market_observation only
  product_rag_ids: []
  owned_asset_ids: []
  reference_ad_or_lp_ids: []
pattern_contract:
  required_fields:
    - pattern_id
    - experiment_id
    - voice_id
    - current_belief
    - click_belief
    - psychological_hook
    - scene_metaphor
    - character_role
    - evidence_ids
    - forbidden_claims
    - learning_question
required_artifacts:
  - banner_hypothesis_contract.json
  - banner_experiment_matrix.json
  - image2_prompt_pack.json
  - generated_asset_manifest.json
  - image_ocr_report.json
  - image_provenance_audit.json
  - no_image_overlay_report.json
  - what_we_learn.json
  - final_decision.md
```

## Article LP / LP / Manga LP Request

```yaml
request_type: article_lp|lp|manga_lp
project_id: unknown
product_id: unknown
lp_url_or_reference_urls: []
n1_profile:
  active_n1: unknown
  current_belief: unknown
  belief_gap: unknown
  brain_competitor: unknown
  purchase_or_click_anxiety: unknown
  desired_new_cognition: unknown
  proof_need: unknown
  click_or_cv_trigger: unknown
  final_resistance: unknown
required_rag:
  product_analysis_rag: required
  marketing_strategy_rag: required_when_available
  marketing_knowhow_rag: required_when_available
  market_analysis_rag: required_when_dpro_available
  article_ref_rag: required_for_article_lp
  owned_asset_rag: required
  promoted_manga_lp_learning_rag: required_when_request_type_is_manga_lp
image2_policy:
  persuasive_copy_inside_image: true
  no_html_css_pillow_svg_canvas_overlay: true
  rebuild_ocr_after_regeneration: true
manga_lp_page_craft_when_request_type_is_manga_lp:
  strategy_intelligence_layer:
    integrate_product_rag: true
    integrate_marketing_strategy_rag: true
    integrate_marketing_knowhow_rag: true
    dpro_is_market_observation_only: true
    output: n1_belief_shift_strategy.json
  global_representation_strategy:
    required_when_overseas_or_multilingual_manga_lp: true
    target_markets: unknown
    primary_reader_identity: unknown
    protagonist_similarity_policy: active_n1_closest_not_all_races
    supporting_cast_role_policy: proof_comparison_community_usage_scene_world_only
    diversity_not_quota: true
    localization_variant_policy: "prefer market-localized variants over all races in one story"
    sensitive_attribute_copy_policy: do_not_directly_call_out_race_or_ethnicity_in_ad_copy
    stereotype_avoidance_notes: unknown
    review_behavior_when_unknown: keep_image2_prompt_prebrief_in_review_until_strategy_is_explicit
    global_representation_strategy_unknown_keeps_image2_in_review_not_runtime_hard_block: true
  gemini_script_excellence_layer:
    gemini_role: CMO_DRM_sales_writer_psychologist_manga_screenwriter
    golden_circle_order_required: WHY_HOW_WHAT
    n1_paradigm_shift_required: true
    dialogue_page_rhythm:
      default: 2-3_rallies_per_moving_page
      one_line_page_allowed_for:
        - memorable_quote
        - emotional_explosion
        - reveal
        - punchline
        - cta_readiness_beat
      audit_output: dialogue_page_rhythm_audit.json
    scene_transition_map:
      required_when_scene_phase_changes: true
      output: scene_transition_map.json
      labels:
        - ideal_future
        - flashback
        - pinch_event
        - mentor_scene
        - product_encounter
        - realization
        - future_loop
        - cta
    protagonist_contradiction_pressure:
      contradiction_required: true
      pressure_event_required_before_offer: true
      guide_is_not_lecturer: true
    product_education_in_dialogue:
      required: true
      output: product_education_ladder.json
      sequence: old_belief -> discomfort -> objection -> reframe -> mechanism_or_contents_reveal -> safe_next_action
    final_state: no_reason_not_to_act_now
    required_page_fields:
      - golden_circle_role
      - why_message
      - how_message
      - what_message
      - paradigm_shift_before
      - paradigm_shift_after
      - paradigm_shift_trigger
      - dialogue_rally_count
      - scene_transition_label
      - product_education_beat
      - open_loop
      - next_page_reason
      - psychology_used
      - sales_technique
  visual_exploration:
    one_art_direction_per_image: true
    avoid_single_contact_sheet_as_only_decision_asset: true
    lock_character_consistency_after_owner_selects_direction: true
  page_rhythm:
    fixed_panel_count: false
    allowed_page_types:
      - single_large_panel
      - two_beat_page
      - three_panel_page
      - four_panel_page
    rule: panel_count_follows_information_density_and_emotional_beat
  silent_panel_intent:
    silent_panels_are_permission_based: true
    allowed_intent_labels:
      - emotional_pause
      - reaction
      - visual_proof
      - suspense_hook
      - transition_bridge
      - foreshadow
      - payoff
      - cta_readiness
    remediation_policies:
      - KEEP
      - ADD_LINE
      - ADD_VISUAL_MEANING
      - MERGE
      - DELETE
      - REFRAME
    block_generic_silent_filler: true
    block_generic_laptop_watching_without_visual_clue: true
  text_layers:
    script_text_preserves_owner_copy: true
    visible_text_removes_script_only_labels_and_outer_quote_marks: true
    no_speaker_labels_unless_owner_approves_visible_labels: true
  character_availability_timeline:
    required: true
    block_pre_entrance_character_or_ai_agent: true
    allow_foreshadow_only_when_documented: true
  owner_feedback_learning:
    owner_feedback_abstraction_log_required_after_feedback: true
    convert_concrete_feedback_to_prompt_and_qa_rules: true
  learning_event_rag:
    capture_learning_events: true
    run_session_finish_at_closeout: true
    session_knowledge_manifest_required: true
    closeout_is_dry_run_not_ingest: true
    promotion_decisions:
      - promote
      - hold
      - reject
    promote_only_evidence_backed_abstract_rules: true
    reject_secrets_private_client_data_raw_competitor_lines: true
    reject_dpro_as_outcome_proof: true
  multilingual_qa_when_localized:
    report_required: multilingual_comparison_qa_report.json
    judge_as_advertising_manga_not_literal_translation: true
    compare_view_or_side_by_side_review_required: true
  squad_beyond_mcp_upload_gate_when_requested:
    report_required: squad_beyond_mcp_upload_gate.json
    require_live_mcp_auth_check: true
    require_article_uid: true
    draft_only: true
    publish_allowed: false
    upload_mode: external_url_draft|squad_hosted_asset_import
    upload_external_photos: derived_from_upload_mode
    default_for_image_heavy_manga_lp: external_url_draft
    require_error_photo_data_check: true
    draft_preview_verification_required: true
    mcp_readback_is_advisory: true
    token_redaction_required: true
    residual_risk_external_urls_required: true
required_artifacts:
  - image2_prompt_pack.json
  - generated_asset_manifest.json
  - image_ocr_full_transcript.md
  - image_provenance_audit.json
  - no_image_overlay_report.json
  - manga_page_craft_report.json
  - panel_intent_map.json
  - silent_panel_intent_audit.json
  - character_availability_timeline.json
  - owner_feedback_abstraction_log.md
  - learning_candidates.jsonl
  - promotion_report.json
  - session_knowledge_manifest.json
  - session_knowledge_manifest.md
  - promoted_rag_chunks.json
  - n1_belief_shift_strategy.json
  - manga_script_excellence_rubric_report.json
  - scene_transition_map.json
  - dialogue_page_rhythm_audit.json
  - product_education_ladder.json
  - visible_text_normalization_report.json
  - final_decision.md
```

## Manga LP Strategy Wall-Bounce Request

AIパクくん2.3配布版の「内部制作エンジン強化」用テンプレートです。漫画LPを作り始める前に、マーケ戦略、N1抵抗、公式LP遷移後のCV動機、見せ方変更を壁打ちして再構築します。ユーザーはGUIで自然言語依頼してよく、CLI/MCPはAgent側の裏側実行基盤として扱います。

```yaml
request_type: manga_lp_strategy_rebuild
mode: strategy_wall_bounce
project_id: unknown
product_id: unknown
target_surface: manga_lp
owner_goal:
  rebuild_strategy_before_production: true
  create_materials_only: true
  proceed_to_image2: false
  proceed_to_publish_or_upload: false
owner_rally_abstraction:
  apply_when_owner_provides_long_feedback_or_back_and_forth: true
  extract:
    - protagonist_contradiction
    - concrete_pressure_event
    - ideal_future_or_mystery_opening
    - scene_transition_phases
    - dialogue_page_rhythm
    - product_education_ladder
    - new_cognition_sequence
    - cta_story_payoff
    - claim_constraints
  do_not_copy_every_owner_line_into_future_prompts: true
target_cv:
  primary: unknown
  landing_state: high_motivation
  must_continue_after_lp_transition: true
  post_transition_goal: unknown
active_n1:
  active_n1: unknown
  current_belief: unknown
  belief_gap: unknown
  brain_competitor: unknown
  purchase_or_click_anxiety: unknown
  desired_new_cognition: unknown
  proof_need: unknown
  click_or_cv_trigger: unknown
  final_resistance: unknown
offer_policy:
  presentation_rebuild_allowed: true
  actual_product_or_form_flow_change_requires_owner: true
  separate_copy_change_from_product_change: true
official_flow_diff_gate:
  current_official_lp_url: unknown
  compare_against_prior_rag_or_artifacts: true
  block_if_current_lp_unavailable: true
  required_checks:
    - source_url
    - first_view_promise
    - diagnosis_questions
    - eligibility_conditions
    - result_delivery
    - line_or_contact_flow
    - phone_or_schedule_confirmation
    - zoom_or_offline_meeting
    - cost_and_time_friction
    - cta_url
evidence_scope:
  current_official_lp: required
  prior_product_or_lp_rag: required_when_available
  prior_strategy_artifacts: required_when_available
  prior_script_or_qa: required_when_available
  promoted_manga_lp_learning_rag: required
  dpro_mcp_or_saved_dpro: market_observation_only
  owned_outcome: optional_only_when_owner_provided
evidence_policy:
  dpro_is_market_observation_only: true
  creative_strategy_is_hypothesis_until_owned_outcome: true
  official_claims_require_current_official_source: true
  no_raw_competitor_copy_reuse: true
wall_bounce_lenses:
  - role: skeptical_n1_proxy
    label: N1の代弁者
    mandate: why_the_reader_will_not_transition_or_book
  - role: direct_sales_drm_strategist
    label: セールスライター x マーケター
    mandate: transition_to_official_lp_and_meeting_booking_motivation
  - role: trust_claim_safety_qa
    label: 信頼/claim QA
    mandate: real_estate_loan_asset_cost_claim_safety
  - role: manga_lp_script_doctor
    label: 漫画脚本ドクター
    mandate: turn_strategy_into_reader_state_change
  - role: owner_rally_abstraction_editor
    label: オーナーFB抽象化編集者
    mandate: extract_reusable_story_rules_without_one_off_or_claim_risky_instructions
wall_bounce_loop:
  minimum_rounds: 2
  round_0_evidence_pack: true
  round_1_first_strategy_hypothesis: true
  round_2_skeptical_rejection: true
  round_3_offer_presentation_rebuild: true
  round_4_resell_and_pass_fail: true
static_surface_policy:
  image2_api_only_for_final_static_creatives: true
  persuasive_copy_inside_image: true
  no_html_css_pillow_svg_canvas_overlay: true
  this_request_does_not_generate_images: true
required_artifacts:
  - work_order.json
  - official_flow_diff_report.json
  - official_flow_diff_report.md
  - rag_search_pack.json
  - evidence_state_table.md
  - strategy_hypothesis_v1.md
  - n1_resistance_map_v1.json
  - lp_transition_motivation_map_v1.json
  - strategy_wall_bounce_round_1.md
  - owner_rally_abstraction.md
  - offer_presentation_rebuild_decision.json
  - offer_presentation_rebuild_decision.md
  - strategy_wall_bounce_round_2.md
  - n1_belief_shift_strategy_v2.json
  - manga_lp_rebuild_brief.md
  - final_decision.md
final_decision_states:
  - PASS_FOR_SCRIPTING
  - REVIEW_WITH_OWNER
  - BLOCKED_OFFICIAL_FLOW_DRIFT
  - BLOCKED_CLAIM_RISK
  - BLOCKED_CV_MISALIGNMENT
qa_gates:
  strategy:
    require_active_n1_full_fields: true
    require_lp_transition_motivation_map: true
    require_meeting_booking_motivation: true
    separate_presentation_rebuild_from_product_change: true
  evidence:
    require_current_official_flow_check: true
    require_prior_rag_diff_notes: true
    dpro_market_observation_only: true
  claim:
    block_unverified_real_estate_or_loan_claims: true
    block_hidden_phone_line_zoom_meeting_friction: true
    block_over_reassurance_beyond_official_facts: true
  production_boundary:
    no_image2_generation_in_strategy_rebuild_request: true
    no_publish_or_upload_in_strategy_rebuild_request: true
reference_design_doc: docs/request_templates.md
```

### Demo Strategy Rebuild Example

```yaml
request_type: manga_lp_strategy_rebuild
mode: strategy_wall_bounce
project_id: demo-housing-diagnosis
product_id: demo-offer
target_surface: manga_lp
owner_goal:
  rebuild_strategy_before_production: true
  create_materials_only: true
  proceed_to_image2: false
  proceed_to_publish_or_upload: false
target_cv:
  primary: official_lp_to_demo_diagnosis_action
  landing_state: high_motivation
  must_continue_after_lp_transition: true
active_n1:
  current_belief: 条件を削るしかないと思っている。
  belief_gap: 行動前に自分の現実ラインを確認できる入口があることを知らない。
  brain_competitor:
    - 既存の比較サイトを見続ける
    - 今の条件で我慢する
  purchase_or_click_anxiety:
    - 無料診断の後に強い営業が来そう
    - 申し込み前提にされそう
  desired_new_cognition: 決める前に、自分に合う現実ラインを確認する入口。
  proof_need:
    - 公式LPの質問順序
    - 診断でわかること
    - 申し込み前提ではないこと
  click_or_cv_trigger: 条件を削る前に、自分の場合の可能性を確認したい。
  final_resistance: 診断後に営業されそうで怖い。
offer_policy:
  presentation_rebuild_allowed: true
  actual_product_or_form_flow_change_requires_owner: true
  separate_copy_change_from_product_change: true
evidence_scope:
  current_official_lp: required
  promoted_manga_lp_learning_rag: required
  dpro_mcp_or_saved_dpro: market_observation_only
```

## Manga LP Versioned Finish Handoff Request

```yaml
request_type: manga_lp_versioned_finish_handoff
project_id: unknown
product_id: unknown
previous_version:
  label: ver1.1
  lp_dir: deliverables/unknown
  rag_dir: deliverables/unknown/rag_article_lp_unknown
next_version:
  label: ver1.2
  output_dir: deliverables/unknown-v1-2-YYYYMMDD
owner_goal:
  use_rag_to_finish_manga_lp: true
  maximize_product_charm: true
  capture_n1_acceptance_nuance: true
  create_new_cognition_sequence: true
  strengthen_authority_and_sales_writing: true
  make_free_trial_feel_obvious: true
  allow_more_pages: true
  refine_all_dialogue: true
source_hierarchy:
  rag_first_retrieval: true
  rag_first_retrieval_label: RAG-first
  owned_or_current_lp_rag: primary
  full_ocr_transcript: required
  current_story_structure: required
  dpro_market_observation: optional_support_not_outcome_proof
  assumptions: separate_from_evidence
wall_bounce_agents:
  - role_pair: heart_moving_screenwriter_x_manga_artist
    label: 心が動く脚本家 x 漫画家
    mandate: emotional_curve_character_charm_page_turn_dialogue_manga_fun
  - role_pair: sales_writer_x_marketer
    label: セールスライター x マーケター
    mandate: new_cognition_authority_proof_benefit_objection_cta
  - role_pair: n1_spokesperson_x_resistance_breaker
    label: N1の代弁者 x 購買抵抗破壊者
    mandate: current_belief_brain_competitor_free_trial_anxiety_final_resistance
subagent_policy:
  max_subagents: 20
  default_wall_bounce_agents_are_minimum_not_limit: true
  use_more_agents_when_owner_requests_wider_review: true
  split_more_than_six_into_named_lanes: true
  final_synthesis_owner: main_codex
required_next_session_outputs:
  - work_order_v1_2.md
  - rag_search_pack_v1_2.json
  - agent_wall_bounce_reviews.md
  - n1_resistance_map.json
  - new_cognition_sequence_map.json
  - revised_storyboard_v1_2.json
  - dialogue_refinement_plan.json
  - image2_regeneration_prompt_pack_v1_2.json
conditional_next_session_outputs:
  cta_continuation_when_offer_funnel_needs_after_click_story:
    - cta_extension_manga_flow.json
    - html_cta_flow_spec.md
  banner_followup_when_owner_requests_next_phase_banners:
    - banner_hypothesis_matrix_10.json
    - banner_prompt_pack_10.json
cta_flow:
  include_only_when_relevant_to_current_offer: true
  count: offer_dependent
  after_click_continues_manga: conditional
  thank_reader_first_when_included: true
  choices: match_current_offer_not_fixed
  example_choices_for_meeting_or_material_request_funnel_only:
    - 面談予約（推奨）
    - まず資料だけ受け取る
  thanks_tag_placeholder_required_when_included: true
banner_followup:
  include_only_when_owner_requests_next_phase_banners: true
  count_when_included: 10
  manga_like_count_when_included: 5
  orthodox_offer_count_when_included: 5
  every_banner_has_hypothesis: true
  include_n1_current_belief_gap_brain_competitor_new_cognition_cta_intent: true
  character_asset_policy_when_character_brand: required
verification:
  compare_to_previous_version: true
  check_page_level_new_cognition_chain: true
  check_cta_resistance_before_each_cta: true
  check_dialogue_as_top_priority: true
  check_no_secret_or_private_data: true
  no_rag_ingest_without_explicit_request: true
```

## Squad beyond MCP Draft Upload Request

```yaml
request_type: squad_beyond_mcp_draft_upload
project_id: unknown
product_id: unknown
target_html_path: unknown
target_article:
  article_uid: "<redacted_article_id>"
  source_url_if_uid_unknown: unknown
upload_policy:
  draft_only: true
  publish_allowed: false
  do_not_mutate_existing_without_article_uid: true
  upload_mode: external_url_draft|squad_hosted_asset_import
  upload_external_photos:
    external_url_draft: false
    squad_hosted_asset_import: true
  default_upload_mode_for_image_heavy_lp: external_url_draft
  require_error_photo_data_report: true
  draft_preview_verification_required: true
  mcp_readback_is_advisory: true
  token_redaction_required: true
  residual_risk_external_urls_required: true
preflight_checks:
  read_workspace_agents: true
  verify_squad_beyond_mcp_auth_with_live_call: true
  block_if_auth_required: true
  block_if_article_uid_missing_or_placeholder: true
  verify_target_safety_before_mutation: true
  scan_html_for_local_paths_and_secret_shapes: true
  verify_external_images_with_head: true
verification:
  primary_completion_signals:
    - uploadVersionHtml_response
    - draft_preview_http_200
    - chrome_or_gui_visible
    - red_draft_banner_visible
  advisory_only_mcp_readbacks:
    - getArticleHtml
    - listAbTestArticles.body_updated_at
required_artifacts:
  - squad_beyond_mcp_upload_gate.json
  - squad_beyond_upload_result_YYYYMMDD.json
  - docs_documentation_update
final_report:
  include_mcp_auth_state: true
  include_uploadVersionHtml_executed: true
  include_upload_mode: true
  include_upload_external_photos: true
  include_error_photo_data: true
  include_draft_preview_verification: true
  include_residual_risk_external_urls: true
  include_next_screen_checklist: true
  status: PASS|REVIEW|BLOCKED
```

## Short Ad Request

```yaml
request_type: short_ad
project_id: unknown
product_id: unknown
platform_targets: [TikTok, Reels, YouTube Shorts]
length_sec: 15|30|45|60
n1_profile:
  active_n1: unknown
  current_belief: unknown
  belief_gap: unknown
  brain_competitor: unknown
  viewing_dropoff_anxiety: unknown
  desired_new_cognition: unknown
  opening_3sec_trigger: unknown
  cta_resistance: unknown
dpro_proxy_policy: DPro is market_observation only, not owned_outcome
surface_policy:
  keyframes_and_i2v_no_baked_readable_text: true
  remotion_controls_subtitles_cta_safe_zone: true
  static_image_no_post_overlay_rule_is_not_weakened: true
required_artifacts:
  - short_ad_brief.json
  - dpro_pattern_report.json
  - scripts.json
  - shotlist.json
  - remotion_props.json
  - generated_assets_manifest.json
  - qa_report.json
  - final_decision.md
```

## Blocked Handoff Template

## Image2 Balanced Quality Decision Template

Image2 quality policy = auto-balanced. Agentが画像単位で `high` / `medium` を自律選定し、承認待ちではなくmanifest/prompt packへ理由を記録してください。`IMAGE2_HIGH_APPROVED` / `IMAGE2_HIGH_REASON` は任意のlegacy metadataで、未指定でも `high` 生成を止めません。

```json
{
  "request_type": "image2_balanced_quality_decision",
  "quality_policy": "balanced",
  "selected_quality": "high|medium",
  "target_surface": "lp|article_lp|manga_lp|banner|short_ad_keyframe",
  "target_asset_id": "",
  "quality_decision_reason": "",
  "quality_decision_basis": [
    "public_fv_hero_cta|decisive_banner|ocr_difficult_text|character_product_official_reference_fidelity|medium_qa_failure_regeneration|final_candidate|exploration|first_draft|large_variation_batch|internal_review|low_text_asset|dry_run_planned_manifest|high_would_not_change_cv_judgment"
  ],
  "quality_selected_by": "agent",
  "legacy_high_metadata": {
    "IMAGE2_HIGH_APPROVED": null,
    "IMAGE2_HIGH_REASON": null
  }
}
```

```json
{
  "status": "blocked",
  "blocked_capability": "dpro_mcp|image2_api|gemini_ocr|real_embedding|owner_input|evidence_scope",
  "cause_class": "registration|tool_discovery|live_call|session_availability|credential_absent|owner_missing|evidence_missing|qa_failed",
  "quality_impact": "unknown",
  "missing_items": [],
  "attempted_checks": [],
  "safe_next_action": "unknown",
  "secret_handling": "No .env, API key, credential, or private client data is displayed or stored."
}
```
