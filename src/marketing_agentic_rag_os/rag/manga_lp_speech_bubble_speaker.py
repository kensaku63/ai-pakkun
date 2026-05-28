"""Speech-bubble speaker contract and audit helpers for manga LPs."""

from __future__ import annotations

import base64
import datetime as dt
import json
import mimetypes
import os
import re
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.gemini_model_policy import (
    gemini_model_for_role,
    validate_gemini_generation_model,
)

DEFAULT_GEMINI_MODEL = gemini_model_for_role("ocr_vision", env={})
GENERIC_LABELS = {"", "画像内テキスト", "吹き出し", "テキスト"}
CHARACTER_SPEAKERS = {"sato", "erika", "example_agent", "subordinate", "mystery_voice"}
NON_CHARACTER_SPEAKERS = {"narration", "title", "screen_text", "sound_effect", "cta", "system"}
STATUS_ORDER = {"PASS": 0, "REVIEW": 1, "BLOCKED": 2}


@dataclass(frozen=True)
class BubbleDraft:
    expected_speaker: str
    bubble_type: str
    tail_target: str
    inference_confidence: float
    inference_source: str


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()


def load_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def normalize_page_id(value: str) -> str:
    text = str(value or "").strip().lower().replace("page-", "").replace("page_", "")
    if text in {"title", "title_call"}:
        return "title_call"
    match = re.match(r"^([ps])0*(\d+)([a-z])?$", text)
    if match:
        return f"{match.group(1)}{int(match.group(2)):02d}{match.group(3) or ''}"
    match = re.match(r"^0*(\d+)([a-z])?$", text)
    if match:
        return f"p{int(match.group(1)):02d}{match.group(2) or ''}"
    return text


def normalize_text(value: str) -> str:
    text = str(value or "")
    text = text.replace("！", "!").replace("？", "?").replace("　", " ")
    text = re.sub(r"\s+", "", text)
    return text.strip()


def max_status(statuses: list[str]) -> str:
    if not statuses:
        return "PASS"
    return max(statuses, key=lambda status: STATUS_ORDER.get(status, 0))


def label_to_speaker_and_type(label: str) -> BubbleDraft | None:
    raw = str(label or "").strip()
    normalized = raw.replace("（モノローグ）", "").replace("(モノローグ)", "")
    label_map = {
        "佐藤": "sato",
        "エリカ": "erika",
        "デモエージェント": "example_agent",
        "部下": "subordinate",
        "謎の声": "mystery_voice",
    }
    if normalized in label_map:
        speaker = label_map[normalized]
        return BubbleDraft(
            expected_speaker=speaker,
            bubble_type="thought" if "モノローグ" in raw else "speech",
            tail_target=speaker,
            inference_confidence=0.98,
            inference_source=f"label:{raw}",
        )
    non_character_map = {
        "タイトル": ("title", "title"),
        "ナレーション": ("narration", "narration"),
        "画面内文面": ("screen_text", "screen_text"),
        "返信メール": ("screen_text", "screen_text"),
        "通知音": ("sound_effect", "sound_effect"),
        "CTA": ("cta", "cta"),
    }
    if normalized in non_character_map:
        speaker, bubble_type = non_character_map[normalized]
        return BubbleDraft(
            expected_speaker=speaker,
            bubble_type=bubble_type,
            tail_target="none",
            inference_confidence=0.98,
            inference_source=f"label:{raw}",
        )
    return None


def override_speaker(page_id: str, bubble_index: int) -> BubbleDraft | None:
    overrides: dict[tuple[str, int], BubbleDraft] = {
        ("p10a", 1): BubbleDraft("sato", "thought", "sato", 1.0, "override:v1_1_fit_check_bridge"),
        ("p10a", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_fit_check_bridge"),
        ("p11a", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:conversation_discovery"),
        ("p11a", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:conversation_discovery"),
        ("p11a", 3): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:conversation_discovery"),
        ("p12", 1): BubbleDraft("sato", "speech", "sato", 0.95, "override:opening_bridge"),
        ("p12", 2): BubbleDraft("erika", "speech", "erika", 0.9, "override:opening_bridge"),
        ("p12", 3): BubbleDraft("erika", "speech", "erika", 0.9, "override:opening_bridge"),
        ("p12a", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:conversation_discovery"),
        ("p12a", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:conversation_discovery"),
        ("p12a", 3): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:conversation_discovery"),
        ("p12b", 1): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_three_jobs"),
        ("p12b", 2): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_three_jobs"),
        ("p12b", 3): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_three_jobs"),
        ("s02b", 1): BubbleDraft("sato", "speech", "sato", 0.9, "override:reaction_learning_sequence"),
        ("s02b", 2): BubbleDraft("example_agent", "speech", "example_agent", 0.9, "override:reaction_learning_sequence"),
        ("s02b", 3): BubbleDraft("example_agent", "speech", "example_agent", 0.9, "override:reaction_learning_sequence"),
        ("p46", 1): BubbleDraft("narration", "caption", "none", 0.9, "override:caption_not_character_speech"),
        ("p54", 1): BubbleDraft("narration", "caption", "none", 0.9, "override:trial_checklist_caption"),
        ("p54", 2): BubbleDraft("narration", "caption", "none", 0.9, "override:trial_checklist_caption"),
        ("p54", 3): BubbleDraft("narration", "caption", "none", 0.9, "override:trial_checklist_caption"),
        ("s02a", 1): BubbleDraft("sato", "speech", "sato", 0.9, "override:list_tool_sequence"),
        ("s02a", 2): BubbleDraft("example_agent", "speech", "example_agent", 0.9, "override:list_tool_sequence"),
        ("s02a", 3): BubbleDraft("erika", "speech", "erika", 0.9, "override:list_tool_sequence"),
        ("s02c", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_market_observation"),
        ("s02c", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_market_observation"),
        ("s03", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_list_filter"),
        ("s03", 2): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_list_filter"),
        ("s03b", 1): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_market_temperature"),
        ("s03b", 2): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_market_temperature"),
        ("s03b", 3): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_market_temperature"),
        ("p18", 1): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_send_approval"),
        ("p18", 2): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_send_approval"),
        ("s05", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_integration_fact_safety"),
        ("s05", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_integration_fact_safety"),
        ("p20", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_human_judgment"),
        ("p20", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_human_judgment"),
        ("case_bridge", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_case_bridge"),
        ("case_bridge", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_case_bridge"),
        ("p27", 1): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_reflection_loop"),
        ("p27", 2): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_reflection_loop"),
        ("p32", 1): BubbleDraft("sato", "thought", "sato", 1.0, "override:v1_1_noise_risk"),
        ("p32", 2): BubbleDraft("sato", "thought", "sato", 1.0, "override:v1_1_noise_risk"),
        ("p32", 3): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_noise_risk"),
        ("p45", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_loss_learning"),
        ("p45", 2): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_loss_learning"),
        ("s08", 1): BubbleDraft("sato", "speech", "sato", 0.9, "override:cta_objection"),
        ("s08", 2): BubbleDraft("example_agent", "speech", "example_agent", 0.9, "override:cta_objection"),
        ("s08", 3): BubbleDraft("erika", "speech", "erika", 0.9, "override:cta_objection"),
        ("p55", 1): BubbleDraft("sato", "speech", "sato", 1.0, "override:v1_1_trial_commitment"),
        ("p55", 2): BubbleDraft("example_agent", "speech", "example_agent", 1.0, "override:v1_1_trial_commitment"),
        ("p55", 3): BubbleDraft("erika", "speech", "erika", 1.0, "override:v1_1_trial_commitment"),
        ("p58", 1): BubbleDraft("screen_text", "caption", "none", 1.0, "override:v1_1_final_cta"),
        ("p58", 2): BubbleDraft("cta", "cta", "none", 1.0, "override:v1_1_final_cta"),
        ("p58", 3): BubbleDraft("screen_text", "caption", "none", 1.0, "override:v1_1_final_cta"),
        ("p58", 4): BubbleDraft("screen_text", "caption", "none", 1.0, "override:v1_1_final_cta"),
        ("p58", 5): BubbleDraft("screen_text", "caption", "none", 1.0, "override:v1_1_final_cta"),
    }
    return overrides.get((page_id, bubble_index))


def infer_speaker(page_id: str, bubble_index: int, label: str, text: str, *, use_overrides: bool = True) -> BubbleDraft:
    page_id = normalize_page_id(page_id)
    if use_overrides:
        override = override_speaker(page_id, bubble_index)
        if override:
            return override

    label_result = label_to_speaker_and_type(label)
    if label_result:
        return label_result

    normalized_label = str(label or "").strip()
    clean = normalize_text(text)
    if normalized_label not in GENERIC_LABELS:
        return BubbleDraft("unknown", "speech", "unknown", 0.35, f"unknown_label:{normalized_label}")

    if re.search(r"AIデモエージェントです|相棒だよ|違うよ|不要だよ|するよ|だよ!|ボク|おまかせ|はーい|えへへ", clean):
        return BubbleDraft("example_agent", "speech", "example_agent", 0.82, "text_heuristic:example_agent_voice")
    if re.search(r"俺|お前|だろ|ぞ!|なのか|試したい|不安だ|見つかるか|どうするんだ|何を任せ|よし|なるほど", clean):
        return BubbleDraft("sato", "speech", "sato", 0.78, "text_heuristic:sato_voice")
    if re.search(r"来たわ|来たの|導入ナビゲーター|なの|よ。|でしょ|しなさい|逆よ|大事なの|腕なの|変えるわ|終われるわ|行きなさい", clean):
        return BubbleDraft("erika", "speech", "erika", 0.78, "text_heuristic:erika_voice")
    if re.search(r"営業知能|2日間無料確認|固定リスト営業|会社の.*資産|必要としている会社|1日目|2日目|送信前確認|上長説明材料", clean):
        return BubbleDraft("narration", "caption", "none", 0.62, "text_heuristic:caption_like")
    return BubbleDraft("unknown", "speech", "unknown", 0.25, "text_heuristic:unknown")


def iter_block_bubbles(block: dict[str, Any]) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for item in block.get("speech_bubbles_or_captions") or []:
        if isinstance(item, dict):
            text = str(item.get("text") or "").strip()
            if text:
                rows.append({"label": str(item.get("label") or "画像内テキスト"), "text": text})
        else:
            text = str(item or "").strip()
            if text:
                rows.append({"label": "画像内テキスト", "text": text})
    for cta in block.get("cta") or []:
        text = str(cta or "").strip()
        if text:
            rows.append({"label": "CTA", "text": text})
    return rows


def build_speech_bubble_contract(
    *,
    package_dir: Path,
    blocks: list[dict[str, Any]],
    run_id: str | None = None,
    use_overrides: bool = True,
) -> dict[str, Any]:
    pages: list[dict[str, Any]] = []
    for block in blocks:
        if block.get("block_type") != "manga_image_page":
            continue
        page_id = normalize_page_id(str(block.get("page_id") or ""))
        bubbles = []
        for index, row in enumerate(iter_block_bubbles(block), 1):
            draft = infer_speaker(page_id, index, row["label"], row["text"], use_overrides=use_overrides)
            expected = draft.expected_speaker
            allowed = [expected] if expected not in {"unknown"} else ["sato", "erika", "example_agent", "subordinate", "narration", "screen_text"]
            forbidden = sorted((CHARACTER_SPEAKERS | NON_CHARACTER_SPEAKERS) - set(allowed) - {"mystery_voice"})
            visual_audit_required = row["label"] != "CTA"
            bubbles.append(
                {
                    "bubble_id": f"{page_id}_b{index:02d}",
                    "bubble_order": index,
                    "expected_text": row["text"],
                    "expected_text_normalized": normalize_text(row["text"]),
                    "source_label": row["label"],
                    "expected_speaker": expected,
                    "bubble_type": draft.bubble_type,
                    "tail_target": draft.tail_target,
                    "allowed_speakers": allowed,
                    "forbidden_speakers": forbidden,
                    "emotion_intent": block.get("character_emotion_state") or "",
                    "priority": "P0" if draft.inference_confidence >= 0.9 else "P1",
                    "inference_confidence": draft.inference_confidence,
                    "inference_source": draft.inference_source,
                    "visual_audit_required": visual_audit_required,
                    "contract_status": "PASS" if draft.inference_confidence >= 0.75 else "REVIEW",
                }
            )
        pages.append(
            {
                "page_id": page_id,
                "page_order": block.get("page_order"),
                "image_file": block.get("image_file") or f"assets/pages/{page_id}.jpg",
                "source_asset": block.get("source_asset")
                or str((package_dir / "public" / "assets" / "pages" / f"{page_id}.jpg")),
                "page_role": block.get("page_role") or "",
                "speech_bubbles": bubbles,
                "contract_status": max_status([bubble["contract_status"] for bubble in bubbles]),
            }
        )
    return {
        "schema_version": "1",
        "run_id": run_id or package_dir.name,
        "generated_at": utc_now(),
        "package_dir": str(package_dir),
        "page_count": len(pages),
        "bubble_count": sum(len(page["speech_bubbles"]) for page in pages),
        "status": max_status([page["contract_status"] for page in pages]),
        "speaker_ids": sorted(CHARACTER_SPEAKERS | NON_CHARACTER_SPEAKERS | {"unknown"}),
        "pages": pages,
    }


def find_contract_page(contract: dict[str, Any], page_id: str) -> dict[str, Any] | None:
    normalized = normalize_page_id(page_id)
    for page in contract.get("pages") or []:
        if normalize_page_id(str(page.get("page_id") or "")) == normalized:
            return page
    return None


def bubble_contract_prompt(page: dict[str, Any]) -> str:
    rows = []
    for bubble in page.get("speech_bubbles") or []:
        if bubble.get("visual_audit_required") is False:
            continue
        rows.append(
            {
                "bubble_id": bubble["bubble_id"],
                "expected_text": bubble["expected_text"],
                "expected_speaker": bubble["expected_speaker"],
                "bubble_type": bubble["bubble_type"],
                "tail_target": bubble["tail_target"],
            }
        )
    return (
        "あなたは日本語漫画LPの吹き出し話者QA担当です。画像を見て、指定された各吹き出しについて、"
        "文字が入っている吹き出しのしっぽ/位置/視線/表情から、誰の発話として描かれているかを判定してください。"
        "OCRの正確さだけでなく、吹き出しが誰に接続されているかを重視してください。\n\n"
        "登場人物ID: sato=黒髪男性主人公, erika=茶髪女性ナビゲーター, example_agent=白青のAIデモエージェント, "
        "subordinate=部下, narration=ナレーション/キャプション, screen_text=画面内文面, title=タイトル, "
        "sound_effect=効果音, cta=CTA。\n\n"
        "契約:\n"
        f"{json.dumps(rows, ensure_ascii=False, indent=2)}\n\n"
        "返答はJSONのみ。形式:\n"
        "{\n"
        '  "page_id": "...",\n'
        '  "observed_bubbles": [\n'
        "    {\n"
        '      "bubble_id": "契約のbubble_id",\n'
        '      "visible_text": "画像内で読める文字",\n'
        '      "observed_speaker": "sato|erika|example_agent|subordinate|mystery_voice|narration|screen_text|title|sound_effect|cta|unknown",\n'
        '      "observed_tail_target": "sato|erika|example_agent|subordinate|mystery_voice|none|unknown",\n'
        '      "speaker_confidence": 0.0,\n'
        '      "tail_confidence": 0.0,\n'
        '      "evidence": "短い根拠"\n'
        "    }\n"
        "  ],\n"
        '  "page_notes": "短い総評"\n'
        "}\n"
    )


def parse_json_response(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = re.sub(r"^```(?:json)?\s*", "", stripped)
        stripped = re.sub(r"\s*```$", "", stripped)
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        match = re.search(r"\{[\s\S]*\}", stripped)
        if match:
            return json.loads(match.group(0))
        raise


def gemini_bubble_audit(
    *,
    image_path: Path,
    page: dict[str, Any],
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    timeout: float = 120.0,
) -> dict[str, Any]:
    model = validate_gemini_generation_model(model, source="speech_bubble_audit")
    mime_type = mimetypes.guess_type(str(image_path))[0] or "image/jpeg"
    data = base64.b64encode(image_path.read_bytes()).decode("ascii")
    payload = {
        "contents": [
            {
                "parts": [
                    {"text": bubble_contract_prompt(page)},
                    {"inline_data": {"mime_type": mime_type, "data": data}},
                ]
            }
        ],
        "generationConfig": {
            "temperature": 0,
            "response_mime_type": "application/json",
        },
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            parsed = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return {"audit_status": "error", "provider": "gemini", "model": model, "error": body[:1200]}
    except Exception as exc:  # noqa: BLE001
        return {"audit_status": "error", "provider": "gemini", "model": model, "error": f"{type(exc).__name__}: {exc}"}

    text = "\n".join(
        part.get("text", "")
        for candidate in parsed.get("candidates", [])
        for part in candidate.get("content", {}).get("parts", [])
    ).strip()
    try:
        payload = parse_json_response(text)
    except Exception as exc:  # noqa: BLE001
        return {
            "audit_status": "error",
            "provider": "gemini",
            "model": model,
            "error": f"json_parse_failed: {type(exc).__name__}: {exc}",
            "raw_text": text[:2000],
        }
    return {"audit_status": "ok", "provider": "gemini", "model": model, "raw": payload}


def text_matches(expected: str, observed: str) -> bool:
    expected_norm = normalize_text(expected)
    observed_norm = normalize_text(observed)
    if not expected_norm:
        return True
    return expected_norm in observed_norm or observed_norm in expected_norm


def evaluate_observed_page(page: dict[str, Any], observed: dict[str, Any]) -> dict[str, Any]:
    observed_by_id = {
        str(row.get("bubble_id") or ""): row
        for row in observed.get("observed_bubbles") or []
        if isinstance(row, dict)
    }
    findings = []
    rows = []
    for bubble in page.get("speech_bubbles") or []:
        bubble_id = bubble["bubble_id"]
        observed_row = observed_by_id.get(bubble_id)
        expected_speaker = bubble.get("expected_speaker") or "unknown"
        expected_tail = bubble.get("tail_target") or "unknown"
        row_findings = []
        status = "PASS"
        if bubble.get("visual_audit_required") is False:
            row_findings.append(
                {
                    "severity": "info",
                    "issue": "visual_audit_skipped",
                    "detail": "This CTA/caption is handled outside image speaker-tail QA.",
                }
            )
        elif not observed_row:
            status = "BLOCKED"
            row_findings.append({"severity": "critical", "issue": "bubble_missing", "detail": "Gemini did not return this bubble."})
        else:
            visible_text = str(observed_row.get("visible_text") or "")
            observed_speaker = str(observed_row.get("observed_speaker") or "unknown")
            observed_tail = str(observed_row.get("observed_tail_target") or "unknown")
            speaker_confidence = float(observed_row.get("speaker_confidence") or 0)
            tail_confidence = float(observed_row.get("tail_confidence") or 0)
            if not text_matches(str(bubble.get("expected_text") or ""), visible_text):
                status = "REVIEW"
                row_findings.append({"severity": "warning", "issue": "text_match_uncertain", "detail": visible_text})
            if float(bubble.get("inference_confidence") or 0) < 0.75:
                status = max_status([status, "REVIEW"])
                row_findings.append({"severity": "warning", "issue": "contract_low_confidence", "detail": bubble.get("inference_source")})
            if expected_speaker not in {"unknown", *NON_CHARACTER_SPEAKERS}:
                if expected_speaker == "mystery_voice" and observed_speaker == "unknown":
                    status = max_status([status, "REVIEW"])
                    row_findings.append(
                        {
                            "severity": "warning",
                            "issue": "mystery_voice_observed_as_unknown",
                            "detail": observed_row.get("evidence"),
                        }
                    )
                elif observed_speaker != expected_speaker and speaker_confidence >= 0.65:
                    status = "BLOCKED"
                    row_findings.append(
                        {
                            "severity": "critical",
                            "issue": "speaker_mismatch",
                            "expected": expected_speaker,
                            "observed": observed_speaker,
                            "confidence": speaker_confidence,
                        }
                    )
                elif speaker_confidence < 0.65:
                    status = max_status([status, "REVIEW"])
                    row_findings.append({"severity": "warning", "issue": "speaker_low_confidence", "confidence": speaker_confidence})
            if expected_tail not in {"unknown", "none"}:
                if expected_tail == "mystery_voice" and observed_tail == "unknown":
                    status = max_status([status, "REVIEW"])
                    row_findings.append(
                        {
                            "severity": "warning",
                            "issue": "mystery_voice_tail_observed_as_unknown",
                            "detail": observed_row.get("evidence"),
                        }
                    )
                elif (
                    observed_tail == "none"
                    and observed_speaker == expected_speaker
                    and speaker_confidence >= 0.85
                ):
                    status = max_status([status, "REVIEW"])
                    row_findings.append(
                        {
                            "severity": "warning",
                            "issue": "tail_missing_but_speaker_clear",
                            "detail": observed_row.get("evidence"),
                        }
                    )
                elif observed_tail != expected_tail and tail_confidence >= 0.65:
                    status = "BLOCKED"
                    row_findings.append(
                        {
                            "severity": "critical",
                            "issue": "tail_target_mismatch",
                            "expected": expected_tail,
                            "observed": observed_tail,
                            "confidence": tail_confidence,
                        }
                    )
                elif tail_confidence < 0.65:
                    status = max_status([status, "REVIEW"])
                    row_findings.append({"severity": "warning", "issue": "tail_low_confidence", "confidence": tail_confidence})
        rows.append({"bubble_id": bubble_id, "status": status, "contract": bubble, "observed": observed_row, "findings": row_findings})
        findings.extend({"bubble_id": bubble_id, **finding} for finding in row_findings)
    return {
        "page_id": page.get("page_id"),
        "status": max_status([row["status"] for row in rows]),
        "findings": findings,
        "bubbles": rows,
        "page_notes": observed.get("page_notes") or "",
    }


def build_refine_plan(audit: dict[str, Any]) -> dict[str, Any]:
    blocked = []
    review = []
    for page in audit.get("pages") or []:
        if page.get("status") == "BLOCKED":
            blocked.append(page.get("page_id"))
        elif page.get("status") == "REVIEW":
            review.append(page.get("page_id"))
    return {
        "status": "BLOCKED" if blocked else "REVIEW" if review else "PASS",
        "generated_at": utc_now(),
        "blocked_pages": blocked,
        "review_pages": review,
        "image2_regeneration_pages": blocked,
        "policy": "Regenerate only BLOCKED pages. REVIEW pages require human/model confirmation before automatic regeneration.",
    }


def audit_contract_pages(
    *,
    contract: dict[str, Any],
    package_dir: Path,
    api_key: str,
    model: str = DEFAULT_GEMINI_MODEL,
    only_pages: set[str] | None = None,
    max_pages: int = 0,
    sleep_seconds: float = 0.0,
    force_cached_rows: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rows = []
    selected = []
    only_normalized = {normalize_page_id(page_id) for page_id in (only_pages or set())}
    for page in contract.get("pages") or []:
        page_id = normalize_page_id(str(page.get("page_id") or ""))
        if only_normalized and page_id not in only_normalized:
            continue
        selected.append(page)
    if max_pages > 0:
        selected = selected[:max_pages]

    cached = force_cached_rows or {}
    for index, page in enumerate(selected, 1):
        page_id = normalize_page_id(str(page.get("page_id") or ""))
        visual_bubbles = [bubble for bubble in page.get("speech_bubbles") or [] if bubble.get("visual_audit_required") is not False]
        if not visual_bubbles:
            rows.append(
                {
                    "page_id": page_id,
                    "status": "PASS",
                    "audit_status": "no_speech_bubbles",
                    "findings": [],
                    "bubbles": [],
                }
            )
            print(f"[speech-bubble-audit] {index}/{len(selected)} {page_id}: PASS", flush=True)
            continue
        image_file = page.get("image_file") or f"assets/pages/{page_id}.jpg"
        image_path = package_dir / "public" / image_file
        if not image_path.exists():
            rows.append(
                {
                    "page_id": page_id,
                    "status": "BLOCKED",
                    "audit_status": "missing_image",
                    "findings": [{"severity": "critical", "issue": "missing_image", "detail": str(image_path)}],
                    "bubbles": [],
                }
            )
            continue
        raw = cached.get(page_id)
        if raw is None:
            gemini = gemini_bubble_audit(image_path=image_path, page=page, api_key=api_key, model=model)
            raw = gemini
        if raw.get("audit_status") != "ok":
            rows.append(
                {
                    "page_id": page_id,
                    "status": "REVIEW",
                    "audit_status": raw.get("audit_status"),
                    "provider": raw.get("provider"),
                    "model": raw.get("model"),
                    "error": raw.get("error"),
                    "findings": [{"severity": "warning", "issue": "audit_error", "detail": raw.get("error")}],
                    "bubbles": [],
                }
            )
        else:
            evaluated = evaluate_observed_page(page, raw.get("raw") or {})
            rows.append({**evaluated, "audit_status": "ok", "provider": raw.get("provider"), "model": raw.get("model")})
        print(f"[speech-bubble-audit] {index}/{len(selected)} {page_id}: {rows[-1]['status']}", flush=True)
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)
    return {
        "schema_version": "1",
        "run_id": contract.get("run_id"),
        "generated_at": utc_now(),
        "provider": "gemini",
        "model": model,
        "status": max_status([row["status"] for row in rows]),
        "page_count": len(rows),
        "status_counts": {status: sum(1 for row in rows if row.get("status") == status) for status in ("PASS", "REVIEW", "BLOCKED")},
        "pages": rows,
    }


def api_key_present() -> bool:
    return any(value for name, value in os.environ.items() if name == "GEMINI_API_KEY" or name.startswith("GEMINI_API_KEY_"))
