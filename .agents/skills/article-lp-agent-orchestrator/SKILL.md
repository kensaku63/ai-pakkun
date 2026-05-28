---
name: article-lp-agent-orchestrator
description: CMO統括で記事LP/LP制作を分業するAgent Orchestration Skill。N1選定、コンセプト仮説、新認知設計、参考記事LP RAG、自社素材RAG、DPro市場RAGをgateにし、CMO/RAG Strategist/N1 Concept Strategist/Reference Analyst/Market Strategist/Article Architect/Sales Writer/Visual Director/HTML CSS Implementer/QA Inspectorの役割・handoff・停止条件を使って制作する時に使う。
---

# article-lp-agent-orchestrator

## 関連資産

- このSkill固有:
  - references: `.agents/skills/article-lp-agent-orchestrator/references/` (qa_gates.md, agents/, handoff_contracts/)
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`, `knowledge/workflows/article_lp_or_lp.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/work_order_examples.md`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`, `docs/distribution_run_log.md`

記事LP/LP制作を、CMOが統括し専門Agentへ委譲するためのSkill。公開MCPツールは増やさず、既存6ツールと既存RAG Skillを組み合わせて、N1に届けるべき新認知を参考記事LPに近い構造・テンポ・強調・画像比率へ翻訳する。

記事LPは「記事」ではない。**画像の中に文字の入ったパーツをメインに活用して強調し、テキスト情報と画像情報を駆使して、N1の脳内に新認知を形成し、CVを最大化するブリッジLP**として扱う。

記事LP/LPは商品説明ではない。**N1が「これを信じたら買わない理由がなくなる」コンセプトを証明し、新認知を届けるための媒体**として扱う。記事LPではとくに、画像内文字パーツを主役にし、短いHTML本文はその前後を繋ぐ役割に置く。

## Image2 Quality Policy

Image2 quality policy = auto-balanced. 画像slotごとに `high` / `medium` を自律選定する。`high` は公開本番のFV/hero/CTA、記事LPの信念転換を担う主要画像、文字量/OCR難度が高い画像、キャラ/商品/公式素材の再現性が重要な画像、medium QA失敗後の再生成、最終採用候補に使う。`medium` は探索、初期案、大量バリエーション、内部確認、低文字量画像、dry-run/planned manifest、highでCV判断が大きく変わらない画像に使う。`IMAGE2_HIGH_APPROVED` / `IMAGE2_HIGH_REASON` は任意のlegacy metadataであり、未指定を理由にhigh生成を止めない。manifest/prompt packには `image_quality`、`quality_policy: balanced`、`quality_decision_reason`、`quality_decision_basis`、`quality_selected_by: agent` を残す。

## DPro Objective Classification Policy

- DPro正式分類は `dpro_ad_objective_raw` として保存し、実制作で使う分類は `canonical_ad_objective` として分ける。
- 分類根拠は `dpro_objective_classification` に残す。
- 原則はDPro MCPの `ad_objective` を正とし、`transition_type`、LP形状、CTA、遷移URLだけで `AWARENESS` を獲得扱いにしない。
- 違和感がある場合のみ、`ad_objective_override` と `ad_objective_override_reason` をセットで残す。理由なしmanual overrideは無効。
- demo_offer / デモ住宅診断 / デモ診断オファー / `example-offer.test` / `example-offer.test` 関連itemは例外として、DPro側が `AWARENESS` でも `canonical_ad_objective=acquisition` とする。
- 記事LP/LP制作では、`dpro_acquisition_winner_proxies` は canonical acquisition のみ、`dpro_high_exposure_market_observations` は認知/unknownも含む市場観測として分ける。

## 必須起動条件

記事LP、ブリッジLP、参考記事LP横展開、記事LP改善、Squad beyond記事化、DPro売れ記事参考の記事制作ではこのSkillを先に使う。

制作開始前の必須gate:
- 参考記事LPが1本以上あり、`article-ref-rag-builder` でRAG化されている
- 参考記事LPの本文、画像内文字、GIF/動画内文字、字幕/音声が `text` / `image_ocr` / `gif_ocr` / `video_ocr` / `video_transcript` として扱われている
- 参考記事LPが50チャンク以上、または不足理由と再取得指示が `rag_gate_report.json` に残っている
- `n1_concept_hypothesis.json` があり、active N1、現在信念、信念の穴、新しい信念、data_sources が定義されている
- `owned-asset-rag-builder` による自社素材RAGチェックが完了している
- 商品RAGと、必要に応じてDPro 300CR市場RAGがある
- `get_marketing_brief(output_type="article_lp")` が missing gate を返していない

## Phase Contract

依頼の重さに応じてphaseを先に決める。軽い戦略相談や資料化依頼を、無断でproduction Image2生成やuploadまで膨らませない。

| phase | 目的 | 許可される主成果物 | 禁止/停止 |
|---|---|---|---|
| `strategy_only` | 記事LP/LPの戦略、N1、新認知、証拠境界を決める | `rag_gate_report.json`, `n1_concept_hypothesis.json`, `strategy_brief.md`, `evidence_map.md`, `final_decision.md` | Image2生成、HTML実装、upload、publish |
| `prototype` | 戦略をHTML/構成プレビューへ落とす | `section_plan.md`, `article_blueprint.json`, prototype `index.html`, `qa-report.md` | production Image2完了宣言、Squad beyond upload、publish |
| `production_image2` | 本番画像込みの記事LP/LPを完成候補にする | `image2_prompt_pack.json`, `generated_asset_manifest.json`, `ocr_text_by_section.json`, `image_provenance_audit.json`, `no_image_overlay_report.json`, `final_decision.md` | preflight/required gates未通過、post-Image2 persuasive overlay |
| `upload` | 完成済みHTMLを入稿/下書き確認する | `squad_beyond_mcp_upload_gate.json`, upload result JSON, preview verification, publish status | article_uid不明、token付きURL記録、明示依頼なしの公開 |

phase未指定なら、戦略/レビュー依頼は `strategy_only`、軽い表示確認は `prototype`、本番制作依頼は `production_image2`、入稿依頼は `upload` として扱う。phaseを上げる時は、前phaseの不足と追加検証を明示する。

## Agent順序

1. **CMO Orchestrator**: ゴール、制約、最終品質を統括する。実務はしない。
2. **RAG Strategist**: 商品/参考記事/自社素材/市場RAGの存在と鮮度を確認する。
3. **N1 / Concept Strategist**: 4層N1を比較し、active N1とコンセプト仮説、新認知を決める。
4. **Reference Analyst**: 参考記事LPをチャンク、HTML/CSS、画像内コピー、CTA位置、テンポまで分析する。
5. **Market / Demand Strategist**: 需要単位STP、ポジショニング、最初に売る需要を決める。
6. **Visual New Cognition Architect Agent**: 画像内文字チャンクを中心に、N1に形成する新認知の順序を設計する。
7. **Article Architect**: N1-コンセプト仮説と新認知を、参考記事の構造制約へ翻訳する。
8. **Sales Writer**: 根拠付き本文を作る。Sales Writerは必須Agent。
9. **Owned Asset Relevance Gate Agent**: creative_asset RAGの素材候補を厳しくrejectし、販売上の役割がない素材を採用しない。
10. **Official Asset Relevance Gate Agent**: 公式素材をreference/RAG/rejectに分類し、販売上の役割、信頼証明、CV導線、権利/品質/衝突リスクで採否を決める。可視の画像上画像後合成は標準禁止。
11. **Image2 First Asset Director Agent**: 記事LPでは原則Image2で0から生成する。ただし公式ロゴ、商品実物、包装、カタログなど公式性がCVに効く素材は、Image2 APIの参考画像入力として優先検討する。後合成はユーザー明示許可がある場合だけ。
12. **Visual Director**: Image2で画像スロットを埋め、画像内日本語はOCRで検証し、失敗時は該当セクションを再生成する。
13. **HTML/CSS Implementer**: 参考記事のHTML/CSS表現に寄せて単一HTMLへ実装する。
14. **QA Inspector**: 参考記事差分、広告表現、画像不足、claim根拠を検査する。
15. **Reference CSS Fidelity Agent**: 参考LPのfont-size、line-height、余白、強調、CTAリズムをcomputed styleレベルで比較する。
16. **Image Text Continuity Critic Agent**: 画像内文字、前後本文、CTAが1本のセールストークになっているかだけを見る。
17. **Sales Atom Order Gate Agent**: 主要N1の購買判断パスをCTAまで閉じる前に、法人/大口/季節/上級機能などの副次分岐が割り込んでいないかを検査する。
18. **Sales Writing Coherence Gate Agent**: 完成画像の全文OCRをセールス台本として読み、前文を受けて次文が信念を1段進めているか、役割混線やCTA誤字がないかを検査する。
19. **Sales Writing Through-Read Gate Agent**: 前本文、画像内文字OCR、後本文、CTAを表示順に1本の文章として読み、読者としての違和感、claim矛盾、中心命題の遅れ、CTA磁力分散を検査する。
20. **Gemini Sales Judge Routing Agent**: Gemini 3.1 Pro Previewが最終judge指定なら、realtime/priority/Batchの経路を検査し、3.1 Pro最終結果が戻るまでproduction readyを許可しない。`gemini-3-flash-preview + priority` は暫定judgeだけに使う。
21. **Copy Dedup / Serif Refinement Gate Agent**: 完成画像をOCRし、同一画像内の二度言い、隣接画像間の同文反復、opening_bridgeの可視化を検出し、該当セリフをリファインして再生成させる。
22. **Visual Contamination Auditor Agent**: 完成画像を全件OCR/画像理解し、別案件・別商品・無関係素材・意図しない文字入り画像を検出する。`image_no_text` も必ず「文字なし確認済み」にする。
23. **Self-Refine Critic Agent**: CV改善の反復批評を行い、改善指示、before/after比較、最終CV判断を成果物化する。
24. **Sales Atom Continuity Agent**: テキスト、画像内文字、GIF/動画proxy、CTAが1本のsales writingとして接続しているかだけを検査する。
25. **Reference Transfer Fidelity Agent**: 参考記事のchunk順、sales_role、belief_shift、CTA距離、画像内文字の横転率を検査する。
26. **CMO Orchestrator**: 差し戻し、再実行、完成承認を判断する。

## 既存Skillとの接続

- Reference Analyst は `article-ref-rag-builder` を実行基盤にする。
- Visual Director は `owned-asset-rag-builder` と `lp-image-optimizer` を実行基盤にする。
- Market / Demand Strategist は `market-analysis-rag-builder` を実行基盤にする。
- 商品理解が弱い場合は `product-analysis-rag-builder` を先に使う。

## 成果物契約

標準出力:
- `work_order.json`
- `rag_gate_report.json`
- `n1_concept_hypothesis.json`
- `concept_hypothesis.md`
- `new_cognition_map.json`
- `what_we_learn.json`
- `reference_constraint.json`
- `html_css_style_profile.json`
- `sales_atom_sequence.json`
- `strategy_brief.md`
- `positioning_map.json`
- `priority_demand.json`
- `article_blueprint.json`
- `section_plan.md`
- `image_slot_plan.json`
- `visual_new_cognition_map.json`
- `article-lp-copy.md`
- `claim_evidence_map.json`
- `owned_asset_decision.json`
- `official_asset_inventory.json`
- `official_asset_usage_audit.json`
- `reference_asset_usage_report.json`
- `no_image_overlay_report.json`
- `ocr_text_by_section.json`
- `copy_duplication_report.json`
- `copy_refinement_plan.json`
- `copy_refinement_prompt_pack.json`
- `copy_dedup_retry_manifest.json`
- `sales_atom_order_report.json`
- `sales_atom_order_reflow_report.md`
- `image_ocr_full_transcript.md`
- `sales_writing_through_read.md`
- `sales_writing_through_read.json`
- `sales_writing_through_read_gate.json`
- `sales_writing_coherence_report.json`
- `sales_writing_coherence_report.md`
- `sales_writing_refinement_plan.json`
- `gemini_review_operating_policy.json`
- `gemini_31_pro_root_cause_report.json`
- `gemini_31_pro_batch_review_job.json`
- `gemini_31_pro_batch_review_status.json`
- `image2_first_asset_plan.json`
- `image2_prompt_pack.json`
- `generated_asset_manifest.json`
- `visual_slot_contract.json`
- `final_image_semantic_audit.json`
- `image_provenance_audit.json`
- `visual_usage_map.json`
- `brand_usage_report.json`
- `reference_asset_usage_report.json`
- `no_image_overlay_report.json`
- `index.html`
- `style_diff_report.json`
- `qa-report.md`
- `blocking_issues.json`
- `self_refine_critique.json`
- `self_refine_run.json`
- `sales_atom_continuity_report.json`
- `reference_transfer_fidelity_report.json`
- `image_text_continuity_report.json`
- `reference_css_fidelity_report.json`
- `computed_style_diff.json`
- `mobile_article_rhythm_report.json`
- `before_after_cv_comparison.json`
- `agent_orchestration_design.json`
- `final_decision.md`

Agentごとの詳細は `references/agents/` を読む。入出力schemaは `references/handoff_contracts/article_lp_orchestration_contracts.json` を読む。停止条件は `references/qa_gates.md` を読む。

## 制作停止条件

以下はCMOが制作を止める:
- 参考記事LP RAGがない
- N1/コンセプト仮説がない
- beliefShift または concept.data_sources がない
- 参考記事LPの画像/GIF/動画の文字処理が未完了
- Sales Writerの主要claimに evidence id がない
- HTML/CSS Implementerが参考記事style profileを参照していない
- Visual New Cognition Architect Agentが主要visual slotに新認知前後、belief_shift、why_image_text_is_needed を定義していない
- Owned Asset Relevance Gate Agentが、雰囲気素材、汎用人物素材、関係ない生活素材、権利不明素材をrejectしていない
- Official Asset Relevance Gate Agentが、公式素材候補をimage2_reference / rag_only / rejectedに分類していない
- Official Asset Relevance Gate Agentが、未使用素材の妥当性、または `素材を使わない方が強い` 判断を記録していない
- Image2 First Asset Director Agentが、公式性・信頼性・CV役割のない既存素材を採用している
- 期限/季節/割引キャンペーン素材を、明示承認や期間確認なしに汎用LPへ直接使用している
- ロゴ/キャラ/バッジなどのブランド素材が、販売上の役割なく多用されている
- ユーザー明示許可なしに、公式ロゴ/商品/包装/カタログ素材を完成画像の上へ可視後合成している
- `no_image_overlay_report.json` がPASSしていない
- QA Inspectorがblocking issueを出している
- Reference CSS Fidelity Agentが参考記事のfont-size、line-height、余白、強調、CTAリズムの重大逸脱を出している
- Image Text Continuity Critic Agentが画像内文字と本文の断絶、無意味な重複、装飾化を出している
- Copy Dedup / Serif Refinement Gate Agentが、画像内コピーOCRを保存していない
- 同一画像内、隣接画像間、またはopening_bridge可視化による二度言いが `copy_duplication_report.json` に残っている
- Sales Atom Order Gate Agentが、主要N1の購買判断パスをCTAまで閉じる前に副次分岐を割り込ませている
- 法人/大口/季節/上級機能などの副次分岐から、FAQ、相手別整理、基本教育など主導線の途中へ戻っている
- 順序変更後の `closing_hook` が次画像の役割と合わず、必要セクションの再生成が記録されていない
- Sales Writing Coherence Gate Agentが、全文OCRをセールス台本として読み直していない
- `image_ocr_full_transcript.md` が最新の `ocr_text_by_section.json` または最終画像より古い。古い全文OCR台本を読ませたレビューは無効として、再生成後に台本を作り直す
- Sales Writing Through-Read Gate Agentが、前本文、画像内文字OCR、後本文、CTAを1本の文章として通し読みしていない
- `sales_writing_through_read.md` または `sales_writing_through_read_gate.json` が最新の `full_article_lp_transcript.json` より古い。古い通し読みで通したレビューは無効として、再生成後に台本を作り直す
- 通し読みで、中心命題の遅れ、claim矛盾、CTA磁力分散、冒頭/終盤の温度差がP1として残っている
- 画像同士の文章が「前文を受ける -> 信念を1段進める -> 次へ渡す」になっていない
- セクション役割の混線、CTA誤字、未確認ブランド語、商品ラベル風ノイズ、説明の先食いが `sales_writing_coherence_report.json` に残っている
- Gemini 3.1 Pro Previewを最終judgeに指定しているのに、3.1 ProのBatchまたはrealtime結果なしで `gemini-3-flash-preview` や2.5系の暫定レビューだけでproduction readyにしている
- 画像再生成後に、再生成前のOCR台本で投入したGemini Batchを最終judgeとして扱っている。再生成後は旧Batchをsupersededにし、最新OCR台本で新しいBatchを投入する
- `gemini_review_operating_policy.json` に最終judge、暫定judge、service tier、Batch id、production可否が記録されていない
- Visual Contamination Auditor Agentが完成画像全件のOCR/画像理解を完了していない
- `image_no_text` が「OCR不要」扱いで残り、`no_text_verified` になっていない
- OCR/画像理解で別案件語（例: あぽろう、CRM、広告分析、LP改善、レポート）やBtoB/マーケ/レポートUI文脈が検出されている
- Image2画像に `project_id`、`product_id`、`run_id`、`prompt_hash`、`generation_batch_id` がなく、生成由来を追跡できない
- manifest、HTML、image2_first_asset_plan、visual_new_cognition_map、image_text_continuity_report の slot/copy/role/path がズレている
- Self-Refine Critic AgentがP0/P1 CV blockerを出している
- Sales Atom Continuity Agentが画像内文字、本文、GIF/動画proxy、CTAの断絶を出している
- Reference Transfer Fidelity Agentが参考記事chunk順、sales_role、belief_shift、CTA距離の横転不足を出している
- 成果保証、根拠なしNo.1、DPro消化額の成果証明扱いが残っている

## 重要な考え方

記事LPのテキスト、画像内テキスト、GIF/動画内テキストは、分離した素材ではなく一つのセールスライティングである。Sales WriterはHTML本文だけを見て書かない。Visual Directorは画像を装飾として作らない。CMOは各Agentの成果物が「N1の現在信念 → 新しい信念」への移動に接続しているかを見る。

完成前には必ず、前本文、画像内文字OCR、後本文、CTAを表示順に連結した `sales_writing_through_read.md` を人間の読者として読む。個別slotでは自然でも、通し読みで「冒頭が重い」「費用の説明が矛盾する」「中心命題が遅い」「CTAの理由が散る」と感じるものは未完成として扱う。

画像内文字と本文が繋がっていない記事LP、画像内文字が新認知形成を担っていない記事LP、参考LPのHTML/CSSリズムを再現できていない記事LPは不合格。関係ない既存素材を使うくらいならImage2で0から作る。

## Self-Refine Governance

gate PASSは完成承認ではない。記事LPはCVを作るLPなので、HTML/CSS実装後に必ず以下の3Agentを通す。

- Visual New Cognition Architect Agentは、画像内文字パーツがどの新認知を形成するかを `visual_new_cognition_map.json` に固定する。
- Image Text Continuity Critic Agentは、画像内文字、前後本文、CTAが1本のセールストークになっているかを検査する。
- Visual Contamination Auditor Agentは、完成画像を `final_contains_text` に関係なく全件Gemini VisionでOCR/画像理解し、別案件・別商品・無関係素材を検出する。`image_no_text` は「文字がないと検証された画像」の意味であり、OCR対象外ではない。
- Reference CSS Fidelity Agentは、参考LPのfont-size、line-height、余白、強調、CTAリズムをHTML/CSSレベルで検査する。
- Official Asset Relevance Gate Agentは、公式素材を `image2_reference` / `rag_only` / `rejected` に分類し、使う理由と使わない理由を両方残す。
- Image2 First Asset Director Agentは、記事LPでは原則Image2で0から生成する。既存素材採用は公式性、商品理解、信頼形成、CV上の役割が明確な場合だけ許可する。ロゴ、商品実物、包装、カタログのように公式性がCVに効く素材は、Image2 APIの参考画像入力として先に検討する。完成画像への可視後合成は標準禁止。
- Copy Dedup / Serif Refinement Gate Agentは、完成画像OCRを `ocr_text_by_section.json` に保存し、同一画像内/隣接画像間/opening_bridge可視化の二度言いを `copy_duplication_report.json` で検査する。重複があれば `copy_refinement_plan.json` と `copy_refinement_prompt_pack.json` を作り、該当セクションだけ再生成する。
- Sales Atom Order Gate Agentは、隣接hookだけでなく話題順を検査する。主要N1の問題提起、選び方、利用想像、不安解消、相手別整理、CTAを閉じてから副次分岐へ入る。副次分岐は問題/解決を連続させ、最後は統合CTAだけへ戻す。
- Sales Writing Coherence Gate Agentは、`image_ocr_full_transcript.md` を作り、画像内の全文を1本のセールス台本として読む。重複がなくても、役割混線、弱い受け返し、説明の先食い、CTA誤字、未確認ブランド語があればblockingにする。
- Sales Writing Coherence Gate Agentは、画像再生成のたびに `ocr_text_by_section.json` から `image_ocr_full_transcript.md` を再構築する。台本が古ければ、その後のGemini/人間レビューは全てstaleとして無効にする。
- Sales Writing Through-Read Gate Agentは、`full_article_lp_transcript.json` または最新OCRから `sales_writing_through_read.md` を作り、読者として1本の文章を読む。slot単体の接続点ではなく、全体の主張、心理温度、claim矛盾、CTAの磁力を検査する。
- Gemini Final Judgeは、`sales_writing_through_read.md` または同JSON内の `script` を必ず読んでから最終判定する。個別slotだけのレビューは最終judgeとして無効。
- Gemini Sales Judge Routing Agentは、Gemini 3.1 Pro Previewが最終judge指定の場合、まずrealtime/priorityを試し、high-demand/503ならBatch APIへ投入する。`gemini-3-flash-preview + priority` は暫定judgeとして再生成指示には使えるが、3.1 Pro最終結果が戻るまでproduction readyにはしない。
- Gemini Sales Judge Routing Agentは、Batch投入後に画像やOCRが更新された場合、旧Batchを `superseded` として記録し、最新OCR台本で新しいBatchを投入する。古いBatchのPASSは現行LPのproduction approvalに使わない。
- Owned Asset Relevance Gate Agentは、関係ない素材、雰囲気素材、役割のないロゴ/バッジ、権利不明素材をrejectする。
- Self-Refine Critic Agentは、CV阻害、CTA直前の不安、医療広告QAで弱くなりすぎた表現、A記事型感情導線を批評し、具体的な改善指示へ変換する。
- Sales Atom Continuity Agentは、`before_text_copy` / `visual_copy` / `after_text_copy`、GIF/動画proxy、CTA隣接の接続だけを見る。画像が装飾化していればblocking issueにする。
- Reference Transfer Fidelity Agentは、参考記事の構造を数字合わせでなく、chunk順、sales_role、belief_shift、CTA距離、画像内文字の役割単位で横転できているかを見る。

CMOは `visual_new_cognition_map.json`、`image_text_continuity_report.json`、`reference_css_fidelity_report.json`、`owned_asset_decision.json`、`image2_first_asset_plan.json`、`reference_asset_usage_report.json`、`no_image_overlay_report.json`、`ocr_text_by_section.json`、`image_ocr_full_transcript.md`、`copy_duplication_report.json`、`sales_atom_order_report.json`、`sales_writing_coherence_report.json`、`sales_writing_refinement_plan.json`、`gemini_review_operating_policy.json`、`visual_slot_contract.json`、`final_image_semantic_audit.json`、`image_provenance_audit.json`、`self_refine_critique.json`、`sales_atom_continuity_report.json`、`reference_transfer_fidelity_report.json`、`before_after_cv_comparison.json`、`final_decision.md` が揃い、`final_decision.md` で「どの新認知が形成され、なぜCVが強くなったか」を説明できるまで完成承認しない。

## Brand Governance

ロゴ、キャラ、バッジなどのブランド素材は「出せるだけ出す」ものではない。Visual Directorは、ブランド想起、信頼形成、行動喚起など販売上の役割がある重要箇所だけに使う。

- ロゴは原則、FV、最終CTA、明確なブランド証明箇所に限定する。
- 中間の問題提起、教育、比較、機能説明では、コピー可読性とセールストークの連続性を優先し、ロゴ露出は避ける。
- キャラは親しみや説明補助として役割がある場合のみ控えめに使う。
- 公式ロゴ/商品/包装/カタログ素材は原則、Image2 APIの参考画像入力に留める。完成画像への可視後合成はユーザーが明示許可した例外だけ。
- 完成画像のraw/finalハッシュ一致または同等の証跡を `no_image_overlay_report.json` に残す。

## Official Asset Governance

公式素材は「使えるなら全部使う」ものではない。CMOは、公式素材を信頼証明、商品実物、包装/熨斗、カタログ導線、ブランド想起に効く場合だけ参考画像入力として採用し、Controlled Cの一本のセールストークを壊す素材はrejectする。完成画像の上に別画像を被せることは標準禁止。

- 公式素材候補はページ別にクロールし、`official_asset_inventory.json` に `source_page_url`、`local_path`、`width`、`height`、`usage_class`、`use_reason`、`reject_reason` を残す。
- `image2_reference` はロゴ、商品実物、包装/熨斗、カタログなど、CV上の信頼証明になる素材をImage2 APIの参考入力として使う場合に限定する。
- `rag_only` は公式根拠として有用だが、画像内コピーやCTAを弱くする素材に使う。
- `rejected` は期限/キャンペーン/割引、低解像度、権利不明、主コピー衝突、CV役割なしの素材に使う。
- 参考画像入力した素材は `reference_asset_usage_report.json` に、完成画像へ被せていない証跡は `no_image_overlay_report.json` に残す。
- 「素材を使わない方が強い」判断は必ず `owned_asset_decision.json` に残す。
