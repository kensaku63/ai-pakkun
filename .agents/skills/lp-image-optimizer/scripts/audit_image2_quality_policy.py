#!/usr/bin/env python3
"""Audit active Image2 policy for stale medium-default/high-approval gates."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]
SCANNED_ROOTS = ("tools", ".agents/skills")
ACTIVE_POLICY_FILES = (
    Path("AGENTS.md"),
    Path("docs/agent_operating_doctrine.md"),
    Path("docs/gui_custom_instruction_ja.md"),
    Path("docs/request_templates.md"),
)
OPTIONAL_EXTERNAL_POLICY_FILES = (
    ROOT.parent / "AGENTS.md",
    Path(".agents/skills/banner-generator/SKILL.md"),
    Path(".agents/skills/banner-generator/templates.yaml"),
    Path(".agents/skills/manga-lp-orchestrator/SKILL.md"),
    Path(".agents/skills/article-lp-agent-orchestrator/SKILL.md"),
    Path(".agents/skills/short-ad-generator/SKILL.md"),
)
SKIP_FILES = {
    Path(".agents/skills/lp-image-optimizer/scripts/audit_image2_quality_policy.py"),
    Path("tools/run_with_gui_env.py"),
    Path("tools/run_with_gui_env.zsh"),
}
TEXT_SUFFIXES = {
    ".js",
    ".mjs",
    ".py",
    ".ts",
    ".tsx",
    ".json",
    ".jsonl",
    ".yaml",
    ".yml",
    ".md",
    ".txt",
}

PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    (
        "stale_medium_default_doctrine",
        re.compile(r"Image2 quality default\s*=\s*medium|原則mediumで固定|medium固定"),
    ),
    (
        "stale_high_approval_policy",
        re.compile(r"highは提案承認制|IMAGE2_HIGH_APPROVED=yes|承認後に\s*`?IMAGE2_HIGH|BLOCKED_IMAGE2_HIGH_REQUIRES_APPROVAL"),
    ),
    (
        "stale_high_runtime_block",
        re.compile(r"high generation requires IMAGE2_HIGH|requires IMAGE2_HIGH_APPROVED|requires IMAGE2_HIGH_REASON"),
    ),
)


def _is_scannable(path: Path) -> bool:
    rel = path.relative_to(ROOT)
    return rel not in SKIP_FILES and path.suffix.lower() in TEXT_SUFFIXES


def _git_paths(args: list[str]) -> set[Path]:
    result = subprocess.run(
        ["git", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=True,
    )
    return {ROOT / line for line in result.stdout.splitlines() if line}


def ignored_local_files() -> list[Path]:
    paths = _git_paths(
        ["ls-files", "--others", "--ignored", "--exclude-standard", "--", *SCANNED_ROOTS]
    )
    return sorted(path for path in paths if path.exists() and _is_scannable(path))


def iter_tracked_files() -> list[Path]:
    paths = _git_paths(["ls-files", "--", *SCANNED_ROOTS])
    active_policy_paths = {ROOT / path for path in ACTIVE_POLICY_FILES}
    return sorted(path for path in paths.union(active_policy_paths) if path.exists() and _is_scannable(path))


def iter_local_all_files() -> list[Path]:
    files: list[Path] = []
    for root_name in SCANNED_ROOTS:
        root = ROOT / root_name
        for path in root.rglob("*"):
            if path.is_dir():
                continue
            if not _is_scannable(path):
                continue
            files.append(path)
    return sorted(files)


def iter_files(scope: str) -> list[Path]:
    if scope == "tracked":
        return iter_tracked_files()
    if scope == "local-all":
        files = set(iter_local_all_files())
        files.update(iter_tracked_files())
        files.update(path for path in OPTIONAL_EXTERNAL_POLICY_FILES if path.exists())
        return sorted(files)
    raise ValueError(f"unsupported scope: {scope}")


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def scan(scope: str) -> dict[str, object]:
    violations: list[dict[str, object]] = []
    files = iter_files(scope)
    ignored_files = ignored_local_files()
    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        for line_no, line in enumerate(text.splitlines(), 1):
            for rule, pattern in PATTERNS:
                if pattern.search(line):
                    violations.append(
                        {
                            "rule": rule,
                            "path": _display_path(path),
                            "line": line_no,
                            "text": line.strip(),
                        }
                    )
    return {
        "status": "pass" if not violations else "fail",
        "scope": scope,
        "policy": "auto-balanced",
        "scanned_roots": list(SCANNED_ROOTS),
        "active_policy_files": [str(path) for path in ACTIVE_POLICY_FILES],
        "scanned_files_count": len(files),
        "ignored_local_files_count": len(ignored_files),
        "violations": violations,
    }


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--scope",
        choices=("tracked", "local-all"),
        default="tracked",
        help="tracked scans CI-visible files; local-all also scans ignored/local scripts on this machine",
    )
    parser.add_argument("--json", action="store_true", help="print machine-readable JSON")
    args = parser.parse_args(argv)

    report = scan(args.scope)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"Image2 quality policy audit: {report['status']} (scope={report['scope']})")
        for violation in report["violations"]:
            print(
                f"{violation['path']}:{violation['line']}: "
                f"{violation['rule']}: {violation['text']}"
            )
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
