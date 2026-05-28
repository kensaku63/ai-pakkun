#!/usr/bin/env python3
"""Extract a small block list from an HTML file for distribution workflows."""

from __future__ import annotations

import argparse
import json
from html.parser import HTMLParser
from pathlib import Path


class BlockExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.blocks: list[dict[str, str]] = []
        self._tag_stack: list[str] = []
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"h1", "h2", "h3", "p", "li", "blockquote", "button", "a"}:
            self._flush()
            self._tag_stack.append(tag)
            return
        if tag == "img":
            attrs_dict = dict(attrs)
            src = attrs_dict.get("data-src") or attrs_dict.get("src") or ""
            alt = attrs_dict.get("alt") or ""
            if src or alt:
                self._append_block("image", alt or src, {"image_url": src})

    def handle_endtag(self, tag: str) -> None:
        if self._tag_stack and self._tag_stack[-1] == tag:
            self._flush()
            self._tag_stack.pop()

    def handle_data(self, data: str) -> None:
        if self._tag_stack:
            text = " ".join(data.split())
            if text:
                self._buffer.append(text)

    def _flush(self) -> None:
        if not self._tag_stack or not self._buffer:
            self._buffer.clear()
            return
        tag = self._tag_stack[-1]
        text = " ".join(self._buffer).strip()
        self._buffer.clear()
        if not text:
            return
        block_type = "heading" if tag in {"h1", "h2", "h3"} else "cta" if tag in {"button", "a"} else "paragraph"
        self._append_block(block_type, text, {})

    def _append_block(self, block_type: str, content: str, extra: dict[str, str]) -> None:
        block_no = f"{len(self.blocks) + 1:03d}"
        self.blocks.append(
            {
                "block_no": block_no,
                "block_type": block_type,
                "content": content,
                "ref_block_content": content,
                **extra,
            }
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    extractor = BlockExtractor()
    extractor.feed(args.html.read_text(encoding="utf-8", errors="ignore"))
    extractor.close()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(extractor.blocks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"extracted_blocks={len(extractor.blocks)} out={args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
