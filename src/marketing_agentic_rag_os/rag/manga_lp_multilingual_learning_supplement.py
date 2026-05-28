"""Build a multilingual QA learning supplement for manga LP Learning RAG.

The supplement reads existing localized QA artifacts, abstracts reusable
learning, and writes a curation-shaped package that can be passed through the
existing promote-only dry-run and ingest path.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import json
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.rag.manga_lp_learning import PROMOTE, promoted_learning_chunk
from marketing_agentic_rag_os.rag.manga_lp_learning_curation import PROMOTE_FINAL


SUPPLEMENT_SCHEMA_VERSION = "manga-lp-multilingual-learning-supplement-v1"
DEFAULT_SOURCE_ROOT = Path("deliverables/squad-beyond-manga-lp-finalization-20260513")
LOCALE_DIRS = {
    "english": "smartphone_english",
    "korean": "smartphone_korean",
    "chinese": "smartphone_chinese",
}
LOCALIZED_SOURCE_FILES = {
    "english": (
        "qa-report.md",
        "english_visual_text_qa.json",
        "english_targeted_fix_qa.json",
        "english_translation_meta.json",
    ),
    "korean": (
        "qa-report.md",
        "korean_visual_text_qa.json",
        "korean_targeted_visual_review.json",
        "korean_translation_meta.json",
    ),
    "chinese": (
        "qa-report.md",
        "chinese_targeted_visual_review.json",
        "chinese_translation_meta.json",
    ),
}


@dataclass(frozen=True)
class MangaLPMultilingualLearningSupplementResult:
    curated_candidates: list[dict[str, Any]]
    promote_final_preview: list[dict[str, Any]]
    hold_after_curation: list[dict[str, Any]]
    curation_report: dict[str, Any]
    source_summary: dict[str, Any]
    output_paths: dict[str, str]


def build_manga_lp_multilingual_learning_supplement(
    *,
    source_root: Path = DEFAULT_SOURCE_ROOT,
    output_dir: Path,
) -> MangaLPMultilingualLearningSupplementResult:
    """Build promote_final multilingual QA learning candidates without ingest."""

    root = source_root.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    source_summary = _source_summary(root)
    curated_candidates = _curated_candidates(source_summary)
    hold_items = _hold_items(source_summary)
    promote_preview = [_promoted_preview(item) for item in curated_candidates]
    curation_report = _curation_report(
        source_root=root,
        source_summary=source_summary,
        curated_candidates=curated_candidates,
        hold_items=hold_items,
    )
    output_paths = _write_outputs(
        output_dir=output_dir,
        curated_candidates=curated_candidates,
        promote_preview=promote_preview,
        hold_items=hold_items,
        curation_report=curation_report,
        source_summary=source_summary,
    )
    return MangaLPMultilingualLearningSupplementResult(
        curated_candidates=curated_candidates,
        promote_final_preview=promote_preview,
        hold_after_curation=hold_items,
        curation_report=curation_report,
        source_summary=source_summary,
        output_paths=output_paths,
    )


def _source_summary(source_root: Path) -> dict[str, Any]:
    locales: dict[str, Any] = {}
    source_paths: list[str] = []
    missing_paths: list[str] = []
    for locale, dirname in LOCALE_DIRS.items():
        locale_dir = source_root / dirname
        files: list[dict[str, Any]] = []
        for filename in LOCALIZED_SOURCE_FILES[locale]:
            path = locale_dir / filename
            if not path.exists():
                missing_paths.append(str(path))
                continue
            info = _file_info(path)
            files.append(info)
            source_paths.append(str(path))
        locales[locale] = {
            "dir": str(locale_dir),
            "files": files,
            "has_qa_report": any(item["name"] == "qa-report.md" for item in files),
            "has_visual_text_qa": any("visual_text_qa" in item["name"] for item in files),
            "has_targeted_review": any("targeted" in item["name"] for item in files),
            "has_translation_meta": any("translation_meta" in item["name"] for item in files),
        }
    return {
        "schema_version": SUPPLEMENT_SCHEMA_VERSION,
        "source_root": str(source_root),
        "locales": locales,
        "source_paths": source_paths,
        "missing_paths": missing_paths,
        "source_count": len(source_paths),
        "raw_archived_session_jsonl_read": False,
        "rag_ingest_performed": False,
        "mcp_api_public_url_or_image_generation_performed": False,
    }


def _file_info(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "name": path.name,
        "path": str(path),
        "kind": path.suffix.lstrip(".") or "text",
        "status": "",
        "has_ocr_skipped": False,
        "has_review_status": False,
        "has_native_proofread_pending": False,
        "has_owner_html_exception": False,
        "has_page_specific_translation_issue": False,
    }
    text = path.read_text(encoding="utf-8", errors="ignore")
    lowered = text.lower()
    info["has_ocr_skipped"] = "ocr status: skipped" in lowered or "full_ocr" in lowered and "skipped" in lowered
    info["has_review_status"] = "status: review" in lowered or '"status": "review"' in lowered or "pass_with_review" in lowered
    info["has_native_proofread_pending"] = "native" in lowered and ("proofread" in lowered or "proofreading" in lowered)
    info["has_owner_html_exception"] = "owner-requested" in lowered and "html" in lowered
    info["has_page_specific_translation_issue"] = any(
        marker in lowered
        for marker in (
            "malformed",
            "japanese text",
            "currency symbol",
            "production labels",
            "specific panel",
        )
    )
    if path.suffix == ".json":
        try:
            payload = json.loads(text)
            status = payload.get("status") or payload.get("decision") or ""
            info["status"] = str(status)
            info["top_level_keys"] = [
                key for key in sorted(str(key) for key in payload.keys())[:12] if key not in {"key_name"}
            ]
        except json.JSONDecodeError:
            info["status"] = "json_decode_error"
    else:
        for line in text.splitlines()[:20]:
            if line.lower().startswith("status:"):
                info["status"] = line.split(":", 1)[1].strip()
                break
    return info


def _curated_candidates(source_summary: dict[str, Any]) -> list[dict[str, Any]]:
    source_paths = source_summary["source_paths"]
    return [
        _candidate(
            cluster_id="multilingual.advertising_manga_naturalness",
            source_paths=source_paths,
            representative_observations=[
                "Localized manga LP QA packages covered English, Korean, and Simplified Chinese variants as advertising manga, not as text-only translation.",
                "The reusable review target is localization naturalness: CTA tone, politeness, reader-state movement, cultural readability, panel readability, title-call continuity, and whether the localized version still sells naturally.",
            ],
            abstract_rule=(
                "Localized manga LP variants should be judged as advertising manga, not literal translation: preserve CTA intent, "
                "localized CTA tone, direct-address politeness, reader-state movement, cultural naturalness, title-call/open-loop pull, "
                "and panel readability."
            ),
            prompt_update=(
                "When localizing manga LPs, ask for target-language advertising manga naturalness rather than word-for-word translation; "
                "preserve CTA intent, tone, reader-state movement, title-call curiosity, open loops, and panel readability."
            ),
            qa_update=(
                "Check localized CTA tone, direct-address politeness, cultural naturalness, side-by-side readability, language consistency, "
                "and whether the localized manga still works as an ad."
            ),
            next_run_prevention=(
                "Create multilingual_comparison_qa_report.json for every localized manga LP and include advertising manga naturalness, "
                "CTA tone, cultural readability, and panel readability checks."
            ),
        ),
        _candidate(
            cluster_id="multilingual.ocr_native_proofread_gate",
            source_paths=source_paths,
            representative_observations=[
                "Localized QA reports kept variants in REVIEW when OCR was skipped, strict text accuracy was pending, or native proofreading remained necessary.",
                "Visual QA artifacts found localized text risks such as source-language leakage, local convention issues, malformed wording, and production-label leakage; these should become QA gates rather than raw remembered copy.",
            ],
            abstract_rule=(
                "Translation-meta PASS is not final multilingual QA PASS; OCR skipped, native proofreading pending, long-copy pages, "
                "source-language leakage, local convention issues, malformed wording, or production-label leakage must keep the localized manga LP in REVIEW until targeted QA is complete."
            ),
            prompt_update=(
                "Before localized Image2 or review work, ask for short natural target-language lines, localized UI/currency/convention handling, "
                "and explicit uncertainty flags for hard-to-localize terms."
            ),
            qa_update=(
                "Do not mark localized manga LPs PASS when OCR is skipped or native proofreading is pending; run visual_text_qa or native proofread checks for long-copy pages, "
                "language leakage, malformed wording, local conventions, and production-label leakage."
            ),
            next_run_prevention=(
                "After localization or regeneration, produce multilingual_comparison_qa_report.json plus targeted visual text QA before public distribution decisions."
            ),
        ),
    ]


def _candidate(
    *,
    cluster_id: str,
    source_paths: list[str],
    representative_observations: list[str],
    abstract_rule: str,
    prompt_update: str,
    qa_update: str,
    next_run_prevention: str,
) -> dict[str, Any]:
    curated_id = stable_id("mlcur", cluster_id, source_paths, abstract_rule)
    return {
        "curated_id": curated_id,
        "cluster_id": cluster_id,
        "category": "multilingual_qa",
        "final_decision": PROMOTE_FINAL,
        "decision_reason": "multilingual_supplement_evidence_backed_rule",
        "input_event_ids": [stable_id("mlhc", cluster_id, path) for path in source_paths],
        "merged_count": len(source_paths),
        "source_paths": source_paths,
        "evidence_refs": source_paths,
        "representative_observations": representative_observations,
        "event_type": "multilingual_qa",
        "stage": "localization",
        "suggested_domain": "manga_lp_multilingual_qa",
        "suggested_chunk_type": "localization_rule",
        "abstract_rule": abstract_rule,
        "prompt_update": prompt_update,
        "qa_update": qa_update,
        "next_run_prevention": next_run_prevention,
        "scores": {
            "evidence_strength": 4,
            "reuse_value": 4,
            "actionability": 4,
            "belief_shift_impact": 2,
            "script_excellence_impact": 2,
            "qa_prevention_value": 4,
            "abstraction_quality": 4,
        },
        "safety_flags": [],
        "metadata": {
            "schema_version": SUPPLEMENT_SCHEMA_VERSION,
            "dry_run_only": True,
            "rag_ingest_performed": False,
            "source_scope": "localized_manga_lp_qa_artifacts",
        },
    }


def _hold_items(source_summary: dict[str, Any]) -> list[dict[str, Any]]:
    hold_items: list[dict[str, Any]] = []
    for locale, locale_summary in source_summary["locales"].items():
        for file_info in locale_summary["files"]:
            if file_info["has_owner_html_exception"]:
                hold_items.append(
                    _hold(
                        locale=locale,
                        source_path=file_info["path"],
                        reason="owner_requested_html_exception_not_general_learning",
                        observation=(
                            "Owner-requested HTML text exceptions are case-specific implementation details; keep them out of promoted multilingual QA learning."
                        ),
                    )
                )
            if file_info["has_page_specific_translation_issue"]:
                hold_items.append(
                    _hold(
                        locale=locale,
                        source_path=file_info["path"],
                        reason="page_specific_localization_issue_abstracted_into_gate",
                        observation=(
                            "Page-specific localization findings are useful evidence for the generic OCR/native proofread gate, but raw phrases or individual page fixes should not be promoted."
                        ),
                    )
                )
    return hold_items


def _hold(*, locale: str, source_path: str, reason: str, observation: str) -> dict[str, Any]:
    return {
        "event_id": stable_id("mlhold", locale, source_path, reason),
        "final_decision": "hold",
        "decision_reason": reason,
        "locale": locale,
        "source_path": source_path,
        "concrete_observation": observation,
        "safety_flags": [],
    }


def _promoted_preview(item: dict[str, Any]) -> dict[str, Any]:
    event = {
        "event_id": item["curated_id"],
        "session_id": "multilingual_manga_lp_learning_supplement",
        "event_type": item["event_type"],
        "stage": item["stage"],
        "concrete_observation": " | ".join(item["representative_observations"][:2]),
        "abstract_rule": item["abstract_rule"],
        "prompt_update": item["prompt_update"],
        "qa_update": item["qa_update"],
        "next_run_prevention": item["next_run_prevention"],
        "evidence_refs": item["evidence_refs"],
        "promotion_decision": PROMOTE,
        "decision_reason": item["decision_reason"],
        "metadata": {
            "domain": item["suggested_domain"],
            "chunk_type": item["suggested_chunk_type"],
            "curation_decision": PROMOTE_FINAL,
            "cluster_id": item["cluster_id"],
            "category": item["category"],
            "input_event_ids": item["input_event_ids"],
            "merged_count": item["merged_count"],
            **item["metadata"],
        },
    }
    chunk = promoted_learning_chunk(event)
    if chunk is None:
        raise ValueError(f"Could not build promoted preview for {item['curated_id']}")
    values = asdict(chunk)
    values["curation_decision"] = PROMOTE_FINAL
    values["dry_run_only"] = True
    values["rag_ingest_performed"] = False
    return values


def _curation_report(
    *,
    source_root: Path,
    source_summary: dict[str, Any],
    curated_candidates: list[dict[str, Any]],
    hold_items: list[dict[str, Any]],
) -> dict[str, Any]:
    return {
        "status": "supplement_ready",
        "schema_version": SUPPLEMENT_SCHEMA_VERSION,
        "source_root": str(source_root),
        "source_count": source_summary["source_count"],
        "promote_final_count": len(curated_candidates),
        "hold_after_curation_count": len(hold_items),
        "reject_after_curation_count": 0,
        "rag_ingest_performed": False,
        "raw_archived_session_jsonl_read": False,
        "mcp_api_public_url_or_image_generation_performed": False,
        "category_counts": {"multilingual_qa": len(curated_candidates)},
        "final_promote_top20": [
            {
                "curated_id": item["curated_id"],
                "cluster_id": item["cluster_id"],
                "category": item["category"],
                "abstract_rule": item["abstract_rule"],
            }
            for item in curated_candidates[:20]
        ],
    }


def _write_outputs(
    *,
    output_dir: Path,
    curated_candidates: list[dict[str, Any]],
    promote_preview: list[dict[str, Any]],
    hold_items: list[dict[str, Any]],
    curation_report: dict[str, Any],
    source_summary: dict[str, Any],
) -> dict[str, str]:
    paths = {
        "curated_learning_candidates": output_dir / "curated_learning_candidates.jsonl",
        "promote_final_preview": output_dir / "promote_final_preview.json",
        "hold_after_curation": output_dir / "hold_after_curation.json",
        "curation_report": output_dir / "curation_report.json",
        "source_summary": output_dir / "source_summary.json",
        "multilingual_learning_review": output_dir / "multilingual_learning_review.md",
    }
    paths["curated_learning_candidates"].write_text(
        "\n".join(json.dumps(item, ensure_ascii=False, sort_keys=True) for item in curated_candidates) + "\n",
        encoding="utf-8",
    )
    _write_json(paths["promote_final_preview"], promote_preview)
    _write_json(paths["hold_after_curation"], hold_items)
    _write_json(paths["curation_report"], curation_report)
    _write_json(paths["source_summary"], source_summary)
    paths["multilingual_learning_review"].write_text(
        _review_markdown(curation_report, curated_candidates, hold_items),
        encoding="utf-8",
    )
    return {key: str(value) for key, value in paths.items()}


def _review_markdown(
    report: dict[str, Any],
    curated_candidates: list[dict[str, Any]],
    hold_items: list[dict[str, Any]],
) -> str:
    lines = [
        "# Manga LP Multilingual Learning Supplement",
        "",
        f"- Status: `{report['status']}`",
        f"- Sources read: {report['source_count']}",
        f"- Promote final: {report['promote_final_count']}",
        f"- Hold after curation: {report['hold_after_curation_count']}",
        "- RAG ingest performed: false",
        "- Raw archived session jsonl read: false",
        "- MCP/API/public URL/Image2/Squad upload performed: false",
        "",
        "## Promote Final",
        "",
    ]
    for item in curated_candidates:
        lines.append(f"- `{item['cluster_id']}`: {item['abstract_rule']}")
    lines.extend(["", "## Hold", ""])
    for item in hold_items:
        lines.append(f"- `{item['decision_reason']}` from `{item['source_path']}`")
    return "\n".join(lines).rstrip() + "\n"


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
