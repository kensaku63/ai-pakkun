# Manga LP Script Excellence Rubric

## Purpose

漫画LPの品質は「絵が綺麗」「情報が多い」「機能説明が正しい」だけでは決まりません。

このRubricは、Geminiに脚本とセリフを書かせる前後で、N1の本音、葛藤、信念変化、感情の波、ページをめくる引き、CTA直前の最後の抵抗まで評価するための基準です。

## Core Principle

漫画LPは商品説明ではなく、N1が判断の主導権を取り戻す物語です。

読後の理想状態は「これは今すぐ買わない理由がない」ではなく、より正確には「自分の状況なら、今すぐ確認しない理由がない」と自然に感じることです。押し売りではなく、旧認知がほどけ、新認知が腹落ちし、CTAが自分のための次アクションに見える状態を作ります。

## Required Page Fields

各ページは以下を持ちます。

```json
{
  "page_id": "p01",
  "golden_circle_role": "why|how|what",
  "why_message": "N1にとってなぜ重要か",
  "how_message": "どう解決/変化するのか",
  "what_message": "何を試す/申し込む/確認するのか",
  "paradigm_shift_before": "N1の旧認知",
  "paradigm_shift_after": "N1の新認知",
  "paradigm_shift_trigger": "認知が反転する証拠/場面/セリフ",
  "dialogue_rally_count": "このページの有効な会話ラリー数。動くページは原則2-3、1セリフページは理由を明記",
  "scene_transition_label": "present|flashback|pinch_event|mentor_scene|product_encounter|realization|future_loop|cta など",
  "product_education_beat": "誤解/反論/実演/内容提示/気づきのどれで商品理解が進むか",
  "script_text": "脚本の正本",
  "visible_text": "Image2内に見える読者向け文字",
  "panel_intent": "このページ/コマの役割",
  "silent_panel_reason": "無言コマの意味。ない場合は空",
  "character_availability": "登場可能キャラと禁止事項",
  "open_loop": "次ページを読む理由",
  "next_page_reason": "読者心理上の次アクション",
  "psychology_used": ["self_projection"],
  "sales_technique": ["PAS"]
}
```

## Scoring

各項目を0-4点で評価し、3未満は改善対象です。以下2つはBLOCKED級の中核判定です。

| rubric | 4 | 3 | 2 | 1 | 0 |
|---|---|---|---|---|---|
| Golden Circle順序 | WHY -> HOW -> WHATが自然で、CTA前にWHATが着地する | 順序は概ね自然 | 一部前後する | 商品説明が先行 | 順序がない |
| N1脳内のパラダイムシフト | 旧認知が物語内で反転し、新認知が腹落ちする | 反転のきっかけがある | 説明はあるが弱い | 商品都合の説得 | 旧認知/新認知が不明 |
| N1の本音 | 言語化できていない葛藤まで刺す | 本音に近い | 属性悩み中心 | 表層悩みのみ | N1不在 |
| 真/新認知形成 | 証拠と感情で自然に形成 | 概ね自然 | 説明寄り | 押し付け | 新認知なし |
| 自分ごと化 | 読者が自分の状況を重ねる | かなり近い | 一般論 | 遠い | 誰向けか不明 |
| ページターン | 各ページ末に次を読む理由がある | 大半にある | 半分程度 | 弱い | 途切れる |
| Gemini脚本/セリフ | 人間の仕事圧・葛藤・間があり、2-3ラリーと1セリフ大ゴマを使い分ける | 自然 | やや説明的 | 広告文っぽい | 不自然 |
| 場面転換 | 現在/回想/ピンチ/商品遭遇/覚醒/CTAが迷わず読める | 概ね自然 | 一部飛ぶ | 唐突 | 構造不明 |
| 商品教育のドラマ化 | 誤解、反論、実演、内容提示、気づきで理解が進む | 概ね自然 | 説明寄り | 機能羅列 | 教育されない |
| 心理学 | 物語内で倫理的に機能 | 概ね機能 | 技法名だけ | 過剰 | なし |
| セールスライティング | 押し売りでなく判断を助ける | 概ね自然 | 型が見える | 売り込み強い | なし |
| 漫画完成度 | 表情、間、構図、伏線回収が成立 | 概ね成立 | 一部弱い | 紙芝居的 | 漫画でない |
| CTA直前抵抗処理 | 最後の不安を物語内で処理 | 概ね処理 | FAQ的 | 処理不足 | CTAだけ出る |
| 読後行動意欲 | 今すぐ確認したい状態 | 行動理由あり | 興味はある | 弱い | 行動しない |
| 公式素材/実績の効き | 信念変化の証拠として効く | 概ね効く | 貼られている | 邪魔 | なし |
| 多言語自然さ | 広告漫画として自然 | 概ね自然 | 直訳感あり | 不自然 | 未QA |
| 次回学習 | promote可能な学びが残る | hold含め残る | 記録が薄い | 感想のみ | 学びなし |

## BLOCKED Conditions

- Golden CircleがWHY -> HOW -> WHATの順で設計されていない。
- N1の旧認知から新認知へのパラダイムシフトがない。
- active N1、現在信念、信念の穴、脳内競合、CTA直前抵抗が不明。
- Gemini脚本が商品説明の羅列になっている。
- 動くページが会話ラリーではなく説明カード化している、または1セリフページに大ゴマ化する理由がない。
- 場面転換が不明で、読者が今どの時間/場所/感情フェーズにいるか分からない。
- 商品教育が会話、反論、実演、気づきで進まず、静的な機能羅列になっている。
- CTA前に最後の抵抗を処理していない。
- `script_text` と `visible_text` が分離されていない。
- visible textに制作ラベル、話者ラベル、プロンプト指示、`(なし)` のような内部記号が出ている。
- 無言コマに `silent_panel_reason` がない。
- キャラが `character_availability_timeline.json` より前に登場している。
- 静止画LPでpost-overlay前提のコピー追加を想定している。
- DPro指標を成果証明として表現している。

## Gemini Script Excellence

Geminiへの脚本依頼では、以下を中核ロールとして指定します。

- CMO: 商品、N1、脳内競合、CTA抵抗を統合する。
- 心理学者: 認知的不協和、損失回避、現状維持バイアス、自己投影、Zeigarnik/open loopを倫理的に使う。
- DRMセールスライター: PAS、AIDA、QUEST、反論処理、benefit ladder、risk reversalを物語内に埋める。
- 漫画脚本家: セリフ、間、表情、コマ割り、伏線、回収、ページ末の引きを作る。

## Review Flow

1. `n1_belief_shift_strategy.json` を確認する。
2. ページごとの `golden_circle_role` と順序を確認する。
3. `paradigm_shift_before/after/trigger` を確認する。
4. セリフが brochure ではなく、人間の葛藤として読めるか確認する。
5. 動くページが2-3ラリーで進み、1セリフページが名言/反転/感情爆発として機能しているか確認する。
6. `scene_transition_label` と `product_education_beat` がページごとに自然か確認する。
7. ページ末の `open_loop` と `next_page_reason` を確認する。
8. `visible_text` がImage2に入れる読者向け文字だけになっているか確認する。
9. QAやオーナーFBからLearning Eventを作り、promote候補を残す。
