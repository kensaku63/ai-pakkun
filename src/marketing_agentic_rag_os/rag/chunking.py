"""Marketing-unit chunking for local text, markdown, and HTML sources."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from json import JSONDecodeError
import json
from typing import Any


@dataclass(frozen=True)
class MarketingChunk:
    text: str
    chunk_type: str
    domain: str
    modality: str = "text"
    metadata: dict[str, Any] = field(default_factory=dict)
    evidence_refs: dict[str, Any] = field(default_factory=dict)


CTA_KEYWORDS = ("start", "buy", "apply", "申し込", "購入", "無料", "相談", "登録")
PROOF_KEYWORDS = ("proof", "users report", "実績", "証拠", "口コミ", "導入", "事例")
OFFER_KEYWORDS = ("特典", "限定", "discount", "返金", "保証")
FAQ_KEYWORDS = ("faq", "よくある")
TESTIMONIAL_KEYWORDS = ("声", "review", "testimonial", "口コミ")
COMPARISON_KEYWORDS = ("compare", "comparison", "vs", "比較")
PRODUCT_KEYWORDS = ("product", "mechanism", "feature", "benefit", "商品", "機能", "特徴")
PROBLEM_KEYWORDS = ("problem", "課題", "悩み", "困って", "うまくいか", "伸びない", "反応が悪い")
EMPATHY_KEYWORDS = ("empathy", "わかります", "ありませんか", "感じて", "不安", "忙しい", "つらい")
FEAR_KEYWORDS = ("fear", "warning", "risk", "損", "危険", "失敗", "手遅れ", "読みにくい")
PARADIGM_SHIFT_KEYWORDS = ("paradigm", "belief shift", "実は", "ではなく", "原因は", "本当の理由")
ROOT_CAUSE_KEYWORDS = ("root cause", "根本原因", "原因", "なぜ", "理由")
SOLUTION_KEYWORDS = ("solution", "解決", "だから", "できます", "仕組み", "方法")
RISK_REMOVAL_KEYWORDS = ("risk removal", "安心", "簡単", "まずは", "無料相談", "サポート")


def chunk_text_source(text: str, domain: str = "unknown") -> list[MarketingChunk]:
    blocks = _paragraph_blocks(text)
    chunks: list[MarketingChunk] = []
    for index, block in enumerate(blocks):
        base_type = "hook" if index == 0 else "paragraph"
        chunks.append(MarketingChunk(text=block, chunk_type=classify_chunk(block, base_type), domain=domain))
    return chunks


def chunk_markdown_source(text: str, domain: str = "unknown") -> list[MarketingChunk]:
    lines = text.splitlines()
    chunks: list[MarketingChunk] = []
    current_heading = ""
    buffer: list[str] = []
    list_buffer: list[str] = []

    def flush_paragraph() -> None:
        nonlocal buffer
        block = _normalize_text(" ".join(buffer))
        if block:
            base_type = "paragraph"
            full_text = f"{current_heading}\n{block}" if current_heading and len(block) < 240 else block
            chunks.append(MarketingChunk(full_text, classify_chunk(full_text, base_type), domain))
        buffer = []

    def flush_list() -> None:
        nonlocal list_buffer
        block = _normalize_text("\n".join(list_buffer))
        if block:
            full_text = f"{current_heading}\n{block}" if current_heading else block
            chunks.append(MarketingChunk(full_text, classify_chunk(full_text, "list"), domain))
        list_buffer = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            flush_list()
            continue

        if stripped.startswith("#"):
            flush_paragraph()
            flush_list()
            heading = _normalize_text(stripped.lstrip("#").strip())
            if heading:
                current_heading = heading
                base_type = "hook" if not chunks else "heading"
                chunks.append(MarketingChunk(heading, classify_chunk(heading, base_type), domain))
            continue

        if re.match(r"^([-*+]|\d+[.)])\s+", stripped):
            flush_paragraph()
            list_buffer.append(re.sub(r"^([-*+]|\d+[.)])\s+", "", stripped))
            continue

        flush_list()
        buffer.append(stripped)

    flush_paragraph()
    flush_list()
    return _dedupe_chunks(chunks)


def chunk_html_source(html: str, domain: str = "unknown") -> list[MarketingChunk]:
    parser = _MarketingHTMLParser()
    parser.feed(html)
    chunks: list[MarketingChunk] = []

    for tag, text in parser.blocks:
        base_type = _base_type_for_html_tag(tag)
        if not chunks and tag in {"title", "h1", "section"}:
            base_type = "hook"
        chunks.append(MarketingChunk(text, classify_chunk(text, base_type), domain))

    return _dedupe_chunks(chunks)


def chunk_json_source(text: str, domain: str = "unknown") -> list[MarketingChunk]:
    """Chunk skill-generated OCR/transcript/block JSON into marketing units."""

    try:
        payload = json.loads(text)
    except JSONDecodeError:
        return chunk_text_source(text, domain)

    chunks: list[MarketingChunk] = []

    def walk(value: object, context: str = "") -> None:
        if isinstance(value, list):
            for item in value:
                walk(item, context)
            return
        if not isinstance(value, dict):
            return

        local_context = _json_context(value, context)
        body = _json_text_value(value)
        if body:
            full_text = _normalize_text(f"{local_context} {body}" if local_context else body)
            base_type = str(value.get("chunk_type") or value.get("block_type") or value.get("role") or "paragraph")
            chunk_type = base_type if value.get("preserve_chunk_type") is True and value.get("chunk_type") else classify_chunk(full_text, base_type)
            chunks.append(
                MarketingChunk(
                    text=full_text,
                    chunk_type=chunk_type,
                    domain=domain,
                    modality=_json_modality(value, body),
                    metadata=_json_chunk_metadata(value),
                    evidence_refs=_json_evidence_refs(value),
                )
            )

        for key in ("chunks", "blocks", "items", "children", "ocr_results", "frames", "transcripts"):
            if key in value:
                walk(value[key], local_context)

    walk(payload)
    if not chunks:
        return chunk_text_source(text, domain)
    return _dedupe_chunks(chunks)


def classify_chunk(text: str, base_type: str = "unknown") -> str:
    lowered = text.lower()
    if base_type == "hook":
        return "hook"
    if _contains(lowered, FAQ_KEYWORDS):
        return "faq"
    if _contains(lowered, PROOF_KEYWORDS):
        return "proof"
    if _contains(lowered, CTA_KEYWORDS):
        return "cta"
    if _contains(lowered, OFFER_KEYWORDS):
        return "offer"
    if _contains(lowered, TESTIMONIAL_KEYWORDS):
        return "testimonial"
    if _contains(lowered, COMPARISON_KEYWORDS):
        return "comparison"
    if _contains(lowered, RISK_REMOVAL_KEYWORDS):
        return "risk_removal"
    if _contains(lowered, PROBLEM_KEYWORDS):
        return "problem"
    if _contains(lowered, EMPATHY_KEYWORDS):
        return "empathy"
    if _contains(lowered, FEAR_KEYWORDS):
        return "fear"
    if _contains(lowered, PARADIGM_SHIFT_KEYWORDS):
        return "paradigm_shift"
    if _contains(lowered, ROOT_CAUSE_KEYWORDS):
        return "root_cause"
    if _contains(lowered, SOLUTION_KEYWORDS):
        return "solution"
    if _contains(lowered, PRODUCT_KEYWORDS):
        return "product_explanation"
    return base_type or "unknown"


def _contains(lowered_text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword.lower() in lowered_text for keyword in keywords)


def _paragraph_blocks(text: str) -> list[str]:
    return [_normalize_text(block) for block in re.split(r"\n\s*\n", text) if _normalize_text(block)]


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _dedupe_chunks(chunks: list[MarketingChunk]) -> list[MarketingChunk]:
    seen: set[tuple[str, str]] = set()
    deduped: list[MarketingChunk] = []
    for chunk in chunks:
        key = (chunk.text, chunk.chunk_type)
        if key in seen:
            continue
        seen.add(key)
        deduped.append(chunk)
    return deduped


def _base_type_for_html_tag(tag: str) -> str:
    if tag in {"title", "h1", "h2", "h3"}:
        return "heading"
    if tag == "section":
        return "section"
    if tag == "li":
        return "list"
    if tag == "a":
        return "cta"
    if tag == "p":
        return "paragraph"
    return "unknown"


def _json_context(value: dict[str, object], fallback: str) -> str:
    labels = []
    for key in ("block_no", "chunk_id", "section", "heading", "title"):
        if value.get(key):
            labels.append(str(value[key]))
    return " / ".join(labels) or fallback


def _json_text_value(value: dict[str, object]) -> str:
    for key in ("text", "ocr_text", "image_text", "transcript", "caption", "ref_block_content", "description"):
        candidate = value.get(key)
        if isinstance(candidate, str) and _normalize_text(candidate):
            return candidate
    return ""


def _json_modality(value: dict[str, object], body: str) -> str:
    explicit = value.get("modality")
    if isinstance(explicit, str) and explicit:
        return explicit

    joined = " ".join(str(value.get(key, "")) for key in ("block_type", "asset_type", "media_type", "source_type")).lower()
    if "gif" in joined:
        return "gif_ocr"
    if "video" in joined or "movie" in joined:
        if value.get("transcript"):
            return "video_transcript"
        return "video_ocr"
    if "image" in joined or value.get("ocr_text") or value.get("image_text"):
        return "image_ocr"
    if "transcript" in body.lower():
        return "video_transcript"
    return "text"


def _json_chunk_metadata(value: dict[str, object]) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    raw_metadata = value.get("metadata")
    if isinstance(raw_metadata, dict):
        metadata.update(raw_metadata)

    for key in ("chunk_id", "title", "section", "block_no", "block_type", "asset_type", "media_type"):
        field_value = value.get(key)
        if field_value not in (None, ""):
            metadata.setdefault(key, field_value)

    if value.get("chunk_type") and "chunk_type" not in metadata:
        metadata["chunk_type"] = value["chunk_type"]
    if value.get("modality") and "modality" not in metadata:
        metadata["modality"] = value["modality"]
    return metadata


def _json_evidence_refs(value: dict[str, object]) -> dict[str, Any]:
    refs: dict[str, Any] = {}
    raw_refs = value.get("evidence_refs")
    if isinstance(raw_refs, dict):
        refs.update(raw_refs)

    raw_metadata = value.get("metadata")
    if isinstance(raw_metadata, dict):
        for key in ("evidence_id", "source_doc_id", "source_url"):
            if raw_metadata.get(key):
                refs.setdefault(key, raw_metadata[key])
    if value.get("chunk_id"):
        refs.setdefault("source_chunk_id", value["chunk_id"])
    return refs


class _MarketingHTMLParser(HTMLParser):
    block_tags = {"title", "h1", "h2", "h3", "section", "p", "li", "a"}
    ignored_tags = {"script", "style", "noscript"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[tuple[str, str]] = []
        self._ignored_depth = 0
        self._stack: list[tuple[str, list[str]]] = []

    def handle_starttag(self, tag: str, _attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.ignored_tags:
            self._ignored_depth += 1
            return
        if self._ignored_depth:
            return
        if tag in self.block_tags:
            self._stack.append((tag, []))

    def handle_endtag(self, tag: str) -> None:
        if tag in self.ignored_tags:
            self._ignored_depth = max(0, self._ignored_depth - 1)
            return
        if self._ignored_depth:
            return

        for index in range(len(self._stack) - 1, -1, -1):
            open_tag, parts = self._stack[index]
            if open_tag != tag:
                continue

            text = _normalize_text(" ".join(parts))
            del self._stack[index:]
            if text:
                self.blocks.append((tag, text))
                if self._stack:
                    self._stack[-1][1].append(text)
            break

    def handle_data(self, data: str) -> None:
        if self._ignored_depth or not self._stack:
            return
        text = _normalize_text(data)
        if text:
            self._stack[-1][1].append(text)
