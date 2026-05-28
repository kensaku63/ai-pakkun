# Marketing Strategy RAG Connection For Manga LP

## Purpose

漫画LP制作OSは、漫画制作だけで完結させません。

脚本前に商品RAG、マーケ戦略RAG、マーケノウハウRAG、DPro market_observation、参考LP/記事LP RAG、自社素材RAG、promoted Learning RAGを統合し、Geminiに渡す脚本briefを作ります。

## Strategy Intelligence Layer

```text
product RAG
marketing_strategy RAG
marketing_knowhow RAG
DPro market_observation
article_lp / reference LP RAG
creative_asset RAG
promoted manga LP Learning RAG
  -> n1_belief_shift_strategy.json
  -> gemini_script_instruction_sheet.md
  -> manga_script_excellence_rubric_report.json
```

## Layer Responsibilities

| layer | responsibility | must not do |
|---|---|---|
| product RAG | 商品の本質価値、USP、証拠、使用条件、制約 | 機能列挙だけで脚本化しない |
| marketing_strategy RAG | N1、脳内競合、現信念、新認知、CTA抵抗、訴求軸 | N1不在の抽象戦略にしない |
| marketing_knowhow RAG | 心理学、DRM、漫画LP構成、反論処理、広告倫理 | 技法名だけを貼らない |
| DPro market_observation | 市場の構造、導入、尺、訴求、競合が使う問題/証拠型 | CVR、売上、No.1、成果証明にしない |
| article_lp RAG | ブロック順、画像内コピー、信念変化、CTA前後の処理 | 競合の生台詞や生コピーを流用しない |
| creative_asset RAG | 公式素材、実績素材、商品画像、証拠素材の役割判断 | 役割なく貼る、post-overlayする |
| promoted Learning RAG | 過去制作で根拠ある再発防止/成功パターン | hold/rejectを検索briefに混ぜない |

## Required Brief Fields

`manga_lp_strategy_context_builder.py` は、脚本前に最低限以下を返します。

```json
{
  "strategy_layers": {
    "product": [],
    "marketing_strategy": [],
    "marketing_knowhow": [],
    "market": [],
    "article_lp": [],
    "creative_asset": [],
    "manga_lp_script_excellence": [],
    "manga_lp_belief_shift": []
  },
  "n1_belief_shift_strategy": {
    "active_n1": "...",
    "current_belief": "...",
    "belief_gap": "...",
    "brain_competitor": "...",
    "desired_new_cognition": "...",
    "final_resistance": "...",
    "golden_circle": {
      "why": "N1の葛藤と信念の穴から始める",
      "how": "解決原理、証拠、仕組みで新認知を安全にする",
      "what": "商品/CTA/次の確認行動は認知転換後に提示する"
    },
    "paradigm_shift": {
      "before": "...",
      "after": "...",
      "trigger_sources": []
    }
  },
  "gemini_script_requirements": [],
  "evidence_state_policy": {
    "dpro_metrics_are_not_outcome_proof": true,
    "promoted_learning_requires_promote_hold_reject": true,
    "single_rag_core": true
  },
  "blocked_items": [],
  "missing_layers": []
}
```

## Retrieval Timing

| timing | query |
|---|---|
| 脚本前 | `current belief`, `belief gap`, `new cognition`, `final resistance`, `why message` |
| Gemini prompt前 | `script excellence`, `dialogue naturalness`, `paradigm shift trigger`, `CTA resistance` |
| ページ設計前 | `page craft`, `page turn hook`, `silent panel`, `visible_text density` |
| Image2 prompt前 | `character continuity`, `script_text visible_text`, `title call`, `proof scene` |
| 生成後QA | `qa patterns`, `production label leakage`, `OCR`, `character availability`, `no post overlay` |
| 再生成判断 | `regeneration reason`, `prompt_update`, `qa_update`, `next_run_prevention` |
| 多言語化 | `multilingual_qa`, `CTA tone`, `advertising manga naturalness` |
| Squad beyond | `squad_beyond_upload_ops`, `article_uid`, `upload_external_photos`, `error_photo_data` |

## Golden Circle In Strategy Context

`WHY` は商品説明ではなく、N1の本音、葛藤、信念の穴、脳内競合、なぜ今この問題が重要なのかです。

`HOW` は、解決原理、証拠、仕組み、使用イメージ、疑いがほどける場面です。

`WHAT` は、商品、資料請求、無料相談、トライアル、確認CTAです。WHATは認知転換後に出します。

## Paradigm Shift

パラダイムシフトは「商品を知った」ではありません。

旧認知:

- どうせ自分には無理。
- もっと調べてからでいい。
- AIやツールは使えても判断はできない。
- これは売り込みだから信用できない。

新認知:

- 問題は能力不足ではなく、判断材料の見方だった。
- 今確認すれば、自分の案件でも判断できる。
- これは買わされる話ではなく、主導権を取り戻す話だ。

この転換がない漫画LPは、たとえ絵が良くてもBLOCKEDにします。

## Evidence Policy

- DProは `market_observation`。
- 商品RAGの公式情報は `source_fact` または `owned_evidence` として扱う。
- Learning RAGは `creative_hypothesis` から始め、promote後も成果証明にはしない。
- `owned_outcome` として扱えるのは、自社で検証済みかつ共有可能な成果だけ。

## Skill / Docs Responsibility

| file | responsibility |
|---|---|
| `AGENTS.md` | すべての制作で守る禁止/境界/優先順位 |
| `docs/agent_operating_doctrine.md` | 理念、評価軸、停止条件、RAG連携の正本 |
| `docs/request_templates.md` | 次回依頼時に必要な入力/成果物/ゲート |
| `manga-lp-orchestrator` Skill | production workflow、Image2、QA、Learning Event記録 |
| `gemini-manga-lp-script-prompt-director` Skill | Geminiへ送る脚本/セリフ/心理/DRM prompt |
| RAG domain docs | chunk schema、metadata、promotion、retrieval |
| runbook | Squad beyond下書き入稿など外部操作の具体手順 |

## BLOCKED Conditions

- product、marketing_strategy、marketing_knowhow、article_lp、creative_assetの主要層が不足し、N1信念転換のbriefが作れない。
- active N1、current belief、desired new cognition、final resistanceがない。
- DPro観察を成果証明として使っている。
- promotedでないLearning Eventを検索briefに混ぜている。
- Golden CircleまたはN1パラダイムシフトが欠落している。
