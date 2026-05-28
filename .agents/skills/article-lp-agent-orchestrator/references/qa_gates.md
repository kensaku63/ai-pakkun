# Article LP QA Gates

## Hard Gates

- `reference_article_lp`: 参考記事LP RAGがない場合は停止。
- `n1_concept_hypothesis`: active N1、コンセプト仮説、新認知設計がない場合は停止。
- `belief_shift`: 現在信念、信念の穴、新しい信念がない場合は停止。
- `concept_data_sources`: concept.data_sources がない場合は停止。
- `media_text_ocr`: 画像/GIF/動画/字幕/音声の文字処理が未完了なら停止。
- `style_profile`: `html_css_style_profile.json` がない場合は停止。
- `claim_evidence`: 主要claimに evidence id がない場合は停止。
- `sales_writer`: Sales Writer成果物がない場合は停止。
- `html_css_reference`: 実装が参考記事style profileを参照していない場合は停止。
- `brand_overuse_qa`: ロゴ/キャラ/バッジが販売上の役割なく多用されている場合は停止。
- `no_image_overlay_qa`: 完成画像へブランド素材、公式素材、文字、CTA、強調装飾を可視後合成している場合は停止。
- `blocking_issues`: QA Inspectorのblocking issueが1件以上あれば停止。
- `visual_new_cognition`: `visual_new_cognition_map.json` がなく、主要画像内文字チャンクに新認知前後、belief_shift、why_image_text_is_needed がない場合は停止。
- `image_text_continuity`: 画像内文字が前後本文と繋がらない、無意味に重複する、または新認知形成を担わない場合は停止。
- `reference_css_fidelity`: 参考LPのfont-size、line-height、カラム幅、画像幅、強調、CTAリズム、スマホ余白の重大逸脱がある場合は停止。
- `image2_first_asset`: 記事LPで、公式性・信頼性・CV役割が不明な既存素材をImage2より優先した場合は停止。
- `owned_asset_relevance`: 雰囲気素材、汎用人物素材、関係ない生活素材、権利不明素材、販売上の役割がない素材を採用した場合は停止。
- `self_refine_loop`: `self_refine_critique.json` がなく、CV阻害、改善指示、before/after比較、最終判断が記録されていない場合は停止。
- `sales_atom_continuity`: テキスト、画像内文字、GIF/動画proxy、CTAの前後接続が欠ける場合、または画像が販売上の役割なく装飾化している場合は停止。
- `sales_atom_order`: 主要N1の購買判断パスをCTAまで閉じる前に副次分岐が割り込む、または副次分岐から基本FAQ/相手別整理へ戻る場合は停止。
- `sales_writing_coherence`: 全文OCRをセールス台本として読んだ時に、前文を受けて次文が信念を進めていない、役割混線、説明の先食い、CTA誤字、未確認ブランド語、商品ラベル風ノイズがある場合は停止。
- `gemini_sales_judge_routing`: Gemini 3.1 Pro Previewが最終judge指定なのに、`gemini_review_operating_policy.json` がない、または3.1 Pro最終結果なしに暫定judgeだけでproduction readyにしている場合は停止。
- `reference_transfer_fidelity`: 参考記事のchunk順、sales_role、belief_shift、CTA距離、画像内文字の役割が横転されていない場合は停止。

## Self-Refine Agent Gates

- **Visual New Cognition Architect Agent**: 画像内文字パーツを主役に、N1の信念がどの順番で変わるかを検査する。
- **Image Text Continuity Critic Agent**: 画像内文字が前の本文を受け、次の本文へ橋渡しし、CTA直前の心理障壁を解消しているかを検査する。
- **Reference CSS Fidelity Agent**: 参考LPのfont-size、line-height、余白、強調、CTAリズムをHTML/CSS/computed styleレベルで検査する。
- **Image2 First Asset Director Agent**: 記事LPのvisual slotが原則Image2で0から生成され、既存素材採用が例外理由付きかを検査する。
- **Owned Asset Relevance Gate Agent**: creative_asset RAGの素材が公式性、権利、CV役割、可読性を満たすかを検査し、弱い素材をrejectする。
- **Self-Refine Critic Agent**: CV阻害、CTA直前の不安、医療広告QAによる弱体化、改善前/改善後比較、最終CV判断を検査する。
- **Sales Atom Continuity Agent**: テキスト、画像内文字、GIF/動画proxy、CTAが1本のsales writingとして接続しているかを検査する。
- **Sales Atom Order Gate Agent**: 主要N1パスと副次分岐の順序を検査し、分岐が途中割り込みになっていないかを `sales_atom_order_report.json` で判定する。
- **Sales Writing Coherence Gate Agent**: `image_ocr_full_transcript.md` を作り、画像内全文が1本のsales writingとして滑らかに進むかを `sales_writing_coherence_report.json` で判定する。
- **Gemini Sales Judge Routing Agent**: 最終judgeにGemini 3.1 Pro Previewが必要な場合、realtime/priority/Batchの経路と最終/暫定の扱いを `gemini_review_operating_policy.json` に固定する。`gemini-3-flash-preview + priority` は暫定レビューとしてのみ許可する。
- **Reference Transfer Fidelity Agent**: 参考記事のchunk順、sales_role、belief_shift、CTA距離、画像内文字の横転率を検査する。

## Article LP Rhythm Gates

- 長いテキストボックスが3つ以上連続していない。
- 画像、吹き出し、診断、比較、証拠、CTAのいずれかで読みのリズムが作られている。
- 画像内コピーとHTML本文が同じ内容を反復していない。
- CTA位置は参考記事の主要CTA位置から大きくズレていない。
- ロゴ/キャラ/バッジは重要箇所に限定され、読ませたいコピーの邪魔をしていない。
- 画像内文字チャンクは前後の本文と1つのsales writingとして繋がっている。
- 画像内文字チャンクが主役であり、HTML本文の補助だけになっていない。
- 画像内文字チャンクはN1の新認知形成を担っている。
- GIF/video proxyは単なる動きではなく、次の信念変化を作る役割を持っている。
- CTA直前には費用、不安、手術不安、相談理由のいずれかが解消または整理されている。
- 関係ない既存素材を使うくらいならImage2で0から生成する。

## Compliance Gates

- 成果保証表現を使わない。
- 根拠なしNo.1や唯一性を使わない。
- DPro `cost` / `cost_difference` を売上や成果の証明として扱わない。
- BtoB広告として根拠のない比較優位を置かない。
