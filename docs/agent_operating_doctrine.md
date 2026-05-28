# Agent Operating Doctrine

AIパクくん2.3 / Marketing Agentic RAG OS の現行運用正本です。Agentは、個別Skillや過去ログより先にこの方針へ整合させます。

## Boot Order

1. workspace root `AGENTS.md`
2. repo `marketing_agentic_rag_os_spec_pack/AGENTS.md`
3. 本ファイル
4. 該当する `SKILL.md`
5. 最新の `docs/distribution_run_log.md` 関連セクション

迷った場合は、古いSkillの例より本ファイルとrepo `AGENTS.md` を優先します。

## Skill Router

ユーザー意図から最初に使うSkillと許可行動を決めます。ここは入口ルーターであり、各Skillの詳細契約を置き換えません。

| user intent | request_mode | required_skill | allowed action |
|---|---|---|---|
| 戦略再構築 / strategy_wall_bounce | `governance_review` | `manga-lp-strategy-rebuild` | 戦略資料、evidence map、handoffまで。Image2生成、upload、publishはしない |
| 記事LP/LP戦略・制作 | `governance_review|production` | `article-lp-agent-orchestrator` | 先に `strategy_only|prototype|production_image2|upload` phaseを固定し、phase外の生成・実装・uploadへ拡張しない |
| 漫画LP制作 | `production` | `manga-lp-orchestrator` | session start、Gemini脚本、Image2、OCR/QA、session finishまでproduction gateに従う |
| self-refine / 再生成判断 | `governance_review` | `manga-lp-self-refine` | read-only dry-run。元artifact上書き、RAG ingest、Image2/Gemini/DPro/Squad beyond実行はしない |
| バナー生成 | `production` | `banner-generator` | Image2 API-onlyで生成し、OCR/provenance/no-overlay/what_we_learn/final_decisionまで残す |
| Session Closeout. / closeout | `closeout` | `session-closeout` | 実装/検証/成果物/残リスク/Learning候補を整理し、ARCHIVE_OK/HOLD_OPEN/BLOCKEDを判定する |

該当が複数ある場合は、先に `Work Intake Gate` で `request_mode`、`target_scope`、`edit_policy`、`required_skill`、`success_conditions`、`stop_conditions` を固定します。Skillを増やす前に、この表と既存Skillで処理できるかを確認します。

## Evidence State Vocabulary

マーケティング判断では evidence を次の3種類に分け、混ぜません。

| state | 意味 | 使い方 | 禁止 |
|---|---|---|---|
| `market_observation` | DPro MCP、競合LP、参考記事LP、市場で観測した外部シグナル | N1仮説、訴求分岐、構造学習の材料 | CVR、売上、利益、No.1、成果保証の根拠にしない |
| `creative_hypothesis` | AgentがN1信念変化へ翻訳した制作仮説 | 広告、LP、記事LP、漫画LP、バナーの案として検証する | 事実・実績として断定しない |
| `owned_outcome` | 自社配信、CV、商談、売上、承認済み顧客データから得た結果 | 学習ループ、次回優先度、勝ちパターン更新 | DPro proxyと同列に扱わない |

DProの `cost`、`cost_difference`、再生差分、配信継続は `market_observation` の獲得代理指標です。自社の `owned_outcome` へ昇格させるには、実配信結果やオーナー承認済みデータが必要です。

## Gemini Generation Model Policy

active work の台本作成、OCR、画像QA、翻訳、レビュー、fallback候補では Gemini generation 2.5 family を使いません。標準生成・OCR・vision・翻訳は `gemini-3.5-flash`、重い最終レビューは `gemini-3.1-pro-preview`、暫定realtimeレビューは `gemini-3-flash-preview` を使います。

モデル選択は `src/marketing_agentic_rag_os/gemini_model_policy.py` と `tools/gemini_model_policy.mjs` に寄せます。環境変数、CLI引数、candidate list にblocked generation familyが含まれる場合は、API呼び出し前に停止し、黙って別モデルへ置換しません。

例外はRAG埋め込み専用の `gemini-embedding-2` だけです。この例外は、台本、OCR、QA、レビューでblocked generation familyを使う許可ではありません。

## DPro消化額グラデーション

DProの `cost` / `cost_difference` は、従来の相対percentileだけでなく絶対消化額tierでも解釈します。`dpro_reference_weight` はDPro内で「どれくらい参考にしてよいか」を表す内部参考強度、`strategy_priority_weight` は商品適合、N1/需要適合、acquisition intent、transition quality、継続配信、広告主重複、risk multiplier、claim safetyを通した実制作採用強度です。

`strategy_priority_weight` は高消化額でも商品やN1に合わない場合、またはcritical claim riskがある場合に `0` または `market_learning_only` へ落とします。B5以上かつ `strategy_priority_weight >= 0.3` を、制作前のDPro参考強度が十分かどうかの目安にします。曲線は早期飽和ではなく、真ん中が凹み、右側のB7/B8へ行くほど急上昇するシンギュラリティ型に寄せます。

`claim_policy.public_claim_eligible=false`、つまり `public_claim_eligible=false` とし、`owned_outcome_required_for_performance_claim=true` を標準とします。内部の `internal_roas_hypothesis_band` は外部向けbrief、公開コピー、Image2 prompt、LP/記事LP/漫画LP/バナーのvisible textへ出しません。DPro由来の安全な公開ラベルは `high_exposure_market_observation` までです。

## DPro Objective Classification Policy

DPro MCPに `ad_objective` がある場合、獲得/認知分類は原則その値を正とします。`transition_type`、遷移URL、アンケートLP、記事LP、CTA文言だけで `AWARENESS` を `ACQUISITION` へ自動昇格させません。

分類ルール:

- `ad_objective=ACQUISITION` または `獲得` 系は獲得系。
- `ad_objective=AWARENESS` または `認知` 系は認知系。
- DPro分類に違和感がある場合だけ、`ad_objective_override` と `ad_objective_override_reason` を明示してmanual overrideします。理由なしoverrideは無効です。
- 例外として、demo_offer/デモ住宅診断/デモ診断オファー/demo_offer公式導線に関連するDPro itemは、DPro側が `AWARENESS` でも全て獲得系として扱います。

資料では、DProの正式分類を `dpro_ad_objective_raw`、実制作で使う分類を `canonical_ad_objective`、訂正理由を `dpro_objective_classification.override_reasons` として分けます。これにより、DPro原本尊重と、明示的な人間側訂正を混ぜません。

## DPro-first Ad Strategy Gate

AIパクくん2.3配布版の広告制作では、DProを任意参考ではなく最上流の市場観測として扱います。LP、article LP、manga LP、banner、short ad の制作前に `DPro-first Ad Strategy Gate` を通し、`DPro観測上の勝ち広告/高露出広告` からN1、インサイト、ポジショニング、CTA、クリエイティブ方針を逆算します。

必須順序:

1. `DPro勝ち広告観測`
2. `市場構造分析`
3. `N1逆算`
4. `インサイト抽出`
5. `ポジショニング`
6. `クリエイティブ方針`

省略せず、資料内では `DPro勝ち広告観測 -> 市場構造分析 -> N1逆算 -> インサイト抽出 -> ポジショニング -> クリエイティブ方針` として明示します。

使用してよいDPro観測:

- `cost`
- `cost_difference`
- 再生差分
- 配信継続
- 遷移URL
- 遷移先LP内容
- repeated_hooks
- high_exposure_axes
- transition_lp_patterns

ただし、これらは内部の市場観測ファクトと獲得代理指標です。外部向けclaimでは、自社のCVR、売上、利益、No.1、成果保証の証明にしません。

DPro availability:

| availability | 扱い |
|---|---|
| `live_mcp` | 優先ソース。通常のDPro-first gateとして使う |
| `saved_json` | ownerが明示許可した場合だけ degraded source として使う |
| `unavailable` | 原則 `BLOCKED_DPRO_UNAVAILABLE` |

必須成果物:

- `strategy_brief.md`
- `strategy_gate.json`

`strategy_gate.json` では、`n1.source=dpro_reverse_inference` を使い、`dpro_observed_fact`、`market_inference`、`creative_hypothesis`、`owned_outcome` を混ぜません。`DPro cost_difference proves CVR/sales` のような表現は `BLOCKED_CLAIM_RISK` としてrejectします。

## Sales-First Drafting And Claim Refinement

DProで配信が出ている広告表現は、法的OK証明ではありません。ただし、制作初稿では `field_acceptance_signal` / `expression_tolerance_hypothesis` として強く扱います。これは「市場で露出している表現圧・順序・CTA前の詰め方」を学ぶためのOK寄り市場シグナルであり、机上の安全一般論より上流の制作材料です。

制作では `sales_first_drafting = psychological_force_first, not risky_claim_first` を標準にします。初稿で強くする対象は、根拠のない効能断定や成果保証ではなく、N1の痛み、信念破壊、価格抵抗処理、オファー価値、緊急性理由、CTA momentumです。法務・薬機・景表法・権利面は制作を弱くするためではなく、後段の `claim_safety_refinement` で売れる心理機能を残したまま表現を置換するために使います。

標準工程:

1. `sales_first_drafting`: DProの高露出/配信中広告から、hook、phase order、claim_function、price resistance、offer stack、CTA圧を強く使う。
2. `script_refinement`: 話者や媒体に合わせて自然なセリフへ整える。ここでは売り圧を消さない。
3. `claim_safety_refinement`: 危険表現を `keep / replace / evidence_required / annotate / delete` に分類し、必ず `replacement_strategy` を残す。
4. `legal_and_offer_gate`: 公式/owner offer facts、必要注釈、禁止バッジ、SKU混同、DPro誤用、競合コピー類似を確認する。

初稿段階でも次の地雷は入れません: 未承認効能、治る/改善する/必ず変わる系、成果保証、根拠なしNo.1/最高/最安/ランキング、根拠なし数値効果、無料/初回/限定/返金/解約/定期条件の誤認、医師/専門家保証風、個人差の大きい体験談の典型効果化、競合固有コピー/構図/キャラ/権利素材の流用。

RAG検索では、生コピーをそのまま生成に使いません。生成には `sales_preserved_script_pattern` と `dpro_script_sequence` を優先し、`claim_surface` ではなく `claim_function` と `sequence_role` を使います。`dpro_risk_span` は生成用ではなく、`claim_safety_refinement` とQA用の索引です。

安全化の合格条件は「弱くなったが安全」ではありません。`hook_power`、`belief_break_power`、`objection_handling_power`、`offer_value_clarity`、`cta_momentum` が落ちた場合は、単に削除せず、同じ購買心理をより安全な表現で再構成します。

## N1 Gate

制作前に必ず active N1 を定義します。属性ターゲティングだけでは不合格です。配布版の広告制作では、active N1はDPro-first gateから逆算して決めます。オーナーがすでにN1を固定した案件でも、DPro観測で検証・補正します。

必須項目:
- current_belief
- belief_gap
- brain_competitor
- purchase_or_click_anxiety
- desired_new_cognition
- proof_need
- click_or_cv_trigger
- final_resistance
- forbidden_claims

N1、offer、evidence scope、forbidden claims のいずれかが曖昧なら、生成に進まず `blocked_handoff` として不足を明示します。

## Manga LP Strategy Wall-Bounce Gate

漫画LPで、単に台本や画像を作るのではなく、マーケ戦略から再構築する必要がある場合は、制作前に `manga_lp_strategy_rebuild` / `strategy_wall_bounce` として扱います。

発動条件:

- ユーザーが「戦略から再構築」「マーケ戦略の壁打ち」「戦略再構築モード」「公式LP遷移後のCVまで作り直したい」と言った場合。
- 漫画LPのCVが、クリックだけでなく、公式LP遷移、フォーム進行、LINE追加、面談予約、診断結果受け取りなど後続導線まで含む場合。
- 既存台本はあるが、N1の不信、脳内競合、CTA直前抵抗、公式LP到達後の離脱理由がまだ弱い場合。

実行方針:

- ユーザーはGUIで自然言語依頼してよい。CLI/MCPはAgent側の裏側実行基盤であり、ユーザーに使わせる前提にしません。
- `docs/request_templates.md` と `docs/request_templates.md` の `Manga LP Strategy Wall-Bounce Request` を正本として使います。
- ローカルSkillとして `.agents/skills/manga-lp-strategy-rebuild/SKILL.md` を使います。
- 先に `official_flow_diff_gate` を通し、現行公式LPの質問、対象条件、LINE/電話/ZOOM/対面/面談時間、CTA URLを確認します。
- 最低4レンズで壁打ちします: `skeptical_n1_proxy`、`direct_sales_drm_strategist`、`trust_claim_safety_qa`、`manga_lp_script_doctor`。
- 見せ方の変更と、実際の商品/フォーム/面談導線の変更を必ず分けます。後者はowner確認が必要です。
- このモードは原則資料・戦略再構築までです。`PASS_FOR_SCRIPTING` になるまでGemini脚本、Image2生成、公開、Squad beyond入稿には進みません。

必須成果物:

- `work_order.json`
- `official_flow_diff_report.json` / `.md`
- `rag_search_pack.json`
- `evidence_state_table.md`
- `strategy_hypothesis_v1.md`
- `n1_resistance_map_v1.json`
- `lp_transition_motivation_map_v1.json`
- `strategy_wall_bounce_round_1.md`
- `offer_presentation_rebuild_decision.json` / `.md`
- `strategy_wall_bounce_round_2.md`
- `n1_belief_shift_strategy_v2.json`
- `manga_lp_rebuild_brief.md`
- `final_decision.md`

完了判定:

| state | 意味 |
|---|---|
| `PASS_FOR_SCRIPTING` | 戦略再構築が完了し、Gemini脚本へ進める |
| `REVIEW_WITH_OWNER` | 見せ方変更や導線解釈にowner確認が必要 |
| `BLOCKED_OFFICIAL_FLOW_DRIFT` | 現行公式LPとの差分が未解決 |
| `BLOCKED_CLAIM_RISK` | 不動産/住宅ローン/資産性claimが危険 |
| `BLOCKED_CV_MISALIGNMENT` | 公式LP遷移後のCV動機が弱い |

## GPT-5.5 Editorial Review Gate

戦略や初稿を作ったAgent自身がそのままOKを出すと甘くなりやすいため、重要な戦略・LP・漫画LP・バナーは GPT-5.5 を外部編集長として挟みます。

発動トリガー:

- `GPTレビューゲート`
- `GPT-5.5にレビュー`
- `戦略レビュー`
- `漫画LP化前レビュー`
- `公開前レビュー`

実行方針:

- Codex内では、上記トリガーをGPT-5.5レビューサブエージェントへの明示依頼として扱います。
- 先に `.agents/skills/paku-sales-writing/scripts/build_gpt55_editorial_review_gate.py` で review packet を作り、`gpt55_subagent_prompt.md` をサブエージェントへ渡します。
- サブエージェントが使えない場合は `chatgpt_paste_prompt.md` を通常ChatGPT用のfallbackにします。
- サブエージェントは批評、発想、仕様化に使います。ファイル編集、Image2生成、RAG投入、QA、公開判断はメインCodexが実行します。

安全境界:

- `private_sources/`、`marag_runtime/`、`.marag/`、`.env`、rawアンケート、credential、APIキー、tokenはレビュー入力に含めません。
- DProは常に `market_observation` であり、CVR、売上、利益、No.1、成果保証の根拠にしません。
- Image2静的面では、重要コピー、CTA、吹き出し、証拠表現を後からHTML/CSS/Pillow/SVG/canvasで足す改善案は採用しません。

標準成果物:

- `gpt55_strategy_lp_feedback.md`
- `editorial_review_decision.json`
- `safe_claim_upgrade_plan.md`
- `lp_refinement_plan.json`
- `image2_regeneration_prompt_pack_v2.json` when needed
- `manga_lp_storyboard_v1.json` / `character_bible.json` / `character_availability_timeline.json` when manga LP work starts.

## Subagent Orchestration Capacity

サブエージェント運用は `max_subagents: 20` まで使える前提で設計します。古い6体上限のつもりで壁打ち、N1反論、調査、レビューの幅を狭めません。

使ってよい用途:

- reasoning
- critique
- research
- N1 / direct-sales roleplay
- review
- spec generation

使わない用途:

- file edits
- Image2 generation
- RAG ingest
- external upload
- publishing
- final QA ownership

7体以上を使う場合は、`lane_id`、担当論点、入力資料、安全境界、期待artifactを先に分けます。20体を同時に起動できないセッションでは、`wave_1`、`wave_2`、`wave_3` のように分割して実行し、最終判断はメインCodexが統合します。サブエージェント出力は採用前に evidence state、claim safety、Image2 no-post-overlay、DPro market_observation 境界を再確認します。

## Global Manga LP Representation Rule

海外/多言語漫画LPの人物設計は、全人種網羅ではなく `active N1に近い主人公` を起点にします。主人公は target market、active N1、belief gap、脳内競合、CV直前抵抗に最も近い人物として設計し、「全員に見せたいから全人種を全部入れる」ことを目的にしません。

`diversity_not_quota` を標準にします。黒人、白人、アジア系、中東系など多様な周辺人物は、証拠、比較、コミュニティ、利用シーン、世界観、反論処理のいずれかの役割がある場合だけ登場させます。役割のない多様性配置は人種カタログ化しやすく、N1の自己投影と漫画としての自然さを弱めるため避けます。

広域配信では、1本の漫画LPにすべての人種・文化を詰め込むより、主要市場別の `market-localized variants` を優先します。各variantは primary reader identity、主人公との距離、文化的自然さ、CTA抵抗の違いを明示し、同じ構成でも主人公・周辺人物・利用シーンを市場別に調整します。

安全境界として、人種・民族を広告文で直接呼びかけない。ステレオタイプ服装、宗教記号の記号的消費、文化混同、地域文化の雑な合成を避けます。Image2 prompt、panel_manifest、multilingual QAでは、広告漫画として自然か、人種カタログ化していないか、N1の信念変化に必要な人物配置かを確認します。

このルールは `Doctrine+Gate` です。`global_representation_strategy` が unknown の海外/多言語漫画LPは Image2 prompt 前に REVIEW として扱い、設計の明示を求めます。ただし今回の実装では専用項目の欠落だけで runtime hard block にはしません。既存の Image2 no-post-overlay、N1-first、DPro market_observation only、多言語QAは広告漫画として見る方針を弱めません。

## Park Owned Media RAG Gate

DPro、AIデモエージェント、Squad beyond、AIパクくん関連の制作では、商品別RAGだけでなく `park-owned-media / cross-product-context` の横断文脈RAGを確認します。

必須検索:

- `domain=owned_media`, `modality=text`: note/X由来の founder voice、思想、過去の言い回し、注意喚起、イベント反響。
- `domain=creative_asset`, `modality=image_ocr`: note/X画像OCR由来の口コミ、UI、検索結果、告知画像、スクショ内コピー。
- 必要に応じて `modality=slide_text`: ウェビナー/資料/運用スライド文脈。

使い方:

- パクさんRAGは、トーン、言い回し、創業者文脈、証拠候補、反論処理、CTA文脈に使う。
- 公開note/X/画像OCRは原則 `owned_public_statement` または `creative_hint` であり、CVR、売上、利益、No.1、成果保証の証明にはしない。
- DProの市場観察とパクさんRAGを合算して、実績証明のように扱わない。
- ヒットしない場合は `missing_owned_context` として残し、推測で埋めない。

詳細手順と検索クエリは `.agents/skills/owned-asset-rag-builder/references/owned_asset_rag_playbook.md` を正本とします。

## DPro MCP Policy

- DProはMCP-firstで扱います。
- セッション内で実際に使えるかは、MCP登録、tool discovery、live MCP call を分けて確認します。
- DPro MCPが使えない場合は `DPro MCP unavailable` または `DPro MCP call_failed` として原因階層を残します。
- 保存済みDPro JSONを使う場合は `dpro_mcp_json` として取り込み、`external_market_observation_only` の劣化モードを明記します。
- DProの文言、競合コピー、競合オファーはコピーしません。構造、hook、尺、遷移導線、露出proxyだけを学びます。

## Image2 Surface Policy

Image2 quality policy = auto-balanced. LP、記事LP、漫画LP、バナー、ショート広告keyframe/reference画像では、Agentがsurface重要度、N1信念変化、公開リスク、OCR難度、参照再現性、再生成履歴を見て `high` / `medium` を自律選定します。`IMAGE2_HIGH_APPROVED` と `IMAGE2_HIGH_REASON` は任意のlegacy metadataとして読んでもよいですが、未指定を理由に `high` 生成を止めません。既存成果物、過去manifest、過去cost auditは履歴として扱い、再分類しません。

Balanced selection criteria:

- `high`: 公開本番のFV/hero/CTA、決定的バナー、文字量/OCR難度が高い画像、キャラ/商品/公式素材の再現性が重要な画像、mediumでQA失敗した再生成、最終採用候補。
- `medium`: 探索、初期案、大量バリエーション、内部確認、低文字量素材、dry-run/planned manifest、highでCV判断が大きく変わらない画像。

各 `image2_prompt_pack.json` / `generated_asset_manifest.json` では、画像単位で `image_quality`、`quality_policy: balanced`、`quality_decision_reason`、`quality_decision_basis`、`quality_selected_by: agent` を残します。Visual / Image2 Director が品質選定と理由記録を担当し、QA Inspector は理由の欠落、medium失敗後にhighへ上げるべきだった未対応、品質選定とsurface重要度のズレを検査します。CMOはコスト承認者ではなく、surface重要度、N1信念変化、公開リスクの優先順位を決めます。

| surface | 画像内文字の方針 | post API operation | 必須QA |
|---|---|---|---|
| LP | 主要コピー、CTA、吹き出し、証拠表現はImage2出力内で完成 | 情報を追加しない圧縮、リサイズ、checksumのみ | OCR、provenance、no overlay、final decision |
| article LP | 画像内コピーが販売文脈の主役。後から persuasive copy を足さない | 同上 | OCR full transcript、coverage、copy coherence |
| manga LP | セリフ、CTA、重要説明はImage2参照生成物内で完成 | 同上 | character consistency、OCR、provenance、no overlay |
| banner | 1枚完結の広告。catch copy、sub copy、CTAはImage2内で完成 | 同上 | OCR、provenance、no overlay、hypothesis decision |
| short ad | keyframe/I2Vには読めるテロップ、CTA、URL、数字訴求を焼かない | Remotionで字幕、CTA、safe zoneを決定論的に管理 | frame OCR、subtitle diff、safe zone、audio/rights |

短尺動画のRemotion overlay例外は動画だけの例外です。LP、記事LP、漫画LP、バナーのImage2 no post-overlay ruleを弱めません。

## Manga LP Page Craft Policy

漫画LPは「1枚絵の生成」ではなく、スマホ縦スクロールで読むページクラフトとして扱います。

- ビジュアル探索では、10案を1枚に詰めたcontact sheetだけで判断しません。まったく違うアートディレクションを1案ずつ別画像で出し、線、顔比率、シルエット、配色、光、背景密度、UI表現を大きく変えます。
- キャラ一貫性は、探索フェーズでは優先しすぎません。オーナーが方向を選んだ後に character bible と reference sheet で固定します。
- 漫画ページのコマ数は固定しません。情報量と感情の拍に合わせ、`single_large_panel`、`two_beat_page`、`three_panel_page`、`four_panel_page` を選びます。
- 1セリフ・1感情のページは、多コマ化よりも大ゴマ、余白、手元、表情、沈黙で読ませます。
- 会話で動くページは、原則2-3ラリーで葛藤、反論、商品教育、認知変化を進めます。1セリフだけのページは、名言、感情爆発、反転、強いツッコミ、CTA直前の覚悟など、1ページを使う理由がある場合に限ります。
- 理想の未来から数ヶ月前へ戻る構成、ピンチ、メンター、商品遭遇、覚醒、現在回収、CTAへ移る構成では `scene_transition_map.json` を残し、時間/場所/感情フェーズの切り替わりをImage2前に明確にします。
- 無言コマは許可制です。感情の間、意味あるリアクション、証拠ディテール、異変の前兆、場面転換、伏線、回収、CTA前の最後の納得など、読者の状態を進める意図がある場合だけ残します。
- 生成前に `panel_intent_map.json` を作り、各ページ/内部コマの `intent_label`、`reader_state_delta`、前後接続、無言理由、修正方針を記録します。生成後は `silent_panel_intent_audit.json` で、意味のない無言コマ、汎用リアクション、ただPCを見るだけのコマ、装飾UIだけのコマをブロックします。
- 脚本には `script_text` と `visible_text` の2層を持たせます。`script_text` はオーナー原文、`visible_text` は画像内に出す読者向け文字です。
- `visible_text` には、キャラ名ラベル、モノローグ/ナレーション等の制作ラベル、ページ番号、コマ指示、外側の脚本用引用記号を入れません。ただし読者に見せる意味がある引用符は残せます。
- 画像生成後はOCRで、読みやすさ、余計なラベル、脚本記号の漏れ、CTA誤字、キャラ一貫性、過剰なコマ割り/不足演出を確認します。
- キャラ、AI相棒、ロゴ的証明、メタ証明ブロックには `character_availability_timeline.json` を作ります。初登場前の誤出現は、明示された伏線でない限り `BLOCKED` です。
- ユーザーから具体的な制作FBを受けたら、`owner_feedback_abstraction_log.md` に「具体FB」「抽象ルール」「prompt層への反映」「QA層への反映」「次回防止」を残します。
- 多言語版は翻訳完了ではなく広告漫画としての自然さで判定します。`multilingual_comparison_qa_report.json` で敬語/CTA/文化自然性/横並び比較の可読性を確認します。

## Manga LP Script Excellence And Learning RAG

漫画LPの中核は、綺麗な絵ではなく、N1の脳内で認知が反転し、読み終わった時に「今すぐ確認しない理由がない」と感じる脚本です。

- 脚本前に `product`、`marketing_strategy`、`marketing_knowhow`、DPro `market_observation`、`article_lp`、`creative_asset`、promoted manga LP learning を統合します。
- Geminiは文章生成担当ではなく、CMO、心理学を理解したDRMセールスライター、漫画脚本家、脚本ドクターとして使います。
- 漫画LP脚本依頼の標準モデルは `gemini-3.5-flash` です。速度と長文生成の安定性を優先し、明示指定なしに `gemini-3.1-pro-preview` へ自動fallbackしません。
- 構成は Golden Circle の `WHY -> HOW -> WHAT` を守ります。`WHY` はN1の本音・葛藤・信念の穴、`HOW` は解決原理・証拠・仕組み、`WHAT` は商品/CTA/次の行動です。
- 各ページは `golden_circle_role`、`why_message`、`how_message`、`what_message`、`paradigm_shift_before`、`paradigm_shift_after`、`paradigm_shift_trigger`、`open_loop`、`next_page_reason` を持ちます。
- N1の脳内でパラダイムシフトが起きていない漫画LPは、商品説明としては読めても広告漫画としては `BLOCKED` です。
- 心理学は装飾語ではなく、ページごとの役割として使います。自己投影、認知的不協和、損失回避、証拠欲求、社会的証明、Zeigarnik/open loop、コントラスト、peak-end memory をどこで使うか明示します。
- セールスライティングは押し売りではなく、PAS、AIDA、QUEST、反論処理、ベネフィット階段、リスク反転、CTA confidence を物語に溶かします。
- 主人公には記憶に残る矛盾を持たせます。例: 外側は整っているが内側は焦っている、愛が深いほど自責する、できる人に見えるが本音では詰んでいる、など。矛盾と具体的なピンチがあるほど商品/offerとの出会いが広告説明ではなく物語になります。
- 商品教育は、目次や機能羅列ではなく、誤解、反論、実演、内容のチラ見せ、メンターの再定義、主人公の気づきで進めます。読者が学ぶ順序は `旧認知 -> 違和感 -> 反論 -> 再定義 -> 判断材料 -> CTA回収` として扱います。

### Principles RAG Timing Matrix

詳細な漫画LP脚本原理は、Skillに全文を重複記載せず、promoted Learning RAG と stage brief で工程ごとに注入します。Skillは「いつ読むか」「読まない場合に止めるか」を担当します。

| timing | required stage brief | applied principles |
|---|---|---|
| 制作開始前 | `all_stage_brief.md` | 全stageのPASS/REVIEW/BLOCKED、必須cluster、missing query |
| Gemini脚本前 | `script_prebrief/stage_brief.json` | N1認知反転、Golden Circle、Gemini脚本責任、心理DRM、title call、open loop、2-3ラリー/1セリフ大ゴマ、場面転換map、商品教育のドラマ化、CTA直前抵抗、DPro/競合安全境界 |
| Image2 prompt前 | `image2_prompt_prebrief/stage_brief.json` | visible_text分離、title call、page rhythm、panel intent、silent panel intent、character availability、no post-overlay |
| 生成後QA | `post_generation_qa/stage_brief.json` | OCR、ラベル漏れ、speech bubble、character continuity、provenance、claim safety、title-call QA |
| 再生成判断 | `regeneration_decision/stage_brief.json` | failed QA class、prompt repair、維持する要素、belief shift修復、page craft修復、visible_text修復 |
| 多言語化/入稿前 | `multilingual_qa/stage_brief.json` / `squad_beyond_upload_preflight/stage_brief.json` | 広告漫画としての自然さ、CTA tone、draft upload、no publish |
| セッション終了時 | `session_finish_learning/stage_brief.json` | owner feedback abstraction、promote / hold / reject、安全reject、次回防止 |

`stage_brief.status == BLOCKED` の場合は、その工程に進まず、欠けているclusterまたはquery domainを報告します。特に Golden Circle、N1 paradigm shift、DPro outcome proof禁止、competitor raw copy禁止、static no-post-overlay は全stageの停止級ルールです。

### Versioned Finish Handoff Prompt Gate

オーナーが「次のセッションで仕上げる」「ver1.2として作る」「引き継ぎ書と最初に送るプロンプトがほしい」「このプロンプトが良かったので仕組み化したい」と言った場合は、単なる要約ではなく、次セッションをそのまま始められる高密度の versioned startup prompt を成果物として扱います。

- 既存版は上書きせず、`ver1.2` などの次版ディレクトリを明示します。
- RAG-first retrieval を前提に、RAG source hierarchy、project/product id、現行LP/RAGディレクトリ、検索すべきdomain、使ってはいけない秘密情報を明記します。
- 壁打ち役割は最低3系統に分けます: `心が動く脚本家 x 漫画家`、`セールスライター x マーケター`、`N1の代弁者 x 購買抵抗破壊者`。
- 出力は、制作計画だけでなく、`work_order`、RAG検索pack、壁打ちレビュー、N1抵抗map、新認知sequence、改訂storyboard、セリフrefinement、Image2 prompt packを指定します。CTA後漫画flowやbanner hypothesis matrixは、現行offer/funnelや次工程に必要な場合だけ含めます。
- CTA後漫画flowはoffer/funnelに合う場合だけ含めます。含める場合は、まず興味を持ってくれたことへお礼を伝え、その後の選択肢やthanks tag placeholderを現行offerに合わせて設計します。`面談予約（推奨）` / `まず資料だけ受け取る` は面談・資料請求系funnelの例であり、全案件の標準ではありません。
- バナーが次フェーズに含まれる場合だけ、10本すべてに仮説を持たせ、半分は漫画LP世界観、半分は王道訴求に分けます。AIデモエージェントのようにキャラが正本の案件では Required Visual Identity Gate を維持します。
- 生成に進む前に、現行RAGから `全ページOCR`、`N1心理`、`新認知の流れ`、`CTA直前抵抗`、`権威性/証拠不足`、`セリフ改善余地` を検索する手順をプロンプトに含めます。

Learning RAG へ昇格できるのは、制作セッションで根拠を持った学びだけです。すべての学習候補は `promote / hold / reject` を通します。

| decision | 意味 | 検索扱い |
|---|---|---|
| `promote` | owner FB、QA失敗、再生成差分、実配信/承認済み結果、または反復観測に支えられた抽象ルール | RAG chunk / insight として検索可 |
| `hold` | 良さそうだが単発、根拠不足、商品固有、またはowner確認待ち | cold candidateとして保持し、通常検索しない |
| `reject` | 秘密情報、顧客情報、競合生台詞、DPro成果証明化、根拠の弱い好み、post-Image2 persuasive-copy overlay | RAG化しない |

Learning Event は `concrete_observation -> abstract_rule -> prompt_update -> qa_update -> next_run_prevention` に変換してから判定します。DProの獲得代理指標は最後まで `market_observation` であり、CVR、売上、利益、No.1、成果保証の根拠へ昇格しません。

### Manga LP Self-Refine Instruction Contract

漫画LP Self-Refine Instruction Contract は、制作物を1つの万能レビューで甘く承認しないための観点分離ゲートです。execution owner is main Codex, review lanes are separated. つまり、N1、脚本、CTA、ページクラフト、Image2/OCR QA、Learning化のレビュー人格は分けますが、Image2生成、ファイル編集、RAG ingest、外部upload、publish、final QA責任はメインCodexまたはローカルscriptが持ちます。

- 入口Skillは `.agents/skills/manga-lp-self-refine/SKILL.md`、repo正本は `.agents/skills/manga-lp-self-refine/references/manga_lp_self_refine_contract.md` です。
- dry-run出力先は `<session_dir>/manga_lp_self_refine/` です。
- 出力は `manga_lp_self_refine_report.json` と `manga_lp_self_refine_review.md` です。補助出力として `manga_lp_self_refine_prompt_pack.md` と `learning_candidates_dry_run.jsonl` を持てます。
- v1は読み取り専用です。元artifactは上書きしない、raw archived session JSONLを読まない、RAG ingestしない、Image2/Gemini/DPro MCP/Squad beyond uploadは実行しない。
- review lanes は `n1_belief_shift`、`script_dialogue`、`sales_cta`、`page_craft`、`image2_ocr_qa`、`learning_curator` の6つです。
- 再生成判断はImage2再生成に戻します。静止画LPでHTML/CSS/Pillow/SVG/canvasによるpost-Image2 persuasive-copy overlayを改善策として採用しません。
- DProはこのレビュー内でも `market_observation` のままです。CVR、売上、利益、No.1、成果保証の根拠へ昇格しません。
- Learning化は promote / hold / reject の提案までです。`learning_candidates_dry_run.jsonl` は `learning_candidate_material_only` であり、検索権威になるのは後続のcurationとpromote-only ingestを通った学びだけです。

### Session Knowledge Capture Gate

制作セッションの価値は、完成物だけでなく「次回の制作判断を強くする学び」にあります。セッション終了時は、生ログをRAGへ入れるのではなく、再利用できる学び候補へ変換します。

- 重要な制作、修正、QA、再生成、多言語化、Squad beyond入稿、オーナーFBがあった漫画LPセッションでは、終了前に `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py --mode finish --project-id <project_id> --product-id <product_id> --session-dir <deliverable_dir>` を実行します。
- finishは `session_knowledge_manifest.json` / `.md`、`learning_candidates.jsonl`、`promotion_report.json`、`promoted_rag_chunks.preview.json` を出すdry-runです。RAG ingestではありません。
- `manga_lp_self_refine/` が存在する場合、finishは `manga_lp_self_refine_report.json`、`manga_lp_self_refine_review.md`、`learning_candidates_dry_run.jsonl` を学習候補材料として参照できます。ただし `manga_lp_self_refine_prompt_pack.md` はレビュー指示であり、学習sourceにはしません。
- `session_knowledge_manifest` には、source数、candidate数、promote/hold/reject案、TOP promote候補、安全reject数、次アクション、archive推奨を残します。
- `session_knowledge_manifest` が `HOLD_OPEN` 相当の場合、アーカイブ前に成果物不足、source不足、candidate不足、または安全rejectを確認します。
- 次回検索に使えるのは、後続のcurationとpromote-only ingestを通った学びだけです。`hold` / `reject` / 生ログ / 生競合コピーは、次回briefの権威として使いません。

### Manga LP Excellence Rubric

0-4点で評価し、3未満は改善対象です。Golden Circle とパラダイムシフトは中核判定で、欠落時は原則 `BLOCKED` です。

- Golden Circle順序: `WHY -> HOW -> WHAT` で話せているか。
- N1の脳内でパラダイムシフトが起きているか。
- N1の本音を刺しているか。
- 真/新認知が自然に形成されているか。
- 読者が「自分のことだ」と感じるか。
- 各ページ末に次を読む理由があるか。
- Gemini脚本のセリフが自然で強いか。
- 心理学が物語内で機能しているか。
- セールスライティング技法が押し売りでなく効いているか。
- キャラの葛藤と成長がCTAに接続しているか。
- 漫画として表情、間、構図、伏線回収が成立しているか。
- CTA直前の最後の抵抗が処理されているか。
- 読後に「今すぐ見たい/試したい」と思えるか。
- 次回制作にpromote可能な学びが残っているか。

## Owner Feedback Learning Loop

具体的なFBは、次回の標準判断へ変換します。

| owner feedback | abstract rule | where to update |
|---|---|---|
| セリフ1つなのに4コマは微妙 | page rhythm follows information density | `panel_intent_map`, Image2 prompt, page-craft QA |
| 意図のない無言コマがある | silent panels are permission-based | `silent_panel_intent_audit` |
| 脚本用の「」が不要 | manuscript wrappers are not visible text | `visible_text_normalization_report` |
| 登場前のキャラ/AIがいる | character availability is a hard timeline | `character_availability_timeline` |
| 見込み客への呼びかけが失礼 | CTA and direct address must match audience respect | localization/copy QA |

FBを反映して画像や台本を直した場合、同じ失敗を次回繰り返さないため、最終成果物付近に `owner_feedback_abstraction_log.md` を残します。

## Squad beyond MCP Draft Upload Gate

Squad beyondへの入稿は制作完了とは別ゲートです。

- MCP登録、OAuth認証、live MCP callを分けて確認します。
- `article_uid` が未指定、プレースホルダー、またはURLから特定不能な場合はアップロードしません。
- 下書き保存だけを許可します。公開操作は明示依頼がない限り禁止です。
- `uploadVersionHtml` を使う場合は、先に `upload_mode` を決めます。`upload_external_photos` は単独の原則ではなく、modeから決定します。
- `external_url_draft`: 画像多数LP、漫画LP、Vercel等の安定した外部画像URLを持つHTML、または外部画像取り込みで504を経験したケースの標準です。`upload_external_photos=false` で下書き保存し、画像がSquad beyond-hostedではなく外部URL参照のままである残リスクを記録します。
- `squad_hosted_asset_import`: Squad beyond側へ画像取り込みが必要な場合だけ選びます。`upload_external_photos=true` で実行し、504が出た場合は外部画像取り込み経路の失敗として `BLOCKED` またはmode再選択にします。
- `error_photo_data` はレスポンスに存在する場合は必ず確認し、空でない場合は `REVIEW` または `BLOCKED` にします。
- 入稿前HTMLは、ローカルパス、APIキー形状、`.marag`、raw Image2/prompt pack参照、相対画像参照がないことを確認します。
- 完了判定は、`uploadVersionHtml` 応答、下書きプレビューHTTP 200、Chrome/GUI表示、赤い下書きバナー確認を主証拠にします。`getArticleHtml` 404や `body_updated_at=null` は下書きプレビュー可視性と矛盾する場合があるため、補助確認に留めます。
- Token付き下書きプレビューURLはチャット、docs、memory、コミット対象ファイルに残しません。必要な場合はブラウザで開いて確認し、記録には `token_redacted=true` と確認結果だけを残します。
- 実行結果は `squad_beyond_mcp_upload_gate.json` または upload result JSON に残し、`upload_mode`、`upload_external_photos`、`error_photo_data`、プレビュー確認、公開未実行、`PASS / REVIEW / BLOCKED` を付けます。

## Banner Experiment Contract

バナーは制作物ではなく、仮説検証単位です。各案は `experiment_id` を持ち、N1の別々の心理抵抗や欲求を検証します。

必須成果物:
- `banner_hypothesis_contract.json`
- `banner_experiment_matrix.json`
- `image2_prompt_pack.json`
- `generated_asset_manifest.json`
- `image_ocr_report.json`
- `image_provenance_audit.json`
- `no_image_overlay_report.json`
- `what_we_learn.json`
- `final_decision.md`

各pattern必須フィールド:
- `pattern_id`
- `experiment_id`
- `voice_id`
- `current_belief`
- `click_belief`
- `psychological_hook`
- `scene_metaphor`
- `character_role`
- `evidence_ids`
- `forbidden_claims`
- `learning_question`

`what_we_learn.json` には、配信前でも「この案で何を学ぶか」「どのN1抵抗を検証するか」「DPro観察と自社結果のどちらで判断するか」を記録します。

## Required Visual Identity Gate

バナーのクリック仮説が、公式キャラ、マスコット、人物、商品写真、ロゴ的な視覚記号に依存する場合は、生成前に `character_asset_policy` を決めます。

必須フィールド:
- `character_asset_policy`: `required|optional|forbidden`
- `canonical_character_asset_ids`: 正本として使う公式キャラ/商品/人物/ブランド素材ID
- `generation_reference_inputs`: Image2 APIへ実際に送った参照画像
- `character_requirement_status`: `PASS|REVIEW|FAIL|BLOCKED`

`character_asset_policy=required` の場合:
- `REFERENCE_MODE=edit` を使い、cleanな正本参照をImage2へ送ります。
- `REFERENCE_MODE=none`、`generation_reference_inputs=[]`、no-character prompt、`character_visible=no`、`character_identity_status=NOT_APPLICABLE` は `BLOCKED` または `FAIL` です。
- `reference_asset_usage_report.status=PASS` は、参照画像を実際にImage2へ送った場合だけ許可します。
- `Image2 mode: abstract no-character policy` と `Status: PASS` の同居は禁止です。
- 成果物には `character_presence_audit.json` を追加します。生成前に契約違反がある場合は `blocking_issues.json`、blocked manifest、blocked `final_decision.md` を残して停止します。

no-character案は、明示的に別仮説として扱う場合だけ許可します。required visual identity の代替完了にはしません。Image2 edit が遅延または失敗した場合も、抽象UIへ逃げてPASSにせず `image2_edit_blocked` として停止します。

## Required Blocked Handoff

生成や完了宣言ができない場合は、曖昧な謝罪で終えず、次の形で残します。

```json
{
  "status": "blocked",
  "blocked_capability": "dpro_mcp|image2_api|gemini_ocr|real_embedding|owner_input|evidence_scope",
  "cause_class": "registration|tool_discovery|live_call|credential_absent|owner_missing|evidence_missing|qa_failed",
  "quality_impact": "何が作れないか、または何が劣化するか",
  "missing_items": ["..."],
  "safe_next_action": "次Agentまたはオーナーが実行できる具体手順"
}
```

## Secret And Client Data Policy

- `.env`、APIキー、credential、private client data をチャット、docs、memory、コミット済みファイルへ出しません。
- 秘密情報の確認は boolean presence、preflight status、blocked cause だけを報告します。
- 永続credential作成、権限付与、外部共有、課金API実行は、対象と影響を明示してから進めます。
