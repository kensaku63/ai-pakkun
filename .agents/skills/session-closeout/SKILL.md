---
name: session-closeout
description: セッションを閉じる、アーカイブする、作業を終える、次回へ引き継ぐ前に使う。実装/検証/成果物/未コミット差分/残リスク/次回再開手順に加え、セッションナレッジをLearning RAG候補として安全に収穫したかを確認し、ARCHIVE_OK・HOLD_OPEN・BLOCKEDを判定する。漫画LPではsession OS finishでLearning候補dry-runとsession_knowledge_manifestを残す。
metadata:
  trigger_keywords:
    - Session Closeout
    - session-closeout
    - セッションクローズ
    - セッションを閉じる
    - セッション終了
    - アーカイブ
    - closeout
    - archive
    - handoff
    - 次回引き継ぎ
    - 終了前チェック
    - 今日はここまで
    - 学びを残して
    - ナレッジ残して
---

# session-closeout

## 関連資産

- このSkill固有:
  - scripts: `.agents/skills/session-closeout/scripts/` (curate_manga_lp_learning_candidates.py, dry_run_promote_manga_lp_learning.py, ingest_promote_manga_lp_learning.py)
  - references: `.agents/skills/session-closeout/references/` (manga_lp_feedback_learning_playbook.md, manga_lp_learning_curation_runbook.md, manga_lp_learning_harvest_runbook.md, manga_lp_learning_promote_ingest_runbook.md)
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`, `docs/distribution_run_log.md`, `docs/release_checklist.md`
  - 近接Skill: `.agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py` (session finish gate)

セッション終了前の安全確認Skill。目的は、作業を閉じても次回困らない状態にすることです。勝手にアーカイブせず、閉じてよいかを判定し、必要な引き継ぎとLearning RAG候補を短く残します。

## Core Contract

- まず対象repo/workspaceの `AGENTS.md` と関連Skillの終了条件に従う。
- ユーザーが `Session Closeout.` だけを送った場合は、通常 `Worktree Closeout` として進める。制作成果物や漫画LPが絡む場合は `Production Closeout` へ自動的に上げる。
- 実装・検証・成果物・残リスク・次回再開手順を、短く再利用可能な形でまとめる。
- 重要な制作/修正/QA/入稿判断があったセッションでは、学びを「素材」から「次回使える候補」へ変換したかを確認する。
- オーナーが「このプロンプトが良かった」「仕組み全体でもできるように」と評価した場合は、その場の文面を抽象化し、該当Skill/docs/request templateへ戻す。単なる最終要約で流さない。
- `git status --short` を確認し、今回の差分と無関係/既存差分を分けて報告する。
- ユーザーが明示的に「アーカイブして」「会話を閉じて」と言った時だけアーカイブする。
- 未検証、未整理、未コミット差分の混在、重要なBLOCKED、または学び候補の未収穫がある場合は `HOLD_OPEN` または `BLOCKED` にする。
- 秘密情報、APIキー、顧客情報、token付きURLをチャット、docs、memory、コミット対象へ書かない。

## Closeout Modes

`Quick Closeout`:
- 軽い相談、設計、調査だけのセッション。
- git差分や制作成果物がない場合は、短い要約、学び候補、次回開始プロンプトだけでよい。

`Worktree Closeout`:
- repoやSkillを編集したセッションの標準。
- `git status --short`、検証結果、変更ファイル、未コミット差分分類、closeout manifest、次回開始プロンプトを確認する。

`Production Closeout`:
- LP、記事LP、漫画LP、バナー、動画、RAG ingest、MCP/uploadなど成果物があるセッション。
- Worktree Closeoutに加え、成果物QA、公開/入稿/認証境界、Learning候補、session-specific finish commandを確認する。

## Session Baseline

開始時baselineがある場合は必ず参照し、終了時の差分分類に使います。

- `session_start_git_status.txt`
- `session_start_manifest.json`
- `stage_briefs/all_stage_brief.md`
- 前回の `closeout_manifest.json`

baselineが無い場合は、差分分類を断定しすぎず「今回分 / 既存または別作業の可能性 / 不明」に分けます。次回開始時にはbaselineを残すことを `next_start` に含めます。

## Workflow

1. Closeout modeを選ぶ。明示がなければ、差分や成果物の有無で `Quick` / `Worktree` / `Production` を選ぶ。
2. baselineがあるか確認する。無い場合は、その前提を報告に残す。
3. `git status --short` を確認する。repo外Skillを編集した場合は、そのパスも明示する。
4. 直近で実施した作業を、実装/検証/成果物/未実施範囲に分ける。
5. 検証コマンドと結果を確認する。失敗や未実行があれば、完了扱いにしない。
6. 成果物パス、docs追記箇所、次回開始コマンドを列挙する。
7. Session Knowledge Captureを確認する。
   - 重要な学びがありそうかを判断する。
   - 既存のsession finish/harvestコマンドがある場合は実行する。
   - ない場合は、final responseに手動Learning候補として `concrete_observation -> abstract_rule -> prompt_update -> qa_update -> next_run_prevention` を短く残す。
   - RAG ingestは明示依頼がない限り行わない。
8. 未コミット差分を分類する。
   - 今回の作業差分
   - 既存/別作業/ユーザー差分
   - 不明で確認が必要な差分
9. closeout manifestを作るか、最低限final responseに同じ項目を残す。
10. `ARCHIVE_OK` / `HOLD_OPEN` / `BLOCKED` を判定する。
11. ユーザーが明示的にアーカイブを依頼した場合のみ、`ARCHIVE_OK` ならアーカイブする。

## Session Knowledge Capture

セッションの生ログをそのままRAGへ入れません。終了時は、次回のprompt/QA/判断に戻せる候補だけを残します。

残すべきもの:

- オーナーFBと修正前後の差分。
- 再生成理由、失敗したprompt傾向、成功したpage craftやCTA抵抗突破。
- QAで見つかったキャラ混線、吹き出し話者ミス、visible text漏れ、無言コマ、翻訳自然性、入稿詰まり。
- N1の旧認知から新認知への変化、Golden Circle、CTA直前の最後の抵抗に効いた構造。
- 次セッション開始プロンプトとして強かった構造: source hierarchy、version label、RAG-first retrieval、複数の壁打ち役割、CTA後flow、banner hypothesis follow-up、検証条件。

残してはいけないもの:

- APIキー、秘密情報、顧客/個人情報、token付きURL。
- 生の競合コピーや台詞。
- DPro指標を成果証明として扱う記述。
- 根拠の弱い一回限りの好み。
- post-Image2のpersuasive copy overlay手順。

closeoutでは、RAG投入ではなく次の状態を目指します:

```text
raw session material
-> learning candidates
-> safety gate
-> promote / hold / reject proposal
-> session_knowledge_manifest
-> later curation / promote-only ingest
```

## Closeout Manifest

Worktree/Production Closeoutでは、可能なら `closeout_manifest.json` / `closeout_manifest.md` を残します。ファイル出力しない場合でも、final responseに同じ情報を短く含めます。

推奨フィールド:

- `mode`: `quick|worktree|production`
- `status`: `ARCHIVE_OK|HOLD_OPEN|BLOCKED`
- `baseline_available`: true/false
- `done`: 完了したこと
- `verified`: 検証コマンドと結果
- `artifacts`: 成果物/変更ファイル
- `knowledge_capture`: source数、candidate数、promote/hold/reject案、manifestパス、RAG ingest有無
- `diff_classification`: 今回分、既存/別作業分、不明分
- `open_items`: 残件、未検証、残リスク
- `next_start_prompt`: 次回そのまま貼れる一文
- `archive`: 実行/未実行、理由

## Manga LP Closeout

漫画LP、記事LP漫画、Image2漫画LP、Learning RAG制作OSのセッションでは、終了前に原則としてsession OS finishを実行します。

次セッションへ仕上げを渡す場合は、`next_start_prompt` を短い一文だけで済ませず、必要に応じて `review-manga-lp` の versioned finish handoff prompt contract を使います。特に、現行RAGを最大利用して `ver1.2` などの次版を作る依頼では、RAG-first retrieval、`心が動く脚本家 x 漫画家`、`セールスライター x マーケター`、`N1の代弁者 x 購買抵抗破壊者` の3系統の壁打ち役割、N1/新認知/CTA抵抗、offerに合う場合のCTA後漫画続き、次フェーズとして依頼された場合の初回入稿バナー仮説まで含めたコピー可能なプロンプトを残します。`面談予約（推奨）` / `まず資料だけ受け取る` は面談・資料請求系funnelの例であり、全案件の固定分岐にはしません。

```bash
uv run python .agents/skills/manga-lp-orchestrator/scripts/run_manga_lp_session_os.py \
  --mode finish \
  --project-id <project_id> \
  --product-id <product_id> \
  --session-dir <deliverable_dir>
```

- `session_dir` が未確定なら、候補を示して確認する。
- `final_decision.md`、`qa-report.md`、`owner_feedback_abstraction_log.md`、audit JSONがまだ無い場合は、finishを無理に成功扱いしない。
- finishはdry-run review only。`session_knowledge_manifest.json` / `session_knowledge_manifest.md` を確認し、promote/hold/reject候補数とTOP候補を報告する。
- RAG ingestは別フェーズの明示依頼があるまで行わない。
- raw archived session JSONLは読まない。

## Status Labels

`ARCHIVE_OK`:
- 目的が完了している。
- 検証結果が明確。
- 成果物/変更箇所/次回手順が残っている。
- 重要な学びが `session_knowledge_manifest` または手動Learning候補として残っている。学びがない場合は、その理由が明確。
- 次回開始プロンプトがある。
- 重要な未解決判断がない。
- ユーザーがアーカイブを明示している。

`HOLD_OPEN`:
- 実装は概ね完了だが、未コミット差分整理、追加確認、次回prompt作成、session finish、またはLearning候補レビューが残る。
- アーカイブは可能だが、閉じる前に整理した方がよい。

`BLOCKED`:
- テスト失敗、検証未実行、秘密情報疑い、成果物欠落、公開/入稿/認証などの未解決blockerがある。
- アーカイブせず、blockerと次アクションを明示する。

## Final Response Shape

終了前の返答は短く、以下を含めます。

- `mode`: `Quick Closeout` / `Worktree Closeout` / `Production Closeout`
- `status`: `ARCHIVE_OK` / `HOLD_OPEN` / `BLOCKED`
- `baseline`: baseline有無と、無い場合の分類上の限界
- `done`: 何を完了したか
- `verified`: 通した検証
- `artifacts`: 主要成果物パス
- `knowledge_capture`: source数、candidate数、promote/hold/reject案、manifestパス、RAG ingest未実施の明記
- `open_items`: 残件や注意点
- `next_start`: 次回最初に読む/実行するもの。最後に「次回この一文で始めて」を1つ置く
- `archive`: アーカイブ可否。明示依頼がない場合は「未実行」
