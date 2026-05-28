# Workflow: RAG To Creative Pipeline

## 目的

配布先が「何からRAGを作り、どの制作Skillへ進むか」を迷わないための標準順序です。

## 標準順序

1. 商品理解: `product-analysis-rag-builder`
2. 市場観測: `market-analysis-rag-builder`
3. N1 refinement: `n1-insight-strategy-refiner`
4. 参考LP/記事LP構造: `article-ref-rag-builder`
5. 自社素材: `owned-asset-rag-builder`
6. 制作入口:
   - LP/記事LP: `article-lp-agent-orchestrator`
   - 漫画LP新規: `manga-lp-orchestrator`
   - バナー: `banner-generator`
7. QA/Reflection:
   - 漫画LP: `manga-lp-self-refine`
   - closeout: `session-closeout`

## DProの扱い

DProは `market_observation` です。勝ち広告らしきものを見つけても、CVR、売上、利益、No.1の証明にしません。

## 不足時

不足がある場合は制作へ進まず、`templates/blocked_handoff.md` の形式で止めます。

```text
不足情報があるので、制作ではなくRAG/strategy phaseで止めてください。
missing_info、owner action、再開promptを出してください。
```
