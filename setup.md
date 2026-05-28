# AIパクくん2.3 配布版 setup

## 1. 必要なもの

- Python 3.12
- `uv`
- Codex または Claude Code

```bash
uv --version
python3 --version
uv sync --frozen
```

## 2. 認証なしsmoke

まずAPIキーなしでローカルRAGの動作だけ確認します。

```bash
set -a
source config/env.fake-smoke.example
set +a
bash scripts/smoke_fake_rag.sh
```

このモードはfake embedding専用です。本番データの判断や制作完了扱いには使いません。

## 3. production用のキー設定

配布物にはキーを入れていません。必要な人だけ、自分のPCで `.env.local` を作ります。

```bash
cp config/env.production.example .env.local
```

`.env.local` に自分のキーと private voice reference だけを入れてください。チャットやdocsには貼らないでください。Embedding provider/model/dimension などの固定 runtime policy は repo 側の default を使います。

## 4. production preflight

LP、記事LP、漫画LP、バナー、本番RAGでは、制作前にpreflightを通します。

```bash
zsh tools/run_with_gui_env.zsh uv run marag preflight \
  --target-output <lp|article_lp|manga_lp|banner|short_ad|rag> \
  --require-openai \
  --require-gemini \
  --require-real-embedding \
  --require-dpro-mcp
```

blockingが出た場合は、制作に進まず `owner_blocking_notice.md` とpreflight reportを見ます。

## 5. Squad beyond

Squad beyondはproduction preflightとは別のdraft upload gateです。公開操作はしません。下書きアップロードが必要な時だけ `squad-beyond-draft-uploader` Skillを使います。

## 6. Skillの使い方

配布版には `.agents/skills/` が入っています。Codex/Claudeの環境に合わせて、このフォルダをSkill rootとして登録してください。

迷ったら、まず次のどちらかで始めます。

- Codexで使う: この配布フォルダをworkspaceとして開き、`prompts/first_run_prompt.md` を最初の依頼に貼ります。環境がSkill root登録に対応している場合は、展開後の絶対パス `<配布フォルダ>/.agents/skills` を登録します。
- Claude Codeで使う: `cd <配布フォルダ>` してClaude Codeを起動し、`AGENTS.md` と `prompts/first_run_prompt.md` をプロジェクト指示として読ませます。必要なSkillの `SKILL.md` は `knowledge/skill-routing.md`（一次入口）または `docs/skills_index.md`（補助表）から選んで参照させます。環境側にSkillフォルダ設定がある場合は `<配布フォルダ>/.agents/skills` を指定します。

最初の制作依頼では `templates/work_order_minimum.yaml` を埋めます。LP/漫画LP/バナー別の記入例は `templates/work_order_examples.md` を使ってください。

Skill scriptsまで動かすStandard利用では、追加依存を入れます。

```bash
uv sync --frozen --group skills
```

配布・再共有時は、実行後にできる `.venv/`、`.marag/`、`.marag-*`、`.marag-distribution-smoke/`、`.env.local` を含めないでください。
