# AIパクくん2.3 配布版 START HERE

この配布版は、AIパクくん2.3を身内が安全に試し、必要に応じて本番制作へ進めるためのパッケージです。

最初に守ること:

- `.env`、APIキー、token、credential、顧客情報をチャットに貼らない。
- `.marag/`、`.marag-*`、`.marag-distribution-smoke/`、`deliverables/`、`output/`、`outputs/`、`tmp/` は配布物に入れない。
- DProはMCP-first。DProの数値は市場観測であり、CVR、売上、利益、No.1の証明にしない。
- LP、記事LP、漫画LP、バナーの重要コピーはImage2生成物の中に入れる。後からHTML/CSS等で売り文句を重ねない。

## 30分で使う順番

1. `setup.md` を読んで `uv sync --frozen` を実行する。
2. `config/env.fake-smoke.example` の内容をターミナルに export して、認証なしsmokeを動かす。
3. `scripts/smoke_fake_rag.sh` を実行して、ローカルRAGと6 core toolsが動くことを確認する。
4. `distribution fake RAG smoke passed` が出たら、Codex/Claudeへ `prompts/first_run_prompt.md` を貼る。
5. 目的別に `knowledge/skill-routing.md`（一次入口）または `docs/skills_index.md`（補助表）から `.agents/skills/` の入口Skillを選ぶ。

## 目的別の入口

| やりたいこと | 最初に見るもの |
|---|---|
| 商品理解RAGを作る | `knowledge/skill-routing.md` の `product-analysis-rag-builder` |
| 市場/DPro観測からN1を作る | `market-analysis-rag-builder` / `n1-insight-strategy-refiner` |
| 記事LP/LPを作る | `knowledge/workflows/article_lp_or_lp.md` |
| 漫画LPを新規制作する | `knowledge/workflows/manga_lp_production.md` |
| 漫画LPの脚本やセリフを強くする | `knowledge/workflows/manga_lp_self_refine.md` |
| バナーを作る | `knowledge/workflows/banner_generation.md` |
| RAGから制作までの順番を決める | `knowledge/workflows/rag_to_creative_pipeline.md` |
| 本番Image2/DPro/Geminiを使う | `setup.md` の production preflight |

fake smoke後の最初の依頼例:

```text
fake smokeはPASS済みです。次に漫画LPを新規制作したいです。
必要な `.agents/skills/` の入口、work_orderの不足、production preflight条件、止まるべき条件を出してください。
```

## Lite / Standard / Full

- Lite: fake embeddingでRAGの流れだけ試す。APIキー不要。
- Standard: OpenAI/Geminiを各自設定し、商品RAGや自社素材RAGまで動かす。
- Full: DPro MCP、Image2、Gemini OCR、Squad beyond draft uploadまで本番ゲートを通す。

迷ったらLiteから始めてください。本番制作はpreflightがPASSするまで進めません。
