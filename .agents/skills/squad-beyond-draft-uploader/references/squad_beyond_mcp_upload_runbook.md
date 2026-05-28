# Squad beyond MCP Draft Upload Runbook

Squad beyondへのHTML入稿は、制作完了とは別の安全ゲートとして扱います。目的は、既存ページを壊さず、公開せず、指定versionへ下書き保存できる状態を確認することです。

## Preconditions

- 対象HTMLが確定している。
- CSSはHTML内に含めるか、Squad beyond上で解決できる形にしている。
- 画像は外部URL化済み、またはSquad beyondへアップロード可能なURLになっている。
- `article_uid` が具体値で指定されている。
- `article_uid` が未指定、URLから特定不能、またはプレースホルダーの場合は停止する。

## Gate Steps

1. Root `AGENTS.md` と repo `AGENTS.md` を読む。
2. `listFolders` または `listAbTests` でSquad beyond MCPのlive authを確認する。
3. `Auth required` が出たら、`BLOCKED` として停止する。
4. 対象HTMLを検査する。
   - ローカル絶対パスなし
   - APIキー形状なし
   - `.marag`、raw Image2、prompt pack参照なし
   - 相対画像参照なし
   - 外部画像URLのHEAD確認が通る
5. 画像数、外部URLホスト、過去の504有無、オーナー要件から `upload_mode` を決める。
   - `external_url_draft`: 画像多数LP、漫画LP、Vercel等の安定した外部画像URLを持つHTML、または外部画像取り込みで504を経験したケースの標準。`upload_external_photos=false`。
   - `squad_hosted_asset_import`: Squad beyond側へ画像取り込みが明示的に必要な場合のみ。`upload_external_photos=true`。
6. `squad_beyond_mcp_upload_gate.json` を作り、認証状態、`article_uid`、HTML検査結果、target safety、`upload_mode`、公開禁止を記録する。
7. 対象が空または安全確認中なら、先に簡易HTMLスモークテストを下書きアップロードし、下書きプレビュー/GUIで `article_uid` と表示経路を確認する。
8. 条件がすべて揃った場合のみ `uploadVersionHtml` を実行する。
   - `article_uid`: 指定されたUID
   - `html`: 対象HTML全文
   - `upload_external_photos`: `upload_mode` から決定
9. レスポンスを `squad_beyond_upload_result_YYYYMMDD.json` に保存する。
10. `error_photo_data` が存在する場合は確認し、空でなければ `REVIEW` または `BLOCKED` にする。
11. 下書きプレビューHTTP 200、Chrome/GUI表示、赤い下書きバナーを主証拠として確認する。
12. `getArticleHtml` と `listAbTestArticles.body_updated_at` は補助確認に留める。下書きプレビューが見えていても404/nullを返す場合がある。
13. Token付き下書きプレビューURLはチャット、docs、memory、コミット対象ファイルに残さない。記録は `token_redacted=true` と確認結果に限定する。
14. 公開操作はしない。
15. `docs/distribution_run_log.md` に結果を追記する。

## PASS / REVIEW / BLOCKED

- `PASS`: MCP auth確認、`article_uid`確定、upload実行、`error_photo_data`なし、下書きプレビューHTTP/GUI表示確認、公開未実行。
- `REVIEW`: uploadは成功したが、一部画像アップロード失敗、外部URL残リスク、表示確認待ち、またはSquad beyond画面上の手動確認が必要。
- `BLOCKED`: MCP auth失敗、`article_uid`不明、HTML安全検査失敗、画像URL不達、token記録リスク、`squad_hosted_asset_import` の504、またはupload toolが失敗。

## Final Report Checklist

- MCP認証状態
- 実行したMCP tool
- `uploadVersionHtml` 実行有無
- `upload_mode`
- `upload_external_photos` の値
- `error_photo_data` の有無
- 下書きプレビューHTTP/GUI確認結果
- `getArticleHtml` / `body_updated_at` は補助確認であること
- 保存したJSONパス
- 公開操作をしていないこと
- 外部URL参照が残る場合の残リスク
- 次にSquad beyond画面上で確認すべき項目
