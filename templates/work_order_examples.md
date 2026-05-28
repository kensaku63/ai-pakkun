# Work Order Examples

配布先で最初に迷わないための架空例です。実案件名、顧客名、実URL、実績値は入れず、自分の案件に置き換えて使ってください。

## LP

```yaml
request_mode: production
target_scope: repo
edit_policy: implement
project_id: demo-wellness-lp
product_id: demo-habit-coaching
target_output: lp
phase: production
offer:
  name: Demo Habit Coaching
  primary_cv: 無料診断申し込み
  cta_label: 今日の復帰プランを見る
  post_click_flow: 診断フォームで悩みを選ぶ
source_inputs:
  product_materials:
    - tests/fixtures/product.md
  official_lp_url: https://example.com/demo-lp
  reference_lp_or_article_urls: []
  dpro_observation_source: missing
active_n1:
  current_belief: 続かないのは自分の意志が弱いからだと思っている。
  belief_gap: 失敗後に戻る設計がないから続かない、という視点がない。
  brain_competitor: 気合いで再開する、別のアプリを探す、諦める。
  purchase_or_click_anxiety: また続かなかったら無駄になる。
  desired_new_cognition: 続ける力ではなく、戻れる仕組みを作ればいい。
  proof_need: 仕組み、利用シーン、失敗後の復帰例。
  click_or_cv_trigger: 今日失敗しても戻れる方法を知りたい。
  final_resistance: 自分にも本当に続けられるのか。
evidence_scope:
  product_rag: required
  dpro_mcp: market_observation_only
  reference_lp_rag: recommended
  owned_asset_rag: recommended
forbidden_claims:
  - 絶対に続く
  - 医学的効果の断定
success_conditions:
  - N1の信念変化が1文で説明できる
  - CTAが不自然に強くならない
```

## Manga LP

```yaml
request_mode: production
target_scope: repo
edit_policy: implement
project_id: demo-manga-lp
product_id: demo-consultation-offer
target_output: manga_lp
phase: production
offer:
  name: Demo Consultation Offer
  primary_cv: 相談予約
  cta_label: 選択肢を整理する
  post_click_flow: 公式LPで相談内容を確認して予約する
source_inputs:
  product_materials:
    - tests/fixtures/product.md
  official_lp_url: https://example.com/demo-consultation
  reference_lp_or_article_urls:
    - https://example.com/demo-reference-article
  dpro_observation_source: missing
active_n1:
  current_belief: 無料相談は売り込みの入口だと思っている。
  belief_gap: 相談前に自分の状況を整理できる価値を知らない。
  brain_competitor: 口コミ検索を続ける、資料請求だけで止める。
  purchase_or_click_anxiety: 申し込むと断りづらくなりそう。
  desired_new_cognition: 相談は購入前提ではなく、判断材料を増やす場。
  proof_need: 相談内容、所要時間、売り込みではない境界。
  click_or_cv_trigger: まず自分の選択肢を整理したい。
  final_resistance: 個人情報を入れるのが怖い。
evidence_scope:
  product_rag: required
  dpro_mcp: market_observation_only
  reference_lp_rag: required
  owned_asset_rag: recommended
stop_conditions:
  - official_flow_unknown
  - unsupported_claim_required
  - image2_text_policy_conflict
success_conditions:
  - 2-3往復のセリフで抵抗が自然にほどける
  - CTAが物語の結論として成立する
```

## Banner

```yaml
request_mode: production
target_scope: repo
edit_policy: implement
project_id: demo-banner
product_id: demo-diagnosis-offer
target_output: banner
phase: production
offer:
  name: Demo Diagnosis Offer
  primary_cv: 診断開始
  cta_label: 自分の基準を見る
  post_click_flow: 公式LPで診断項目を確認する
source_inputs:
  product_materials:
    - tests/fixtures/product.md
  official_lp_url: https://example.com/demo-diagnosis
  dpro_observation_source: missing
banner_slots:
  media_format: square_1x1
  pattern_count_n: 4
  desired_click_belief: 申し込み前提ではなく、自分に合う基準を確認できる。
  cta_intent: 低圧に診断へ進む
active_n1:
  current_belief: 比較しても違いがわからない。
  belief_gap: 自分の条件から逆算すれば、見るべき基準が絞れる。
  brain_competitor: 比較サイト、口コミ、後回し。
  purchase_or_click_anxiety: クリック先で営業されそう。
  desired_new_cognition: まず自分に合う基準だけ確認すればいい。
  proof_need: 診断の流れ、得られる結果、低圧な導線。
  click_or_cv_trigger: 自分に関係ある選び方だけ知りたい。
  final_resistance: まだ申し込みたいほどではない。
evidence_scope:
  product_rag: required
  dpro_mcp: market_observation_only
  owned_asset_rag: recommended
success_conditions:
  - 4案それぞれの本能フックが分かれる
  - 同じ見た目、同じ訴求に収束しない
  - 画像内文字はImage2生成時に入れる
```

## N1未確定で止める例

```yaml
request_mode: production
target_scope: repo
edit_policy: implement
project_id: demo-unknown-n1
product_id: demo-offer
target_output: lp
phase: strategy
offer:
  name: Demo Offer
  primary_cv: 未確定
source_inputs:
  product_materials: []
  dpro_observation_source: missing
active_n1:
  current_belief: ""
  belief_gap: ""
  brain_competitor: ""
  purchase_or_click_anxiety: ""
  desired_new_cognition: ""
  proof_need: ""
  click_or_cv_trigger: ""
  final_resistance: ""
stop_conditions:
  - missing_n1
  - missing_offer
  - missing_evidence_scope
expected_route:
  skill: n1-insight-strategy-refiner
  result: blocked_handoff
```

## DPro-first Strategy Gate Demo

```yaml
observed_winner_ads:
  - observation: 診断前の不安を短時間で減らす訴求が多い
    evidence_state: market_observation
  - observation: 価格や成果保証より、判断基準の明確化が先に出ている
    evidence_state: market_observation
high_exposure_axes:
  - low_pressure_diagnosis
  - self_relevance_check
  - time_to_clarity
inferred_active_n1:
  current_belief: 比較しても自分に関係ある基準がわからない。
  belief_gap: 申し込み前に、自分の条件で見るべき基準を整理できると知らない。
  final_resistance: 診断後に強い営業をされそう。
forbidden_claims:
  - DProで売れているから成果が出る
  - CVRが高いと断定する
decision:
  status: BLOCKED_UNTIL_PRODUCT_AND_OFFICIAL_FLOW_EVIDENCE
  next_action: 商品RAGと公式LP導線を確認して、market_observationをcreative_hypothesisへ落とす
```

## BLOCKED返信例

```md
Status: BLOCKED
Blocked Reason: missing_n1 / missing_offer
Missing Inputs:
- active_n1.current_belief
- offer.primary_cv
- official_lp_url
Owner Action:
- 商品資料または公式LPを1つください
- 誰に何をしてほしいLPなのか、primary_cvを1つ選んでください
Resume Prompt:
不足情報を追加しました。同じtarget_outputで、productionではなくstrategy phaseから再開してください。
```
