# DPro-first Ad Strategy Gate

AIパクくん2.3配布版では、広告制作前の戦略ゲートを `DPro-first Ad Strategy Gate` として扱います。これはN1を軽視する変更ではなく、N1を最初から思いつきで固定せず、DProの勝ち広告観測から逆算して強くするための上流ゲートです。

## Core Principle

- DProは任意参考ではなく、LP、article LP、manga LP、banner、short ad の制作前に最初に見る市場ファクトです。
- 必須順序は `DPro勝ち広告観測 -> 市場構造分析 -> N1逆算 -> インサイト抽出 -> ポジショニング -> クリエイティブ方針` です。
- `DPro観測上の勝ち広告/高露出広告` と `自社の実売上/CVR証明` は分けます。
- DProの `cost`、`cost_difference`、再生差分、配信継続、遷移URL、LP内容は、内部判断では市場露出proxyとして重く扱います。
- DPro metrics are observed market winning proxies, not owned CVR/sales/profit proof.
- 外部向けclaimでは、DProをCVR、売上、利益、No.1、成果保証の根拠にしません。
- DPro live MCPが使えない場合は、原則 `BLOCKED_DPRO_UNAVAILABLE` です。保存済みDPro JSONは、オーナーが明示許可した場合だけ degraded source として使えます。

## DPro消化額グラデーション

DPro `cost` / `cost_difference` は内部獲得シグナルとして絶対消化額tierへ変換します。`dpro_reference_weight` はDPro内の参考強度、`strategy_priority_weight` は商品/N1/claim safetyを通した制作採用強度です。`internal_roas_hypothesis_band` は内部専用で、strategy briefの公開候補文、Image2 prompt、LP/記事LP/漫画LP/バナーのvisible textには出しません。

| tier | 消化額 | 内部ROAS仮説 | reference |
|---|---:|---|---:|
| B0 | <=10万円 | 120%以下 | 0.03-0.045 |
| B1 | 10-50万円 | 120-130% | 0.045-0.075 |
| B2 | 50-100万円 | 約150% | 0.075-0.115 |
| B3 | 100-200万円 | 170-190% | 0.115-0.18 |
| B4 | 200-300万円 | 約200% | 0.18-0.28 |
| B5 | 300-500万円 | 220-280% | 0.28-0.44 |
| B6 | 500-1000万円 | 300%+ | 0.44-0.66 |
| B7 | 1000-2000万円 | 400%+ | 0.66-0.92 |
| B8 | 2000万円以上 | 500%+仮説 | 0.92-0.995 |

B5以上かつ `strategy_priority_weight >= 0.3` を、制作前に強く参考にできるDPro材料の目安にします。B5の300-500万円帯を大HITの臨界点として扱い、B7/B8へ近づくほどシンギュラリティ型に加速して参考強度を上げます。ただし、商品不一致、N1不一致、critical risk、外部成果claim転用リスクがある場合は高消化額でも `market_learning_only` とし、制作採用はしません。

## DPro Objective Classification

獲得/認知は原則DPro MCPの `ad_objective` に従います。`transition_type=記事LP`、`アンケートLP`、CTA、遷移URLが獲得っぽく見えても、DPro側が `AWARENESS` なら認知として記録します。違和感がある場合のみ、`ad_objective_override` と `ad_objective_override_reason` を入れてmanual overrideします。理由なしのoverrideは無効です。

例外: demo_offer関連itemは、`demo_offer`、`デモ住宅診断`、`デモ診断オファー`、`example-offer.test`、`example-offer.test` などに該当する場合、DPro側が `AWARENESS` でも全て獲得系として扱います。

strategy artifactには以下を分けて残します。

- `dpro_ad_objective_raw`: DPro MCPの生分類。
- `canonical_ad_objective`: 戦略上の正規分類。
- `dpro_objective_classification.source`: `dpro_ad_objective`、`demo_offer_exception`、`manual_override`、`unknown`。
- `dpro_objective_classification.override_reasons`: 訂正理由。

## Source Modes

| availability | 意味 | production decision |
|---|---|---|
| `live_mcp` | DPro MCPのlive callで取得した観測 | 通常のDPro-first gateとして扱う |
| `saved_json` | 保存済みDPro JSONや過去取得結果 | degraded source。取得日、範囲、古さを明記し、owner許可時だけ使う |
| `unavailable` | MCP登録、tool discovery、live call、session availabilityのいずれかで使えない | `BLOCKED_DPRO_UNAVAILABLE` |

## Evidence Boundary

| state | 使ってよい内容 | 禁止 |
|---|---|---|
| `dpro_observed_fact` | DProで観測した広告、cost、cost_difference、再生差分、配信継続、transition_url、遷移先LP構造 | 自社CVR/売上/利益として書く |
| `market_inference` | 勝ち広告観測から逆算した市場構造、飽和軸、未占拠軸、N1候補 | 事実・実績として断定する |
| `creative_hypothesis` | N1信念変化、訴求、CTA、漫画/バナー/LP表現案 | 検証済み成果として扱う |
| `owned_outcome` | 自社配信結果、CV、商談、売上、owner承認済み実績 | DPro proxyと混ぜる |

## Decision States

| status | 意味 |
|---|---|
| `PASS_FOR_CREATIVE` / `pass_for_creative` | DPro観測、N1逆算、インサイト、ポジショニング、証拠境界が揃い、制作に進める |
| `REVIEW_WITH_OWNER` / `review_with_owner` | 見せ方、N1補正、導線、offer presentation にowner確認が必要 |
| `BLOCKED_DPRO_UNAVAILABLE` / `blocked_dpro_unavailable` | DPro live MCPも許可済みsaved JSONも使えない |
| `BLOCKED_STRATEGY_INCOMPLETE` / `blocked_strategy_incomplete` | N1、offer、CTA、ポジショニング、証拠境界のいずれかが不足 |
| `BLOCKED_CLAIM_RISK` / `blocked_claim_risk` | DProや競合観測を外部成果claimへ転用する危険がある |

## Required `strategy_brief.md`

```md
# DPro-first Ad Strategy Gate Brief

## 1. 制作目的
- project_id:
- product_id:
- surface: lp | article_lp | manga_lp | banner | short_ad
- final_cv:
- owner_goal:
- status: PASS_FOR_CREATIVE | REVIEW_WITH_OWNER | BLOCKED_DPRO_UNAVAILABLE | BLOCKED_STRATEGY_INCOMPLETE | BLOCKED_CLAIM_RISK

## 2. DPro勝ち広告観測
- dpro_collection_scope:
- period:
- media/platform:
- sort/filter:
- observed_winner_ads:
- high_exposure_axes:
- repeated_hooks:
- transition_lp_patterns:
- creative_formats:
- offer_patterns:
- proof_patterns:
- anxiety_patterns:
- what_is_fact:
- what_is_inference:

## 3. 市場構造とポジショニング
- winning_segments:
- saturated_axes:
- underoccupied_axes:
- competitor_density:
- emerging_angles:
- positioning_map_axes:
- recommended_position:
- reasons_to_avoid_axes:

## 4. N1逆算
- inferred_active_n1:
- current_belief:
- belief_gap:
- brain_competitor:
- purchase_or_click_anxiety:
- desired_new_cognition:
- proof_need:
- click_or_cv_trigger:
- final_resistance:

## 5. インサイト
- core_insight:
- old_belief:
- new_belief:
- paradigm_shift_trigger:
- why_now:
- why_this_offer:
- emotional_trigger:
- rational_trigger:

## 6. オファー提示
- primary_offer:
- cta_label:
- cta_intent:
- what_to_show:
- what_not_to_show:
- copy_changes_allowed:
- product_or_flow_changes_need_owner:

## 7. 証拠境界
- source_fact:
- dpro_observed_fact:
- market_inference:
- creative_hypothesis:
- owned_outcome:
- missing_evidence:
- forbidden_claims:
- safe_wording_rules:

## 8. 媒体別制作方針
- lp/article_lp:
- manga_lp:
- banner:
- short_ad:

## 9. 制作許可判定
- decision:
- blocking_items:
- owner_questions:
- next_creative_handoff:
```

## Required `strategy_gate.json`

```json
{
  "request_type": "dpro_first_ad_strategy_gate",
  "surface": "lp|article_lp|manga_lp|banner|short_ad",
  "status": "pass_for_creative|review_with_owner|blocked_dpro_unavailable|blocked_strategy_incomplete|blocked_claim_risk",
  "dpro": {
    "required": true,
    "availability": "live_mcp|saved_json|unavailable",
    "collection_scope": "unknown",
    "observed_winner_ads": [],
    "high_exposure_axes": [],
    "repeated_hooks": [],
    "transition_lp_patterns": [],
    "metric_policy": "DPro metrics are observed market winning proxies, not owned CVR/sales/profit proof."
  },
  "market_strategy": {
    "winning_segments": [],
    "saturated_axes": [],
    "underoccupied_axes": [],
    "recommended_position": "unknown"
  },
  "n1": {
    "source": "dpro_reverse_inference",
    "active_n1": "unknown",
    "current_belief": "unknown",
    "belief_gap": "unknown",
    "brain_competitor": [],
    "purchase_or_click_anxiety": [],
    "desired_new_cognition": "unknown",
    "proof_need": [],
    "click_or_cv_trigger": "unknown",
    "final_resistance": "unknown"
  },
  "belief_shift": {
    "old_belief": "unknown",
    "new_belief": "unknown",
    "paradigm_shift_trigger": "unknown",
    "core_insight": "unknown"
  },
  "evidence_state": {
    "dpro_observed_fact": [],
    "market_inference": [],
    "creative_hypothesis": [],
    "owned_outcome": [],
    "missing_evidence": []
  },
  "creative_permission": {
    "can_start_script_or_copy": false,
    "can_start_image2": false,
    "can_start_video_assets": false,
    "can_publish_or_upload": false
  }
}
```

## Surface Handoff Rules

- `lp/article_lp`: DPro遷移先LPの構造、proof order、CTA位置、離脱不安を学び、自社LPでは競合生コピーを流用しない。
- `manga_lp`: DProで強いhook、anxiety、proof、offer patternを物語の信念変化へ翻訳し、脚本前にN1逆算を完了する。
- `banner`: high_exposure_axes と repeated_hooks から複数の心理hookを作る。同一訴求の色違いにしない。
- `short_ad`: DProの冒頭hook、尺、転換、遷移先期待値を構造として学び、keyframe/I2Vに読めるclaimを焼かない。

## Claim Safety Rejection Rules

次のような表現は `BLOCKED_CLAIM_RISK` としてrejectします。

- `DPro cost_difference proves CVR/sales`
- DProで勝っているので自社も売上が出る
- DPro高露出なのでNo.1と言える
- DPro配信継続が利益証明になる
- 競合LPの実績claimを自社の実績として使う

安全な表現は、内部資料では「DPro観測上の勝ち広告/高露出広告から逆算した仮説」、外部表現では「市場でよく見られる不安/比較軸を踏まえた提案」のように、観測と仮説の境界を残します。

## Test Checklist

- DPro unavailable時に `blocked_dpro_unavailable` になる。
- DPro観測がある場合、`n1.source=dpro_reverse_inference`、`dpro_reverse_inference`、`dpro.observed_winner_ads` が入る。
- `dpro_observed_fact` と `owned_outcome` が混ざらない。
- `DPro cost_difference proves CVR/sales` のような表現は安全ゲートでrejectする。
- manga LP / banner / short_ad / article_lp は、この戦略ゲート通過後にだけ脚本、copy、Image2、video asset制作へ進む。
