# Manga LP Feedback Learning Playbook

漫画LP制作で受けた具体的なオーナーFBは、その場限りの修正で終わらせず、次回の標準判断へ変換します。

## Learning Flow

1. 具体FBをそのまま記録する。
2. 何が失敗したのかを抽象ルールへ変換する。
3. 反映先を分ける。
   - `script_text`: オーナー原文として残すもの
   - `visible_text`: 画像内に出す読者向け文字
   - Image2 prompt: 生成前に防ぐ制約
   - QA: 生成後に検出するチェック
4. 直したページ、再生成理由、次回防止策を `owner_feedback_abstraction_log.md` に残す。

## Required Log Fields

```json
{
  "feedback_id": "fb-001",
  "source": "owner",
  "concrete_feedback": "セリフ1箇所なのに4コマにするの微妙",
  "abstract_rule": "page rhythm follows information density and emotional beat",
  "prompt_layer_update": "one-line emotional pages should be single_large_panel or two_beat_page",
  "qa_layer_update": "flag over-fragmented paneling when visible_text_count is low",
  "affected_outputs": ["panel_intent_map.json", "image2_prompt_pack.json"],
  "next_run_prevention": "decide page_rhythm before prompting Image2"
}
```

## Canonical Lessons From Squad beyond Manga LP

- One-line emotional pages should not be forced into four panels.
- Silent panels need a visible story job, not atmosphere alone.
- Manuscript-only quote marks and speaker labels should not leak into visible text.
- Characters, guides, and AI agents must not appear before their story entrance unless marked as foreshadowing.
- Prospect-facing direct address should respect the reader; rough internal motivation copy may need polite external CTA copy.
- Title-call and agent notice are conversion/proof blocks, not generic decorative pages.
- Multilingual versions need advertising-natural QA, not only literal translation checks.
- Squad beyond MCP upload is a separate gate from LP completion.

## QA Connection

- `panel_intent_map.json` prevents weak panel planning before generation.
- `silent_panel_intent_audit.json` catches low-intent textless panels after generation.
- `character_availability_timeline.json` catches pre-entrance character drift.
- `visible_text_normalization_report.json` catches manuscript notation leakage.
- `multilingual_comparison_qa_report.json` catches localization tone and CTA issues.
- `squad_beyond_mcp_upload_gate.json` catches auth, UID, and draft upload risks.
