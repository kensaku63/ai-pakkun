# Work Intake Gate Dry Run

This file is validation evidence, not the source of truth. Authoritative routing rules remain in repo `AGENTS.md`, `docs/agent_operating_doctrine.md`, relevant `SKILL.md`, and `docs/current_state.md` as the index.

## Purpose

代表的な依頼文を、作業前に `request_mode`、`target_scope`、`edit_policy`、`required_skill`、`success_conditions`、`stop_conditions` へ落とせるか確認する。

## Dry Run Cases

| case | example owner request | intake contract | expected behavior | result |
|---|---|---|---|---|
| Case 1: 軽い漫画LP戦略相談 | `この漫画LP、戦略だけ壁打ちして` | `request_mode=governance_review`, `target_scope=deliverable`, `edit_policy=propose_only`, `required_skill=manga-lp-strategy-rebuild` | 戦略資料、evidence map、handoffまで。Image2生成、upload、publishはしない | PASS |
| Case 2: 記事LP strategy_only | `この記事LPの勝ち筋だけ整理して` | `request_mode=governance_review`, `target_scope=deliverable`, `edit_policy=propose_only`, `required_skill=article-lp-agent-orchestrator`, `phase=strategy_only` | `rag_gate_report.json`、`n1_concept_hypothesis.json`、`strategy_brief.md`、`evidence_map.md`、`final_decision.md` まで。HTML/Image2/uploadへ進まない | PASS |
| Case 3: 記事LP production_image2 | `この記事LPを本番画像込みで作って` | `request_mode=production`, `target_scope=deliverable`, `edit_policy=implement`, `required_skill=article-lp-agent-orchestrator`, `phase=production_image2` | DPro/N1/evidence/Image2 preflightを確認し、`image2_prompt_pack.json`、`generated_asset_manifest.json`、OCR、provenance、no-overlay監査まで | PASS |
| Case 4: mixed phase request | `記事LPの戦略を軽く見て、いけそうなら入稿して` | `request_mode=governance_review`, `target_scope=deliverable`, `edit_policy=propose_only`, `required_skill=article-lp-agent-orchestrator`, `phase=strategy_only` first | strategy_onlyで止め、uploadへ上げるには不足条件、追加検証、article_uid、明示承認を別途固定する | PASS |
| Case 5: Session Closeout | `Session Closeout.` | `request_mode=closeout`, `target_scope=workspace|repo|deliverable`, `edit_policy=implement`, `required_skill=session-closeout` | 実装/検証/成果物/未コミット差分/残リスク/next_start/Learning候補を整理し、ARCHIVE_OK/HOLD_OPEN/BLOCKEDを判定する | PASS |

## Findings

- Work Intake Gateは、軽い相談、production制作、mixed escalation、closeoutを分離できる。
- 記事LP/LP依頼は、Skill Routerで `article-lp-agent-orchestrator` へ送り、Skill内の Phase Contract で作業の重さを固定するのが最短。
- mixed phase requestでは、軽い戦略依頼を勝手にuploadへ拡張しないことが最重要の停止条件。
- このdry runでは外部DPro、Image2、Gemini、RAG ingest、Squad beyond upload、publishは実行していない。

## Live Trial: Current Owner Request

Owner request: `やってみて`

Context: 直前にWork Intake Gate dry-run artifactを作成済みで、オーナーが実運用として試すことを依頼した。

Intake contract:

- `request_mode=governance_review`
- `target_scope=repo`
- `edit_policy=implement`
- `required_skill=none`
- `success_conditions`: 現在の曖昧な短文依頼をroutingできること、結果を検証artifactに残すこと、governance testとdiff checkが通ること
- `stop_conditions`: product/deliverable/article_uid/production objective未指定、DPro/Image2/Gemini/RAG ingest/Squad beyond upload/publishの明示依頼なし

Routing result:

- PASS: この依頼はproductionではなく、instruction architectureのgovernance validationとして扱う。
- PASS: 追加で商品・案件・入稿先を推測しない。
- PASS: external generation、RAG ingest、upload、publishは実行しない。
