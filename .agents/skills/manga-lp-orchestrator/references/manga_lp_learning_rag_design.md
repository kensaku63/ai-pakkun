# Manga LP Learning RAG Design

## Purpose

漫画LP Learning RAGは、制作セッションごとの発見を「次回の脚本、Image2 prompt、QA、再生成判断、多言語化、Squad beyond下書き入稿判断で再利用できる制作OS」にするためのローカルRAG層です。

これは単なるノウハウメモではありません。各制作・修正・QA・再生成・入稿ブロックを `learning_event` として記録し、`promote / hold / reject` の昇格判定を通ったものだけを検索対象にします。

## Non Goals

- 実データの無差別ingestはしない。
- public MCP toolは増やさない。
- DPro指標をCVR、売上、No.1、成果証明として扱わない。
- 秘密情報、APIキー、顧客情報、競合の生台詞、生の競合シーン、権利不明素材をRAG化しない。
- 静止画LPで、生成後にHTML/CSS/Pillow/SVG/canvas等でセリフ、CTA、売り文句を可視追加する運用を学習として昇格しない。
- 一回限りの好み、根拠の弱い推測、再現条件のない感想を自動昇格しない。

## Architecture

```text
production session
  -> learning_candidates.jsonl
  -> normalize / sanitize
  -> concrete_observation
  -> abstract_rule
  -> prompt_update
  -> qa_update
  -> next_run_prevention
  -> promote | hold | reject
  -> promoted RAG chunks
  -> next Gemini brief / Image2 brief / QA / regeneration decision
```

Learning RAGは既存の単一RAG Coreに乗せます。別DBや別MCP toolを増やさず、ローカルonly helperで `Source`、`Chunk`、`LearningRecord`、`Insight` を発行します。

## Domains

| domain | purpose |
|---|---|
| `marketing_strategy` | N1、信念変化、訴求戦略、CTA抵抗の戦略判断 |
| `marketing_knowhow` | 心理学、DRM、セールスライティング、広告漫画の一般化ノウハウ |
| `manga_lp_script_excellence` | Gemini脚本、セリフ、伏線、CTA直前抵抗突破 |
| `manga_lp_belief_shift` | 旧認知から新認知への転換構造 |
| `manga_lp_page_turn_hooks` | ページ末の引き、open loop、続きを読む理由 |
| `manga_lp_psychology_patterns` | 認知的不協和、損失回避、自己投影、証拠欲求など |
| `manga_lp_sales_writing_patterns` | PAS、AIDA、QUEST、反論処理、リスク反転など |
| `manga_lp_page_craft` | コマ割り、無言コマ、ページリズム、visible text密度 |
| `manga_lp_qa_patterns` | silent panel、キャラ混線、OCR崩れ、production label漏れ |
| `manga_lp_global_representation` | 海外/多言語漫画LPのN1主人公、diversity_not_quota、market-localized variants |
| `squad_beyond_upload_ops` | 下書き入稿、`article_uid`、画像外部化、`error_photo_data`確認 |

## Learning Event Schema

```json
{
  "event_id": "stable optional id",
  "session_id": "production run id",
  "project_id": "project slug",
  "product_id": "product slug",
  "event_type": "owner_feedback|qa_failure|regeneration|script_revision|multilingual_qa|upload_ops|strategy_revision|knowhow_revision",
  "stage": "script|page_plan|image2_prompt|qa|regeneration|localization|upload",
  "concrete_observation": "修正前後、QA指摘、オーナーFBなどの具体事実",
  "abstract_rule": "次回にも効く抽象ルール",
  "prompt_update": "GeminiまたはImage2 promptへ戻す指示",
  "qa_update": "QAチェックへ戻す判定",
  "next_run_prevention": "次回防止ルール",
  "evidence_refs": ["owner_feedback_abstraction_log.md", "panel_intent_map.json"],
  "before_ref": "optional artifact path",
  "after_ref": "optional artifact path",
  "regeneration_reason": "optional reason",
  "promotion_decision": "promote|hold|reject",
  "decision_reason": "why",
  "safety_flags": [],
  "metadata": {
    "golden_circle_role": "why|how|what",
    "paradigm_shift_trigger": "認知が反転した証拠、場面、セリフ"
  }
}
```

## Promoted Chunk Schema

Promoted chunkは検索で直接使える短い学習単位にします。1チャンクは1つの再利用可能な判断だけを持ち、複数の論点を混ぜません。

```json
{
  "domain": "manga_lp_script_excellence",
  "chunk_type": "script_excellence_rule",
  "text": "Concrete observation -> Abstract rule -> Prompt update -> QA update -> Next run prevention",
  "metadata": {
    "schema_version": "manga-lp-learning-v1",
    "learning_status": "promote",
    "promotion_decision": "promote",
    "event_type": "script_revision",
    "stage": "script",
    "evidence_state": "creative_hypothesis",
    "source_event_ids": ["..."],
    "source_artifact_paths": ["..."],
    "golden_circle_required": true,
    "paradigm_shift_required": true
  },
  "evidence_refs": {
    "source_event_id": "...",
    "source_artifact_paths": ["..."],
    "before_ref": "...",
    "after_ref": "...",
    "regeneration_reason": "..."
  }
}
```

## Promote / Hold / Reject

| decision | criteria | next action |
|---|---|---|
| `promote` | evidenceがあり、抽象ルールがあり、prompt/QA/next-run preventionのどれかに戻せる。秘密情報や競合生台詞を含まない。 | RAG chunk、LearningRecord、Insightへ発行 |
| `hold` | 事実は有用そうだが、根拠、抽象化、再発防止、適用条件のどれかが不足している。 | 次回レビューで補強 |
| `reject` | 秘密情報、顧客情報、生の競合台詞、DPro成果証明化、post-overlay誘導、権利/安全上の問題、一回限りの弱い好み。 | RAG化しない。理由だけpromotion reportへ残す |

## What To Capture

- オーナーFBと修正前後の差分。
- 再生成理由と成功/失敗promptの傾向。
- 成功したpage craft、title call、CTA、visible_text。
- 成功した会話展開、2-3ラリーのページ、1セリフ大ゴマ、場面転換map（`scene_transition_map`）、商品教育がドラマ化されたページ。
- silent panel、キャラ混線、登場順違反、production label漏れなどのQA指摘。
- 多言語版で自然だった/不自然だった広告漫画表現。
- Squad beyond下書き入稿で詰まった点。
- CTA直前の最後の抵抗を突破した表現。
- 読者心理を強く動かした信念転換構造。

## Chunk Unit

推奨chunk単位は「1 event -> 1 reusable rule」です。

- 脚本: 1ページまたは1転換点ごとの学習。
- Image2 prompt: 1 failure patternまたは1 prompt updateごとの学習。
- QA: 1 failure classごとの学習。
- 多言語化: 1表現カテゴリまたはCTA toneごとの学習。
- Squad beyond: 1 upload blockerまたは1 remediationごとの学習。

複数ページにまたがる構造学習は、`source_event_ids` と `source_artifact_paths` で束ね、textは短く保ちます。

## Retrieval Use

詳細原理は promoted Learning RAG に置き、Skillには全文を重複管理しません。Skillとrepo docsは、工程ごとのstage briefを必ず読ませるゲートとして使います。

| timing | required stage brief | query focus |
|---|---|---|
| 制作開始前 | `stage_briefs/all_stage_brief.md` | 全stageのPASS/REVIEW/BLOCKED、必須cluster、missing query、制作前停止条件 |
| Gemini脚本前 | `stage_briefs/script_prebrief/stage_brief.json` | N1本音、旧認知、新認知、WHY/HOW/WHAT、Golden Circle、心理DRM、2-3ラリー/1セリフ大ゴマ、主人公の矛盾とピンチ、場面転換map（`scene_transition_map`）、商品教育のドラマ化、open loop、CTA直前抵抗、DPro/競合安全境界 |
| Image2 prompt前 | `stage_briefs/image2_prompt_prebrief/stage_brief.json` | visible_text密度、title call、コマ割り、無言コマ、page rhythm、character bible / availability timeline、no post-overlay |
| 生成後QA | `stage_briefs/post_generation_qa/stage_brief.json` | OCR崩れ、production label漏れ、speech bubble、character continuity、provenance、claim safety、タイトルコール弱さ |
| 再生成判断 | `stage_briefs/regeneration_decision/stage_brief.json` | 直すべき失敗 class、prompt repair、維持する要素、belief shift修復、page craft修復、visible_text修復、CTA抵抗修復 |
| 多言語化 | `stage_briefs/multilingual_qa/stage_brief.json` | CTA tone、文化的自然さ、広告漫画として読めるか、認知反転が崩れていないか |
| Squad beyond下書き入稿 | `stage_briefs/squad_beyond_upload_preflight/stage_brief.json` | `article_uid`、画像アップロード、`upload_external_photos=true`、`error_photo_data`、draft only、no publish |
| セッション終了時 | `stage_briefs/session_finish_learning/stage_brief.json` | owner feedback abstraction、promote / hold / reject、reject safety、次回防止 |

`stage_brief.status == BLOCKED` の場合、その工程は実行しません。欠けたclusterまたはquery domainを報告し、原理RAGまたは前提artifactの補修に戻します。

## Stage Eval vs Stage Brief

`stage eval` は検索回路の健康診断です。必要domain、query、BLOCKED clusterが取得できているかを `PASS / REVIEW / BLOCKED` で確認します。

`stage brief` は制作工程への入力です。retrieval itemをそのまま渡さず、各工程で使いやすい以下の判断単位に整形します。

- `prompt_rules`: Gemini / Image2 / localization / upload preflight へ戻す制作指示。
- `qa_gates`: QAで確認する判定。
- `blocked_rules`: 失敗時に警告で済ませず停止するrule。
- `next_run_prevention`: 次回同じ失敗を避ける手順。
- `evidence_refs`: 参照元chunkとsource artifact。
- `retrieval_audit`: briefの根拠になった検索状態。

## Self-Refine Contract

`.agents/skills/manga-lp-self-refine/references/manga_lp_self_refine_contract.md` は、制作中またはfinish前の品質判断を6つのreview lanesへ分解する読み取り専用dry-run契約です。入口Skillは `.agents/skills/manga-lp-self-refine/SKILL.md` です。

- `n1_belief_shift`: N1の旧認知から新認知へ本当に動いたか。
- `script_dialogue`: セリフ、Golden Circle、パラダイムシフト、2-3ラリー/1セリフ大ゴマ、商品教育の会話化、visible_text分離が成立しているか。
- `sales_cta`: CTA直前抵抗、risk reversal、safe claim、CTAが物語の回収として処理されているか。
- `page_craft`: page rhythm、場面転換map（`scene_transition_map`）、無言コマ、reader_state_delta、前後接続が読者状態を進めているか。
- `image2_ocr_qa`: OCR、話者、CTA、キャラ一貫性、Image2 provenance、no post-overlayが通っているか。
- `learning_curator`: owner feedback、QA失敗、再生成差分を promote / hold / reject 候補へ抽象化できるか。

Self-refine v1 は `<session_dir>/manga_lp_self_refine/` に `manga_lp_self_refine_report.json` と `manga_lp_self_refine_review.md` を出します。P2 helperとして `manga_lp_self_refine_prompt_pack.md` と `learning_candidates_dry_run.jsonl` も生成できます。元artifactは上書きせず、raw archived session JSONLを読まず、RAG ingestも行いません。Image2/Gemini/DPro MCP/Squad beyond uploadの実行はメインCodexまたは専用scriptの責務です。

`manga_lp_self_refine_prompt_pack.md` はlane別レビュー人格のためのprompt packです。`learning_candidates_dry_run.jsonl` はcuration前の材料であり、promoted Learning RAGでもRAG authorityでもありません。

`finish` は self-refine 実行後であれば `manga_lp_self_refine_report.json`、`manga_lp_self_refine_review.md`、`learning_candidates_dry_run.jsonl` を学習候補材料として参照できます。ただし `manga_lp_self_refine_prompt_pack.md` はレビュー指示テキストであり、学習sourceにはしません。`full` は start -> self-refine -> finish の順に実行し、finish manifest上でも self-refine を `learning_candidate_material_only` として扱います。

Standalone CLI:

```bash
uv run python .agents/skills/manga-lp-self-refine/scripts/run_manga_lp_self_refine.py \
  --project-id <project_id> \
  --product-id <product_id> \
  --session-dir <deliverable_dir>
```

Session OS CLI:

```bash
uv run python .agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py \
  --mode self-refine \
  --project-id <project_id> \
  --product-id <product_id> \
  --session-dir <deliverable_dir>
```

汎用生成入口:

```bash
UV_CACHE_DIR=/tmp/uv-cache MARAG_DATA_DIR=.marag MARAG_RUNTIME_PROFILE=dev \
  MARAG_ALLOW_FAKE_EMBEDDINGS=1 MARAG_EMBEDDING_PROVIDER=fake \
  MARAG_EMBEDDING_MODEL=fake-deterministic MARAG_EMBEDDING_DIM=16 \
  MARAG_ALLOW_KEYWORD_FALLBACK=1 \
  uv run python .agents/skills/manga-lp-orchestrator/scripts/build_manga_lp_stage_brief.py \
    --project-id manga-lp-learning-os \
    --product-id cross-project-learning \
    --all-stages \
    --out-dir deliverables/manga-lp-stage-brief-20260517/all_stages
```

## Session OS Automation

漫画LP制作では、毎回以下を標準化します。

制作開始時:

```bash
UV_CACHE_DIR=/tmp/uv-cache MARAG_DATA_DIR=.marag MARAG_RUNTIME_PROFILE=dev \
  MARAG_ALLOW_FAKE_EMBEDDINGS=1 MARAG_EMBEDDING_PROVIDER=fake \
  MARAG_EMBEDDING_MODEL=fake-deterministic MARAG_EMBEDDING_DIM=16 \
  MARAG_ALLOW_KEYWORD_FALLBACK=1 \
  uv run python .agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py \
    --mode start \
    --project-id <project_id> \
    --product-id <product_id> \
    --session-dir <deliverable_dir>
```

制作終了時:

```bash
uv run python .agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py \
  --mode finish \
  --project-id <project_id> \
  --product-id <product_id> \
  --session-dir <deliverable_dir>
```

`start` は `stage_briefs/` を作り、制作前に読むべき `all_stage_brief.md` を出します。`finish` は当該 `session_dir` 内の `final_decision.md`、`qa-report.md`、`owner_feedback_abstraction_log.md`、audit JSON等だけを読んで `learning_candidates.jsonl` と `promotion_report.json` を出します。`finish` はdry-run review onlyであり、RAG ingestはしません。

## Outputs

- `learning_candidates.jsonl`
- `promotion_report.json`
- `promoted_rag_chunks.json`
- `owner_feedback_abstraction_log.md`
- `manga_script_excellence_rubric_report.json`
- `n1_belief_shift_strategy.json`
- `stage_brief.json`
- `stage_brief.md`
- `all_stage_briefs.json`
- `all_stage_brief.md`
