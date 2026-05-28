#!/usr/bin/env python3
"""Build a GPT-5.5 Editorial Review Gate packet for strategy/LP review.

This script does not call GPT-5.5. In Codex, the generated
`gpt55_subagent_prompt.md` is the handoff prompt for a GPT-5.5 review
subagent. The paste prompt is a fallback for ordinary ChatGPT review.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCOPES = ("strategy", "lp", "manga_lp", "banner", "all")
SECRET_PATTERNS = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{20,}"),
    re.compile(r"xox[baprs]-[0-9A-Za-z-]{20,}"),
    re.compile(r"https://hooks\.slack\.com/services/[A-Za-z0-9/_-]+"),
    re.compile(r"-----BEGIN (?:RSA |OPENSSH |EC |)PRIVATE KEY-----.*?-----END (?:RSA |OPENSSH |EC |)PRIVATE KEY-----", re.S),
]


@dataclass(frozen=True)
class InputSpec:
    path: str
    scopes: tuple[str, ...]
    required_for: tuple[str, ...] = ()
    purpose: str = ""


INPUT_SPECS = [
    InputSpec("work_order.json", ("strategy", "lp", "manga_lp", "banner", "all"), purpose="project management contract"),
    InputSpec("strategy_brief.md", ("strategy", "lp", "manga_lp", "banner", "all"), ("strategy", "lp", "manga_lp", "banner", "all"), "strategy summary"),
    InputSpec("final_decision.md", ("strategy", "lp", "manga_lp", "banner", "all"), purpose="current readiness and blockers"),
    InputSpec("n1_concept_hypothesis.json", ("strategy", "lp", "manga_lp", "banner", "all"), ("strategy", "lp", "manga_lp", "banner", "all"), "active N1 and belief shift"),
    InputSpec("new_cognition_map.json", ("strategy", "lp", "manga_lp", "banner", "all"), purpose="belief shift map"),
    InputSpec("claim_evidence_map.json", ("strategy", "lp", "manga_lp", "banner", "all"), ("strategy", "lp", "manga_lp", "banner", "all"), "claim/evidence boundary"),
    InputSpec("forbidden_claims.json", ("strategy", "lp", "manga_lp", "banner", "all"), purpose="forbidden claims"),
    InputSpec("sales_atom_sequence.json", ("lp", "manga_lp", "all"), ("lp", "all"), "LP section sequence"),
    InputSpec("image_ocr_full_transcript.md", ("lp", "manga_lp", "banner", "all"), purpose="generated image OCR transcript"),
    InputSpec("ocr_text_by_section.json", ("lp", "manga_lp", "banner", "all"), purpose="OCR by section"),
    InputSpec("qa-report.md", ("lp", "manga_lp", "banner", "all"), purpose="QA summary"),
    InputSpec("generated_asset_manifest.json", ("lp", "manga_lp", "banner", "all"), purpose="generated assets and provenance inputs"),
    InputSpec("image_provenance_audit.json", ("lp", "manga_lp", "banner", "all"), purpose="Image2 provenance"),
    InputSpec("no_image_overlay_report.json", ("lp", "manga_lp", "banner", "all"), purpose="static no-overlay audit"),
    InputSpec("lp/index.html", ("lp", "manga_lp", "all"), purpose="rendered LP HTML"),
    InputSpec("manga_lp_storyboard_seed.json", ("manga_lp", "all"), purpose="manga LP storyboard seed"),
    InputSpec("manga_lp_storyboard_v1.json", ("manga_lp", "all"), purpose="manga LP storyboard"),
    InputSpec("character_bible.json", ("manga_lp", "all"), purpose="manga character bible"),
    InputSpec("character_availability_timeline.json", ("manga_lp", "all"), purpose="manga character timeline"),
    InputSpec("banner_hypothesis_contract.json", ("banner", "all"), purpose="banner experiment contract"),
    InputSpec("banner_experiment_matrix.json", ("banner", "all"), purpose="banner experiment matrix"),
]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.rstrip() + "\n", encoding="utf-8")


def write_json(path: Path, payload: Any) -> None:
    write_text(path, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sanitize(text: str) -> str:
    cleaned = text
    for pattern in SECRET_PATTERNS:
        cleaned = pattern.sub("[REDACTED_SECRET]", cleaned)
    return cleaned


def is_private_path(path: Path) -> bool:
    parts = set(path.parts)
    return bool({"private_sources", "marag_runtime", ".marag", ".env", ".env.local"} & parts)


def spec_applies(spec: InputSpec, scope: str) -> bool:
    return scope == "all" or "all" in spec.scopes or scope in spec.scopes


def spec_required(spec: InputSpec, scope: str) -> bool:
    return scope == "all" and "all" in spec.required_for or scope in spec.required_for


def collect_inputs(target_dir: Path, scope: str, *, max_source_chars: int) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    manifest: list[dict[str, Any]] = []
    snippets: list[dict[str, str]] = []
    for spec in INPUT_SPECS:
        if not spec_applies(spec, scope):
            continue
        path = target_dir / spec.path
        required = spec_required(spec, scope)
        if is_private_path(path):
            manifest.append(
                {
                    "path": spec.path,
                    "status": "rejected_private_path",
                    "required": required,
                    "purpose": spec.purpose,
                }
            )
            continue
        if not path.exists():
            manifest.append(
                {
                    "path": spec.path,
                    "status": "missing",
                    "required": required,
                    "purpose": spec.purpose,
                }
            )
            continue
        if path.is_dir():
            manifest.append(
                {
                    "path": spec.path,
                    "status": "skipped_directory",
                    "required": required,
                    "purpose": spec.purpose,
                }
            )
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        safe_text = sanitize(raw)
        truncated = len(safe_text) > max_source_chars
        snippet = safe_text[:max_source_chars]
        manifest.append(
            {
                "path": spec.path,
                "status": "included",
                "required": required,
                "purpose": spec.purpose,
                "bytes": path.stat().st_size,
                "sha256": sha256_file(path),
                "snippet_chars": len(snippet),
                "truncated": truncated,
            }
        )
        snippets.append({"path": spec.path, "purpose": spec.purpose, "text": snippet, "truncated": str(truncated).lower()})
    return manifest, snippets


def gate_status(manifest: list[dict[str, Any]]) -> dict[str, Any]:
    missing_required = [item["path"] for item in manifest if item.get("required") and item.get("status") != "included"]
    return {
        "status": "ready_for_gpt55_review" if not missing_required else "blocked_missing_required_inputs",
        "missing_required_inputs": missing_required,
        "included_count": sum(1 for item in manifest if item.get("status") == "included"),
        "missing_count": sum(1 for item in manifest if item.get("status") == "missing"),
        "private_sources_excluded": True,
        "generated_at": now_iso(),
    }


def scope_instructions(scope: str) -> str:
    manga = scope in {"manga_lp", "all"}
    lp = scope in {"lp", "manga_lp", "all"}
    banner = scope in {"banner", "all"}
    lines = [
        "1. 現戦略の強い点/弱い点を、N1の信念変化に沿って診断する。",
        "2. current belief -> desired new cognition -> CTA readiness の不足を具体化する。",
        "3. Notion/公式根拠未取得のclaimは強化せず、safe claimと根拠取得後claimを分ける。",
        "4. DProはmarket_observationのみ。CVR、売上、利益、No.1、成果保証の根拠にしない。",
        "5. private_sources、rawアンケート、credential、APIキー、tokenは読まない・引用しない。",
    ]
    if lp:
        lines.extend(
            [
                "6. Image2 LPとして、コピー順序、OCR上の読者体験、CTA直前抵抗処理、no overlay方針をレビューする。",
                "7. 重要コピー/CTA/吹き出し/証拠表現はImage2内で完結。HTML/CSS/Pillow/SVG/canvas後載せ案は禁止。",
            ]
        )
    if manga:
        lines.extend(
            [
                "8. 漫画LP化する場合の主人公、案内役、愛犬/キャラ、ページ構成、セリフ方向、見せ場、NG表現を提案する。",
                "9. Golden Circle WHY -> HOW -> WHAT、paradigm_shift_before/after/trigger、最終抵抗処理を必ず見る。",
            ]
        )
    if banner:
        lines.append("10. バナーの場合は、click belief、psychological hook、scene/metaphor、learning questionの分岐を確認する。")
    return "\n".join(lines)


def build_subagent_prompt(*, target_dir: Path, project_id: str, product_id: str, scope: str, manifest: list[dict[str, Any]]) -> str:
    paths = "\n".join(
        f"- {item['path']} ({item['purpose']})"
        for item in manifest
        if item.get("status") == "included"
    )
    return f"""あなたはGPT-5.5 Editorial Review Gateです。

Role:
- CMO
- N1 concept strategist
- ethical direct-response sales editor
- LP / manga LP / banner creative director
- claim safety reviewer

Target:
- project_id: {project_id}
- product_id: {product_id}
- review_scope: {scope}
- target_dir: {target_dir}

Read these files directly from the workspace:
{paths}

Do not read:
- private_sources/
- marag_runtime/
- .marag/
- .env / .env.local
- raw survey rows or credentials

Review instructions:
{scope_instructions(scope)}

Output in Japanese with this exact structure:

## Verdict
PASS / REVIEW / BLOCKED

## Major Findings
Severity ordered. Include file references when useful.

## Improvement Priorities
Concrete implementation order.

## Safe Claim Plan
Split into usable now / needs official evidence / forbidden.

## Creative Revision Plan
What to keep, merge, regenerate, remove, or rewrite.

## Manga LP Ideas
If relevant, provide protagonist, guide, dog/character roles, story, page structure, dialogue direction, key scenes, and Image2 cautions.

## Required Next Artifacts
List exact artifact names to create next.
"""


def build_paste_prompt(*, project_id: str, product_id: str, scope: str, snippets: list[dict[str, str]]) -> str:
    sources = []
    for item in snippets:
        suffix = "\n[TRUNCATED]" if item["truncated"] == "true" else ""
        sources.append(f"### {item['path']} ({item['purpose']})\n```text\n{item['text']}{suffix}\n```")
    return f"""# GPT-5.5 Editorial Review Gate Paste Prompt

You are reviewing a marketing strategy / creative deliverable.

project_id: {project_id}
product_id: {product_id}
review_scope: {scope}

Rules:
{scope_instructions(scope)}

Required output:
- Verdict: PASS / REVIEW / BLOCKED
- Major findings
- Improvement priorities
- Safe claim plan
- Creative revision plan
- Manga LP ideas if relevant
- Required next artifacts

Sources:

{chr(10).join(sources)}
"""


def output_contract(scope: str) -> dict[str, Any]:
    artifacts = [
        "gpt55_strategy_lp_feedback.md",
        "editorial_review_decision.json",
        "safe_claim_upgrade_plan.md",
        "lp_refinement_plan.json",
    ]
    if scope in {"lp", "manga_lp", "all"}:
        artifacts.append("image2_regeneration_prompt_pack_v2.json")
    if scope in {"manga_lp", "all"}:
        artifacts.extend(["manga_lp_storyboard_v1.json", "character_bible.json", "character_availability_timeline.json"])
    if scope in {"banner", "all"}:
        artifacts.extend(["banner_review_refinement_plan.json", "banner_experiment_revision_matrix.json"])
    return {
        "gate_name": "GPT-5.5 Editorial Review Gate",
        "review_model": "gpt-5.5 subagent preferred",
        "fallback": "manual ChatGPT paste prompt",
        "required_artifacts_after_review": artifacts,
        "never_include": ["private_sources", "raw survey rows", "credentials", "API keys", "DPro as outcome proof", "post-Image2 persuasive overlay"],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-dir", required=True, help="Deliverable/session directory to review")
    parser.add_argument("--project-id", required=True)
    parser.add_argument("--product-id", required=True)
    parser.add_argument("--scope", choices=SCOPES, default="strategy")
    parser.add_argument("--out-dir", default="", help="Default: <target-dir>/gpt55_editorial_review_gate")
    parser.add_argument("--max-source-chars", type=int, default=8000)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    target_dir = Path(args.target_dir)
    if not target_dir.is_absolute():
        target_dir = ROOT / target_dir
    out_dir = Path(args.out_dir) if args.out_dir else target_dir / "gpt55_editorial_review_gate"
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    manifest, snippets = collect_inputs(target_dir, args.scope, max_source_chars=args.max_source_chars)
    status = gate_status(manifest)
    write_json(out_dir / "editorial_review_input_manifest.json", {"target_dir": str(target_dir), "scope": args.scope, "inputs": manifest})
    write_json(out_dir / "editorial_review_gate_status.json", status)
    write_json(out_dir / "editorial_review_output_contract.json", output_contract(args.scope))
    write_text(
        out_dir / "gpt55_subagent_prompt.md",
        build_subagent_prompt(
            target_dir=target_dir,
            project_id=args.project_id,
            product_id=args.product_id,
            scope=args.scope,
            manifest=manifest,
        ),
    )
    write_text(
        out_dir / "chatgpt_paste_prompt.md",
        build_paste_prompt(project_id=args.project_id, product_id=args.product_id, scope=args.scope, snippets=snippets),
    )
    print(json.dumps({"out_dir": str(out_dir), **status}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
