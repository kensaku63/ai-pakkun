---
name: squad-beyond-draft-uploader
description: Squad beyond MCPでHTMLを既存article_uidへ安全に下書きアップロードする時に使う。MCP認証確認、article_uid確定、既存ページ安全確認、HTML/画像プリフライト、upload_external_photosのmode選択、スモークテスト、draft preview/GUI確認、JSON保存、docs追記まで扱い、公開操作はしない。
metadata:
  trigger_keywords:
    - Squad beyond MCP upload
    - Squad beyond下書きアップロード
    - uploadVersionHtml
    - article_uid
    - Squad beyond draft preview
    - Squad beyond入稿
---

# squad-beyond-draft-uploader

## 関連資産

- このSkill固有:
  - references: `.agents/skills/squad-beyond-draft-uploader/references/` (squad_beyond_mcp_upload_runbook.md)
- 共有:
  - 共通script: `tools/run_with_gui_env.zsh`, `tools/dpro_mcp_bridge.mjs`, `tools/gemini_model_policy.mjs`
  - 共有reference: `knowledge/skill-routing.md`, `knowledge/operating-principles.md`, `knowledge/production-gates.md`
  - 共有template: `templates/work_order_minimum.yaml`, `templates/blocked_handoff.md`
  - 運用ドキュメント: `docs/agent_operating_doctrine.md`, `docs/request_templates.md`, `docs/distribution_run_log.md`

Squad beyond MCPでHTMLを下書きアップロードするための安全ゲートSkill。対象はLP、記事LP、漫画LP、比較ページなどのHTML入稿全般です。

## Core Contract

- Squad beyond入稿は制作完了とは別ゲートとして扱う。
- 作業前にworkspace root `AGENTS.md`、repo `AGENTS.md`、`docs/agent_operating_doctrine.md`、`.agents/skills/squad-beyond-draft-uploader/references/squad_beyond_mcp_upload_runbook.md`、直近の `docs/distribution_run_log.md` を読む。
- `mcp__squad_beyond__` が使える場合だけMCP経由で進める。見つからない場合はtool discoveryまたは環境確認で止める。
- `listFolders` または `listAbTests` でlive authを確認する。`Auth required` が出たらアップロードしない。
- `article_uid` が未指定、曖昧、プレースホルダー、URLから特定不能の場合はアップロードしない。
- 公開、入稿、反映、配信開始、既存本番ページの勝手な上書きはしない。許可されるのは明示された `article_uid` への下書き保存だけ。
- Source HTML/CSS/imagesは、ユーザーが明示しない限り改変しない。入稿用の安全確認とMCP uploadのみを行う。
- Token付きdraft preview URLはチャット、docs、memory、コミット対象ファイルに残さない。記録は `token_redacted=true` と確認結果だけにする。

## Upload Mode

`upload_external_photos` は単独で決めない。先に `upload_mode` を選ぶ。

| upload_mode | 使う時 | MCP値 | 残リスク |
|---|---|---|---|
| `external_url_draft` | 画像多数LP、漫画LP、Vercel等の安定外部URL参照、または外部画像取り込みで504が出た後 | `upload_external_photos=false` | 画像はSquad beyond-hostedではなく外部URL依存 |
| `squad_hosted_asset_import` | Squad beyond側へ画像取り込みが明示的に必要な時、小規模HTMLで取り込み失敗時の影響が限定的な時 | `upload_external_photos=true` | 画像取り込みで504や `error_photo_data` が起こり得る |

画像が20枚以上、漫画LP、または過去に `upload_external_photos=true` で504が出た対象は、標準を `external_url_draft` にする。Squad-hosted画像化が必要な場合は別タスクとして扱う。

## Workflow

1. `article_uid`、target HTML、下書きのみであること、公開禁止を確認する。
2. `listFolders` または `listAbTests` でMCP authを確認する。
3. `listAbTestArticles` などのread-only MCPで対象の安全性を確認する。prepared、delivery URLなし、domainなし、conversion設定なし、未反映などの安全材料を記録する。本番稼働中や用途不明なら止める。
4. HTML preflightを行う。
   - ファイル存在
   - ローカル絶対パスなし
   - API key / secret / token形状なし
   - `.marag`、raw Image2、prompt pack参照なし
   - 相対画像参照なし
   - `img`数と外部URL host
   - 外部画像URLのHEAD OK
5. `upload_mode` を選び、`squad_beyond_mcp_upload_gate.json` に auth、target、target safety、HTML preflight、mode、`upload_external_photos`、publish禁止、token redaction方針を保存する。
6. 対象が空、未反映、またはGUI確認が必要な場合は、先に簡易HTMLを下書きアップロードしてスモークテストする。
7. スモークテストはdraft preview HTTP 200、Chrome/GUI表示、赤い下書きバナーで確認する。`getArticleHtml` と `body_updated_at` は補助確認に留める。
8. 本番HTMLを `uploadVersionHtml` で下書き保存し、レスポンスを `squad_beyond_upload_result_YYYYMMDD.json` に保存する。
9. `error_photo_data` が存在する場合は必ず確認する。空でなければ `REVIEW` または `BLOCKED` にする。
10. 本番HTMLのdraft previewを確認する。HTTP 200、想定title/body marker、画像数、最終ページmarker、Chrome/GUI表示、赤い下書きバナーを優先証拠にする。
11. `docs/distribution_run_log.md` に、MCP auth状態、実行/未実行MCP tool、`uploadVersionHtml`有無、mode、`error_photo_data`、preview確認、保存report path、公開未実行、次の画面確認事項を追記する。

## Stop Conditions

- `Auth required`、MCP tool未発見、またはlive auth未確認。
- `article_uid` が不明、placeholder、複数候補、または所有者確認なし。
- 対象が本番稼働ページ、既存LP、配信中AB、または安全状態が不明。
- HTML preflightでローカルパス、secret/token形状、`.marag`、raw Image2、prompt pack、相対画像参照が見つかった。
- 外部画像HEADに失敗し、代替URLまたはmode変更が決められない。
- `squad_hosted_asset_import` で504が出た。認証失敗と混同せず、外部画像取り込み経路のblockerとして記録する。
- Token付きdraft preview URLをチャット、docs、memory、コミット対象ファイルへ書く必要がある。
- 公開操作、入稿反映、配信開始を求められた。

## Outcome Labels

- `PASS`: live auth確認、concrete `article_uid`、target safety、HTML preflight、upload実行、`error_photo_data`問題なし、draft preview HTTP/GUI確認、公開未実行。
- `REVIEW`: 下書き表示はできたが、外部URL依存、画像取り込み一部失敗、またはSquad beyond画面上の手動確認が残る。
- `BLOCKED`: auth、target、HTML安全性、画像到達性、token hygiene、upload tool、またはSquad-hosted画像取り込みで停止した。

## Required Report Fields

- `mcp_auth_state`
- `mcp_tools_executed`
- `mcp_tools_not_executed`
- `article_uid`
- `target_safety`
- `upload_mode`
- `upload_external_photos`
- `uploadVersionHtml_executed`
- `error_photo_data`
- `draft_preview_verification`
- `token_redacted`
- `publish_attempted: false`
- `report_paths`
- `status: PASS|REVIEW|BLOCKED`
- `next_squad_beyond_screen_checks`
