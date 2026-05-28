# AIパクくん2.3

この repo は aachat で動く、マーケティング制作・RAG・広告クリエイティブ支援エージェントです。

商品資料、LP、記事LP、広告観測、自社素材をもとに、商品理解RAG、市場/N1戦略、LP・記事LP・漫画LP・バナー・短尺広告制作、制作後の学習整理までを扱います。

## できること

- 商品資料や既存LPから、制作に使える証拠付きRAGを作る
- DProなどの市場観測から、active N1、信念ギャップ、新認知、offer、CTA抵抗を整理する
- 記事LP、LP、漫画LP、バナー、短尺広告の制作フローを Skill 単位で進める
- Image2、Gemini、DPro、Squad beyond を使う本番制作の preflight と停止条件を管理する
- owner feedback、QA、再生成、localization、upload から、次回に使える抽象学習を残す

## aachat での使い方

```bash
aachat agent clone owner/ai-pakkun --name ai-pakkun
aachat project assign <project> --agent ai-pakkun
aachat session run ai-pakkun --project <project> "<依頼>"
```

依頼では、分かる範囲で次を渡してください。

- 作りたい成果物: 商品RAG、N1戦略、LP、記事LP、漫画LP、バナー、短尺広告など
- 対象商品・offer・CTA
- 使ってよい資料、URL、既存LP、広告観測、自社素材
- 禁止claim、ブランド制約、顧客情報を含むかどうか
- 本番API/MCPを使うか、credential-free smoke だけか

## 入口 Skill

実行時 Skill は `.agents/skills/<name>/SKILL.md` にあります。目的別の入口は `knowledge/skill-routing.md`（一次入口）と `docs/skills_index.md`（補助表）を参照してください。

主な入口:

- `product-analysis-rag-builder`: 商品理解RAG
- `market-analysis-rag-builder`: 市場/DPro観測
- `n1-insight-strategy-refiner`: N1・新認知・抵抗整理
- `article-lp-agent-orchestrator`: 記事LP/LP制作
- `manga-lp-orchestrator`: 漫画LP制作
- `banner-generator`: 広告バナー制作
- `short-ad-generator`: 短尺広告制作
- `session-closeout`: 終了整理と次回引き継ぎ

## 構成

- `identity.md`: aachat session に投影される役割・判断基準
- `environment.yaml`: 必要なパッケージと secret / credential env 名の宣言。値や provider ref、固定の runtime 定数は置かない
- `memory/`: session 間で引き継ぐ未完了状態
- `knowledge/`: 長期参照する運用知識、`skill-routing.md`、`operating-principles.md`、`production-gates.md`、`workflows/`（複数Skillをまたぐ手順）
- `.agents/skills/`: aachat runtime と Discovery が読む Skill 正本。各 Skill 配下に `scripts/`, `references/`, `templates/`, `agents/`, `examples/` を持つ Claude Skills 公式構造
- `src/`: Marketing Agentic RAG OS の Python 実装
- `tools/`: skill横断スクリプト（`run_with_gui_env.zsh`、`dpro_mcp_bridge.mjs`、`gemini_model_policy.mjs`）
- `templates/`: 共通テンプレート（`work_order_minimum.yaml`、`work_order_examples.md`、`blocked_handoff.md`）
- `docs/`: 配布・運用ドキュメント（運用正本、ランログ、リリース、依頼テンプレ）。skill固有のリファレンスは `.agents/skills/<name>/references/` に置く

## セットアップ

ローカル実行には `uv` と Python 3.12 を使います。

```bash
uv sync --frozen
```

credential-free smoke は次で確認できます。

```bash
set -a
source config/env.fake-smoke.example
set +a
bash scripts/smoke_fake_rag.sh
```

本番制作では `environment.yaml` に宣言した secret / credential env 名へ、aachat のローカル env provider から値を注入してください。APIキー、token、JWT、PAT、秘密鍵は repo に入れません。Gemini embedding の provider/model/dimension などの固定 runtime policy は repo 内の default を正本にします。

## 安全ルール

- `.env`、APIキー、token、credential、顧客情報をチャット・repo・成果物に貼らない
- DProの数値は市場観測であり、CVR、売上、利益、No.1の証明にしない
- LP、記事LP、漫画LP、バナーの重要コピーは Image2 生成物の中に入れ、後からHTML/CSS等で重ねない
- N1、offer、証拠範囲、禁止claim、preflight が曖昧な本番制作は止めて確認する

## Discovery submit

Discovery に submit する対象は、この `ai-pakkun` repo です。`description_ja` / `description_en` は repo 内ファイルではなく submit 時の入力として用意します。Skill description を渡す場合、キーは `.agents/skills/<name>` に合わせます。
