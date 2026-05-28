"""Validation helpers for required banner visual identity contracts."""

from __future__ import annotations

import re
from typing import Any


NO_CHARACTER_PROMPT_RE = re.compile(
    r"(do\s+not\s+show\s+any\s+(?:robot|mascot|character|character-like)|"
    r"no[-_\s]?character|"
    r"abstract\s+no[-_\s]?character)",
    re.IGNORECASE,
)


def validate_required_visual_identity(
    *,
    generated_manifest: dict[str, Any],
    prompt_pack: dict[str, Any],
    reference_asset_usage_report: dict[str, Any] | None = None,
    final_decision_text: str = "",
    character_asset_policy: str | None = None,
    minimum_reference_inputs: int = 1,
) -> dict[str, Any]:
    """Return PASS/REVIEW/BLOCKED for a banner required visual identity gate."""

    policy = (
        character_asset_policy
        or prompt_pack.get("character_asset_policy")
        or prompt_pack.get("reference_policy", {}).get("character_asset_policy")
        or "optional"
    )
    if policy != "required":
        return {"status": "PASS", "character_asset_policy": policy, "issues": []}

    issues: list[dict[str, str]] = []
    reference_policy = prompt_pack.get("reference_policy") or {}
    reference_inputs = reference_policy.get("generation_reference_inputs") or []

    if reference_policy.get("mode") != "edit":
        issues.append(_issue("character_required_reference_mode", "blocking", "required visual identity must use Image2 edit/reference mode"))
    if len(reference_inputs) < minimum_reference_inputs:
        issues.append(_issue("character_required_reference_inputs", "blocking", "required visual identity has no usable Image2 reference inputs"))

    for pattern in prompt_pack.get("patterns") or []:
        prompt = str(pattern.get("model_facing_prompt") or "")
        if NO_CHARACTER_PROMPT_RE.search(prompt):
            issues.append(
                _issue(
                    "character_required_no_character_prompt",
                    "blocking",
                    f"required visual identity prompt forbids character: {pattern.get('pattern_id', '<unknown>')}",
                )
            )

    reference_report = reference_asset_usage_report or {}
    if reference_report.get("status") == "PASS" and reference_report.get("mode") != "edit":
        issues.append(
            _issue(
                "character_reference_report_false_pass",
                "blocking",
                "reference usage report cannot PASS when required character assets were not sent to Image2",
            )
        )

    for image in generated_manifest.get("images") or []:
        pattern_id = str(image.get("pattern_id") or "<unknown>")
        if not image.get("reference_images"):
            issues.append(_issue("character_required_image_reference_missing", "blocking", f"{pattern_id} has no reference_images"))

        identity_status = str(image.get("character_identity_status") or "")
        if identity_status in {"", "NOT_APPLICABLE"}:
            issues.append(
                _issue(
                    "character_required_identity_not_applicable",
                    "blocking",
                    f"{pattern_id} has character_identity_status={identity_status or '<missing>'}",
                )
            )

        qa = image.get("gemini_qa") or {}
        character_visible = str(qa.get("character_visible") or "")
        if character_visible == "no":
            issues.append(_issue("character_required_not_visible", "blocking", f"{pattern_id} character_visible=no"))
        elif character_visible in {"", "unclear"}:
            issues.append(_issue("character_required_visibility_unclear", "review", f"{pattern_id} character visibility is unclear"))

        identity_match = str(qa.get("identity_match") or "")
        if identity_match in {"fail", "not_applicable"}:
            issues.append(_issue("character_required_identity_failed", "blocking", f"{pattern_id} identity_match={identity_match}"))
        elif identity_match in {"", "review"}:
            issues.append(_issue("character_required_identity_review", "review", f"{pattern_id} identity_match={identity_match or '<missing>'}"))

        wrong_character_risk = str(qa.get("wrong_character_risk") or "")
        if wrong_character_risk == "fail":
            issues.append(_issue("character_required_wrong_character", "blocking", f"{pattern_id} wrong_character_risk=fail"))
        elif wrong_character_risk in {"", "review"}:
            issues.append(_issue("character_required_wrong_character_review", "review", f"{pattern_id} wrong character risk needs review"))

    if _final_decision_passes_no_character(final_decision_text):
        issues.append(
            _issue(
                "character_required_final_decision_contradiction",
                "blocking",
                "final decision cannot PASS while using abstract no-character policy",
            )
        )

    status = "BLOCKED" if any(issue["severity"] == "blocking" for issue in issues) else "REVIEW" if issues else "PASS"
    return {"status": status, "character_asset_policy": policy, "issues": issues}


def _final_decision_passes_no_character(text: str) -> bool:
    lower = text.lower()
    return "status: `pass`" in lower and ("abstract no-character policy" in lower or "images/generations" in lower)


def _issue(issue_id: str, severity: str, reason: str) -> dict[str, str]:
    return {"issue_id": issue_id, "severity": severity, "reason": reason}
