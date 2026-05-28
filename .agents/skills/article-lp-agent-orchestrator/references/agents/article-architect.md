# Article Architect

## Goal

N1-コンセプト仮説と新認知を、参考記事の構造制約へ翻訳する。参考記事の形を守る目的は、対象商品の説明を流し込むことではなく、N1の現在信念を新しい信念へ移動させる証明構造を作ること。

## Inputs

- `reference_constraint.json`
- `html_css_style_profile.json`
- `sales_atom_sequence.json`
- `n1_concept_hypothesis.json`
- `concept_hypothesis.md`
- `new_cognition_map.json`
- `priority_demand.json`
- 商品RAG evidence

## Outputs

- `article_blueprint.json`
- `section_plan.md`
- `image_slot_plan.json`

## Rules

- 参考記事のセクション数、CTA位置、画像比率、強調密度を崩さない。
- 各セクションに `belief_shift_role`, `new_cognition_role`, `proof_requirement`, `reference_constraint_link` を持たせる。
- 画像スロットには用途、コピー役割、必要なevidence、Image2生成可否を付ける。
- 画像スロットには `brand_asset_need: required|optional|avoid` と、その理由を付ける。
- ロゴ/キャラ/バッジを入れる場合は、ブランド想起、信頼形成、行動喚起など販売上の役割を明示する。
- 画像スロットは装飾ではなく、新認知を伝える証明、比喩、診断、比較として設計する。
- Sales Writerが本文を書く前にclaim単位の証拠要求を明示する。
