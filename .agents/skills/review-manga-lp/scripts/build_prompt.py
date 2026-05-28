#!/usr/bin/env python3
"""Build a copy-pasteable Gemini feedback prompt for manga LPs.

This script reads local strategy/script artifacts, performs light redaction,
and writes a standalone prompt. It does not call external APIs.
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable


SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|secret|token|credential|password)\s*[:=]\s*['\"]?[^'\"\s]+"),
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_\-]{20,}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z\-]{20,}"),
    re.compile(r"(?i)bearer\s+[A-Za-z0-9_\-.]{20,}"),
]

RAW_URL_PATTERN = re.compile(r"https?://[^\s)>\"]+")
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_PATTERN = re.compile(r"(?<!\d)(?:0\d{1,4}[- ]?\d{1,4}[- ]?\d{3,4})(?!\d)")


STRATEGY_CANDIDATES = [
    "n1_concept_hypothesis.json",
    "manga_lp_rag_brief.md",
    "evidence_map.md",
    "missing_info.md",
    "final_decision.md",
    "project_self_review.md",
    "manga_lp_orchestration_v1/manga_lp_strategy_v1.md",
    "manga_lp_orchestration_v1/qa_review.md",
    "manga_lp_gal_logline_v3_20260517/logline_and_character_v3.md",
    "manga_lp_gal_logline_v3_20260517/character_bible_gal_v3.md",
    "manga_lp_gal_logline_v3_20260517/script_qa_gal_v3.md",
    "manga_lp_gal_logline_v3_20260517/final_decision_gal_v3.md",
    "manga_lp_rewrite_v2_6000ocr_20260517/manga_lp_rewrite_v2_strategy.md",
    "manga_lp_rewrite_v2_6000ocr_20260517/script_qa_v2.md",
]

SCRIPT_CANDIDATES = [
    "manga_lp_gal_logline_v3_20260517/manga_lp_script_gal_v3_from_gemini.md",
    "manga_lp_gal_logline_v3_20260517/image2_prompt_pack_gal_v3.json",
    "manga_lp_rewrite_v2_6000ocr_20260517/manga_lp_script_v2_from_gemini.md",
    "manga_lp_rewrite_v2_6000ocr_20260517/image2_prompt_pack_v2.json",
    "manga_lp_orchestration_v1/manga_lp_script_v1.md",
    "manga_lp_orchestration_v1/image2_prompt_pack_from_gemini_v3.json",
]


def redact(text: str) -> str:
    redacted = text
    for pattern in SECRET_PATTERNS:
        redacted = pattern.sub("[redacted_secret]", redacted)
    redacted = RAW_URL_PATTERN.sub("[url_redacted]", redacted)
    redacted = EMAIL_PATTERN.sub("[email_redacted]", redacted)
    redacted = PHONE_PATTERN.sub("[phone_redacted]", redacted)
    return redacted


def read_text(path: Path, max_chars: int) -> str:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        return f"[read_error: {exc}]"
    text = redact(text)
    if len(text) > max_chars:
        return text[:max_chars] + f"\n\n[truncated: {len(text) - max_chars} chars omitted]"
    return text


def safe_json_load(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return None


def find_existing(base: Path, candidates: Iterable[str]) -> list[Path]:
    found: list[Path] = []
    for rel in candidates:
        path = base / rel
        if path.exists() and path.is_file():
            found.append(path)
    return found


def find_latest_run_files(run_dir: Path | None) -> list[Path]:
    if not run_dir or not run_dir.exists():
        return []
    names = [
        "image2_prompt_pack.json",
        "image2_prompt_pack_gal_v3.json",
        "panel_manifest.json",
        "qa-report.md",
        "final_decision.md",
        "generated-image-ocr.json",
        "ocr_text_by_page.json",
        "image_ocr_full_transcript.md",
    ]
    return [run_dir / name for name in names if (run_dir / name).exists()]


def compact_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return " / ".join(compact_value(item) for item in value if item is not None)
    if isinstance(value, dict):
        preferred_keys = [
            "text",
            "expected_text",
            "dialogue",
            "visible_text",
            "script_text",
            "copy",
            "line",
            "label",
            "value",
        ]
        for key in preferred_keys:
            if key in value:
                return compact_value(value[key])
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def iter_pages_from_json(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, dict):
        for key in [
            "pages",
            "full_script",
            "panels",
            "image_prompts",
            "prompt_pack",
            "items",
            "assets",
        ]:
            if key in data and isinstance(data[key], list):
                return [item for item in data[key] if isinstance(item, dict)]
        if "script" in data and isinstance(data["script"], list):
            return [item for item in data["script"] if isinstance(item, dict)]
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    return []


def extract_script_from_json(path: Path) -> str:
    data = safe_json_load(path)
    if data is None:
        return ""
    pages = iter_pages_from_json(data)
    if not pages:
        return redact(json.dumps(data, ensure_ascii=False, indent=2)[:30000])

    lines = [f"# Script extracted from {path.name}"]
    for idx, page in enumerate(pages, start=1):
        page_id = page.get("page_id") or page.get("id") or page.get("asset_id") or f"page_{idx:02d}"
        role = page.get("page_role") or page.get("role") or page.get("intent_label") or ""
        rhythm = page.get("page_rhythm") or page.get("rhythm") or ""
        scene = page.get("scene") or page.get("visual_prompt") or page.get("prompt") or page.get("image_prompt") or ""
        visible = (
            page.get("visible_text")
            or page.get("expected_visible_text")
            or page.get("image_text")
            or page.get("reader_visible_text")
            or ""
        )
        dialogue = page.get("dialogue") or page.get("speech_bubbles") or page.get("script_text") or ""
        belief = page.get("belief_shift") or page.get("reader_state_delta") or page.get("paradigm_shift_after") or ""
        objection = page.get("objection_handled") or ""
        evidence = page.get("evidence_id") or page.get("evidence_ids") or ""
        lines.extend(
            [
                "",
                f"## {page_id}",
                f"- page_role: {compact_value(role)}",
                f"- page_rhythm: {compact_value(rhythm)}",
                f"- scene: {compact_value(scene)}",
                f"- visible_text: {compact_value(visible)}",
                f"- dialogue: {compact_value(dialogue)}",
                f"- belief_shift: {compact_value(belief)}",
                f"- objection_handled: {compact_value(objection)}",
                f"- evidence_id: {compact_value(evidence)}",
            ]
        )
    return redact("\n".join(lines))


def read_script(path: Path, max_chars: int) -> str:
    if path.suffix.lower() == ".json":
        extracted = extract_script_from_json(path)
        if extracted:
            if len(extracted) > max_chars:
                return extracted[:max_chars] + f"\n\n[truncated: {len(extracted) - max_chars} chars omitted]"
            return extracted
    return read_text(path, max_chars)


def section(title: str, body: str) -> str:
    body = body.strip()
    if not body:
        body = "[no available source]"
    return f"## {title}\n\n{body}\n"


def build_source_bundle(paths: list[Path], project_dir: Path, max_chars: int) -> str:
    chunks: list[str] = []
    per_file_chars = max(2000, max_chars // max(1, len(paths)))
    for path in paths:
        label = path.relative_to(project_dir) if path.is_relative_to(project_dir) else path
        chunks.append(f"### {label}\n\n{read_text(path, per_file_chars)}")
    return "\n\n".join(chunks)


def build_prompt(
    project_dir: Path,
    run_dir: Path | None,
    script_path: Path | None,
    title: str,
    max_source_chars: int,
) -> str:
    strategy_paths = find_existing(project_dir, STRATEGY_CANDIDATES)
    run_paths = find_latest_run_files(run_dir)

    if script_path:
        canonical_script_path = script_path
    else:
        candidates = find_existing(project_dir, SCRIPT_CANDIDATES)
        prompt_pack_from_run = [path for path in run_paths if path.name.startswith("image2_prompt_pack")]
        candidates = prompt_pack_from_run + candidates
        canonical_script_path = candidates[0] if candidates else None

    strategy_bundle = build_source_bundle(strategy_paths, project_dir, max_source_chars)
    run_bundle = build_source_bundle(run_paths, project_dir, max_source_chars // 2) if run_paths else ""
    script_bundle = (
        read_script(canonical_script_path, max_source_chars * 3)
        if canonical_script_path
        else "[canonical script/dialogue source was not found]"
    )

    source_list = "\n".join(
        f"- {path}" for path in [*strategy_paths, *(run_paths or []), *([canonical_script_path] if canonical_script_path else [])]
    )
    if not source_list:
        source_list = "- [no files found]"

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    review_target_body = (
        f"- generated_at: {generated_at}\n"
        f"- project_dir: {project_dir}\n"
        f"- run_dir: {run_dir or '[not specified]'}\n"
        f"- canonical_script_source: {canonical_script_path or '[not found]'}\n\n"
        f"### 使用ソース\n{source_list}"
    )
    important_review_body = """この順番で見てください。

0. 一番大事: セリフが面白く、キャラが立ち、読者を次ページへ進ませるか
   - セリフが説明ではなく、キャラクターの欲望/焦り/癖/関係性から出ているか
   - ギャグ、間、ツッコミ、驚き、余韻があり、漫画として読み進めたくなるか
   - そのセリフを消したらページの感情や信念変化が弱くなるか
   - キャラの声がページごとに一貫しているか
   - そのまま吹き出しに入れて成立する短さ、リズム、口語感があるか
   - 1ページ内で2-3ラリー進むページと、1セリフだけで刺すページの使い分けができているか

1. N1が具体的か
   - 読者は誰か
   - 現在信念は何か
   - 信念の穴は何か
   - 脳内競合は何か
   - 購買/申込を止める不安は何か
   - CTA直前の最後の抵抗は何か

2. 新認知が強いか
   - 漫画を読む前後で読者の認識がどう変わるか
   - その認識変化は、今回のCTAを押す理由に直結しているか
   - ただの商品説明やノウハウ講義で終わっていないか
   - 旧認知 -> 違和感 -> 反論 -> 再定義 -> 判断材料 -> 安心CTA の流れがあるか

3. コアコンピタンス/USPが伝わっているか
   - 競合/類似オファーと何が違うか
   - 商品の強みが、権威表現だけではなくシーンと会話で伝わるか
   - 商品教育が、目次・誤解・反論・実感を通して自然に進むか

4. セールスライティングとして成立しているか
   - WHY -> HOW -> WHAT の順番になっているか
   - 1ページごとに信念、感情、疑問、反論、CTA準備が進んでいるか
   - CTAの前に、N1の最後の不安や登録/相談/購入への警戒が処理されているか

5. セリフ/visible_textが全部機能しているか
   - 全ページのセリフを見て、弱い行、説明臭い行、一般論っぽい行、キャラが死んでいる行を指摘してください
   - 良い行はなぜ良いかも短く残してください
   - 改善が必要な行は、書き換え方の方向性を出してください

6. 漫画として面白いか
   - ログラインが読みたくなる物語の約束になっているか
   - 主人公が能動的に葛藤し、変化しているか
   - ガイドキャラが「説明役」ではなく、魅力・癖・矛盾・記憶に残る声を持っているか
   - 構成に導入、事件、反転、実演、伏線、回収、感情の山があるか
   - 各ページ末尾に次を読みたくなるフックがあるか
   - ノウハウが箇条書きではなく、会話・事件・実演としてドラマ化されているか

7. 場面転換とページリズムが明確か
   - 現在/数ヶ月前/ピンチ/メンター/商品遭遇/覚醒/現在回収/CTAの切り替わりが読者に伝わるか
   - 70-80ページ構成の場合も、重要シーンを薄く引き伸ばさず、統合すべきページは統合できているか
   - 1ページまるごと使うべき名台詞、大感情、反転がどこか

8. demo_offer/家賃/無料動画書籍案件の場合のCV整合性
   - 主CVがLINEで無料動画書籍を受け取ることになっているか
   - 家を買わせる、ローン申請、面談予約が主目的にすり替わっていないか
   - LINE不安処理が「動画だけ見て終わってOK。相談は希望者だけ。」の範囲に収まっているか
   - 「営業しません」「電話は来ません」など未確認の断定を入れていないか
"""
    safety_body = """- APIキー、credential、個人情報、クライアント機密、未許諾口コミの原文、rawフォームURLは使わないでください。
- DProや競合LP/広告は market_observation として扱い、売上/CVR/CPA/No.1/成果保証の証明にしないでください。
- 口コミやSNS投稿は、許可がない限り原文引用・実名利用しない前提で見てください。
- 根拠があること、仮説、missing infoを分けてください。
- 未確認の価格、日程、空席、返金条件、申込条件、連絡有無、成果、適用条件は断定しないでください。
- 漫画LPの重要コピー、セリフ、CTA、画像内文字はImage2生成画像の中に入れる前提です。後からHTML/CSS/Pillow/SVG/canvasで説得コピーを足す前提の改善案は出さないでください。
- 不動産/家賃/住宅ローン/資産性を扱う場合は、誰でも買える、必ず得する、ローンが通る、賃貸は損、買えば資産になる、NISAより確実、営業しません、電話は来ません、といった未確認断定を避けてください。
- LINE不安を処理する場合は、根拠がなければ「動画だけ見て終わってOK。相談は希望者だけ。」程度に留め、後続相談導線と矛盾させないでください。
"""
    output_format_body = """以下の形式で返してください。

## 1. 総合判定
- PASS / REVIEW / BLOCKED
- 1行結論
- もっと売れる漫画LPにする最大ボトルネック

## 2. マーケ戦略診断
| 観点 | 評価 1-5 | 診断 | 具体ページ/セリフ | 改善方向 |
|---|---:|---|---|---|
| N1具体性 |  |  |  |  |
| 現在信念/信念の穴 |  |  |  |  |
| 新認知 |  |  |  |  |
| コアコンピタンス |  |  |  |  |
| USP |  |  |  |  |
| WHY->HOW->WHAT |  |  |  |  |
| CTA抵抗処理 |  |  |  |  |

## 3. 漫画としての面白さ診断
- ログラインは強いか
- 導入で続きを読みたくなるか
- 主人公の葛藤/欲望/変化はあるか
- ガイドキャラの魅力、話し方、癖、記憶に残る点はあるか
- ギャグ、ツッコミ、反転、意外性、余韻はあるか
- 伏線と回収は効いているか
- 講座説明やノウハウ講義に寄りすぎていないか
- 漫画として一番退屈なページ/一番面白いページはどこか

## 4. N1と新認知のズレ
- 読者が「自分のことだ」と思える点
- まだ他人事になりそうな点
- 新認知が刺さる/弱い理由
- さらに強くするなら追加すべき事件・セリフ・証拠

## 5. コアコンピタンス/USPレビュー
- 今見えているUSP
- 見えにくいUSP
- 競合/類似オファーと混同されるリスク
- 1ページで伝えるなら何を残し、何を捨てるべきか

## 6. キャラクター/構成/伏線レビュー
- 主人公の魅力と弱さ
- ガイドキャラの魅力と話し方
- キャラ同士の関係性/掛け合い
- 主人公の癖、矛盾、愛される欠点、能動性
- 場面転換の分かりやすさ
- 2-3ラリーで展開するページと、1セリフ大ゴマの使い分け
- 伏線として残すべき要素
- 回収が弱い要素
- 追加すると面白くなる事件/小道具/反復ギャグ/決め台詞

## 7. ページ別レビュー
全ページを見てください。

| page_id | 漫画としての面白さ | 役割は明確か | 信念変化 | セリフの強さ | 問題 | 修正指示 |
|---|---|---|---|---|---|---|

## 8. 最重要: セリフ/visible_text 全行レビュー
ここが一番大事です。重要行は必ず拾ってください。弱い行、一般論っぽい行、説明臭い行、キャラが薄い行、漫画として面白くない行、CVに寄与しない行を優先して指摘してください。

| page_id | 現在の行 | 判定 KEEP/REWRITE/CUT | セリフとしての問題 | マーケ上の問題 | 書き換え方向 |
|---|---|---|---|---|---|

## 9. セールスライティング改善
- 冒頭3ページ
- 中盤の新認知
- 証拠/実演パート
- 反論処理
- CTA直前
- ラスト

## 10. 安全性/根拠不足claim
- 根拠不足の主張
- 仮説として扱うべき主張
- 公開前に確認すべき情報
- 使わない方がよい表現

## 11. 最優先修正Top10
優先度順に、何を、なぜ、どう直すかを書いてください。

## 12. 次にGemini/Codexへ投げる再生成プロンプト
セリフ、キャラクター、構成、伏線、セールス導線を直すための、コピペ可能な短い依頼プロンプトを作ってください。
"""

    return f'''# {title}

以下は、漫画LPをGeminiにマーケ戦略と漫画脚本の両面からフィードバックしてもらうための依頼プロンプトです。

---

あなたは、トップクラスのCMO、ダイレクトレスポンスのセールスライター、漫画LPの脚本編集者、N1リサーチャー、漫画の台詞回しに強い脚本ドクターとして振る舞ってください。

目的は、この漫画LPがマーケティング戦略を正しく反映しているか、かつ漫画として本当に面白いかを診断し、売れる方向にブラッシュアップすることです。一番大事なのはセリフです。セリフがキャラを立て、感情を動かし、商品理解を深め、読者を次ページへ進ませ、最後にCTAしたくなる流れを作れているかを最優先で見てください。

内部推論を長く出す必要はありません。判断、理由、ページ/セリフ単位の根拠、改善指示を実務ログとして出してください。

{section("レビュー対象", review_target_body)}

{section("最重要レビュー観点", important_review_body)}

{section("安全境界", safety_body)}

{section("戦略/RAG前提", strategy_bundle)}

{section("生成済みラン/OCR/QA参考", run_bundle)}

{section("全セリフ・visible_text・ページ構成", script_bundle)}

{section("出力形式", output_format_body)}
'''


def build_next_session_brushup_prompt(
    project_dir: Path,
    run_dir: Path | None,
    script_path: Path | None,
    title: str,
    max_source_chars: int,
    version_label: str,
    next_dir: Path | None,
    include_cta_continuation: bool,
    include_banner_followup: bool,
) -> str:
    """Build a versioned handoff prompt for the next manga LP finishing session."""

    strategy_paths = find_existing(project_dir, STRATEGY_CANDIDATES)
    run_paths = find_latest_run_files(run_dir)

    if script_path:
        canonical_script_path = script_path
    else:
        candidates = find_existing(project_dir, SCRIPT_CANDIDATES)
        prompt_pack_from_run = [path for path in run_paths if path.name.startswith("image2_prompt_pack")]
        candidates = prompt_pack_from_run + candidates
        canonical_script_path = candidates[0] if candidates else None

    strategy_bundle = build_source_bundle(strategy_paths, project_dir, max_source_chars)
    run_bundle = build_source_bundle(run_paths, project_dir, max_source_chars // 2) if run_paths else ""
    script_bundle = (
        read_script(canonical_script_path, max_source_chars * 3)
        if canonical_script_path
        else "[canonical script/dialogue source was not found]"
    )

    next_dir_text = str(next_dir.expanduser().resolve()) if next_dir else "[次版ディレクトリを作成して明記]"
    cta_section = """
## CTA設計

- CTAは現行offer/funnelに合わせて自然に配置してください
- CTAは命令ではなく、読者の未完了感を回収する流れにしてください
- CTA直前の最後の抵抗を明記し、その抵抗が解けてからCTAに進めてください
"""

    if include_cta_continuation:
        cta_section = """
## CTA設計

- CTAは2-3箇所に自然に配置してください
- CTAを押した後にも漫画の続きを置いてください
- CTA後は、まず興味を持ってくれたことへのお礼を伝えてください
- その後、offerに合う2つの選択肢を出してください
- 例（面談/資料請求funnelの場合のみ）: `面談予約（推奨）` と `まず資料だけ受け取る`
- サンクスタグを埋め込めるplaceholderを用意してください
"""

    artifact_lines = [
        f"- `work_order_{version_label.replace('.', '_')}.md`",
        f"- `rag_search_pack_{version_label.replace('.', '_')}.json`",
        "- `agent_wall_bounce_reviews.md`",
        "- `n1_resistance_map.json`",
        "- `new_cognition_sequence_map.json`",
        f"- `revised_storyboard_{version_label.replace('.', '_')}.json`",
        "- `dialogue_refinement_plan.json`",
        f"- `image2_regeneration_prompt_pack_{version_label.replace('.', '_')}.json`",
    ]
    if include_cta_continuation:
        artifact_lines.extend(
            [
                "- `cta_extension_manga_flow.json`",
                "- `html_cta_flow_spec.md`",
            ]
        )
    if include_banner_followup:
        artifact_lines.extend(
            [
                "- `banner_hypothesis_matrix_10.json`",
                "- `banner_prompt_pack_10.json`",
            ]
        )
    artifacts_section = "\n".join(artifact_lines)

    banner_section = """
## バナー制作への接続

漫画LPのver仕上げ方針が固まったら、最初に入稿する想定のバナー広告を10本設計してください。

- 10本すべてに仮説を持たせる
- 5本は漫画LPの世界観を活かした漫画っぽいバナー
- 5本は王道の商品/Offer訴求バナー
- キャラクター/マスコット/公式視覚資産が案件の正本なら `character_asset_policy=required` とし、no-character案を完了扱いにしない
- 各案に `N1心理`、`現在信念`、`信念の穴`、`脳内競合`、`刺さる新認知`、`CTA意図`、`クリエイティブ仮説`、`成功/失敗の判定ポイント` を付ける
""" if include_banner_followup else ""

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return f"""# {title}

以下を次セッションの最初にそのまま貼ってください。これは単なるレビュー依頼ではなく、現行漫画LPをRAG最大活用で `{version_label}` として仕上げるための制作開始プロンプトです。

---

現行漫画LPを、既存版の上書きではなく **{version_label}** として制作してください。

## 前提

- generated_at: {generated_at}
- previous_version_source_dir: `{project_dir}`
- current_run_or_qa_dir: `{run_dir or "[not specified]"}`
- canonical_script_source: `{canonical_script_path or "[not found]"}`
- next_version_output_dir: `{next_dir_text}`

既存版は上書きしないでください。まずroot/repo `AGENTS.md`、関連 `SKILL.md`、`docs/agent_operating_doctrine.md` を読み、漫画LP制作OSとImage2/no-post-overlay/secret hygieneに従ってください。

## 最初にRAG/既存成果物から確認すること

- 全ページOCR
- 現行ストーリー構造
- CTA位置とCTA直前の抵抗処理
- キャラクター/ガイド役の登場、魅力、役割
- N1心理、現在信念、信念の穴、脳内競合、無料でも迷う理由
- 新認知の流れと、どこで認知が反転するか
- 権威性、証拠、実演、メカニズムの不足
- セリフの弱さ、説明臭さ、キャラ声の薄さ、ページ送りの弱さ

## 召喚する壁打ちエージェント

以下3組の観点を必ず分けて壁打ちしてください。

1. **心が動く脚本家 x 漫画家**
   - 感情曲線、キャラクターの魅力、読み進めたくなる展開、セリフの自然さ、漫画としての面白さ、ページ追加案を見る

2. **セールスライター x マーケター**
   - 新認知の連続性、権威性、証拠、ベネフィット訴求、CTAへ進む必然性、CTA設計、購買抵抗解除を見る

3. **N1の代弁者 x 購買抵抗破壊者**
   - N1の現在信念、信念の穴、脳内競合、CTAしない理由、無料でも迷う心理、最後の一押しを見る

## {version_label}で実現したいこと

- 商品/キャラクター/ガイド役の魅力が最大限伝わる
- N1が「これは自分の話だ」と受け取れる
- 旧信念から新認知への変化がページ単位で連続する
- 権威性、証拠、メカニズムが押し売りでなく物語に溶ける
- 読んでいてワクワクし、ページ追加も恐れず、漫画として面白い
- セリフを徹底的に磨き、説明ではなくキャラの欲望/焦り/癖/関係性から出る言葉にする
- 読後に「知らないまま次へ進むのは嫌だから、まず確認したい」と自然に感じる

{cta_section}

## 成果物

次版ディレクトリに、最低限以下を作成してください。

{artifacts_section}

{banner_section}
## 検証

- 既存版との差分を明記する
- 新認知がページ単位で連続しているか確認する
- CTA直前の抵抗処理があるか確認する
- キャラクター/ガイド役の魅力が弱くなっていないか確認する
- N1が「知らないまま次へ進むのは嫌だから、まず確認したい」と感じる構造か確認する
- 漫画として読みにくいページ、説明過多のページ、感情が動かないページを洗い出す
- 生成後はOCR、キャラ一貫性、文字可読性、禁則表現、秘密情報混入をチェックする

## 安全境界

- APIキー、credential、個人情報、会社名、請求情報、token付きURLは出力しない
- DPro/競合/市場観察は `market_observation` であり、売上/CVR/No.1/成果保証の証明にしない
- 重要コピー、セリフ、CTA、画像内文字はImage2生成物の中に入れる前提。後からHTML/CSS/Pillow/SVG/canvasで説得コピーを足す前提にはしない
- RAG再投入、広告入稿、公開操作は明示依頼があるまで行わない

まずは既存RAG/成果物を検索し、{version_label}制作計画と改修方針を出したうえで、制作に入ってください。

---

## 参考ソース抜粋

### 戦略/RAG前提

{strategy_bundle or "[no strategy sources found]"}

### 生成済みラン/OCR/QA参考

{run_bundle or "[no run/OCR/QA sources found]"}

### 全セリフ・visible_text・ページ構成

{script_bundle}
"""


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-dir", required=True, type=Path)
    parser.add_argument("--run-dir", type=Path)
    parser.add_argument("--script-path", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--title", default="Gemini漫画LPフィードバック依頼プロンプト")
    parser.add_argument("--max-source-chars", type=int, default=12000)
    parser.add_argument("--prompt-kind", choices=["review", "next-session-brushup"], default="review")
    parser.add_argument("--version-label", default="ver1.2")
    parser.add_argument("--next-dir", type=Path)
    parser.add_argument("--include-cta-continuation", action="store_true")
    parser.add_argument("--include-banner-followup", action="store_true")
    parser.add_argument("--skip-banner-followup", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    project_dir = args.project_dir.expanduser().resolve()
    run_dir = args.run_dir.expanduser().resolve() if args.run_dir else None
    script_path = args.script_path.expanduser().resolve() if args.script_path else None
    if args.prompt_kind == "next-session-brushup":
        prompt = build_next_session_brushup_prompt(
            project_dir,
            run_dir,
            script_path,
            args.title,
            args.max_source_chars,
            args.version_label,
            args.next_dir,
            args.include_cta_continuation,
            args.include_banner_followup and not args.skip_banner_followup,
        )
    else:
        prompt = build_prompt(project_dir, run_dir, script_path, args.title, args.max_source_chars)

    if args.out:
        out_path = args.out.expanduser().resolve()
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(prompt, encoding="utf-8")
        print(out_path)
    else:
        print(prompt)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
