"""Audit and backfill DPro spend weighting fields in local MARAG runtimes."""

from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.core.json_utils import dumps_json, loads_json
from marketing_agentic_rag_os.rag.dpro_spend_weighting import (
    DPRO_SPEND_WEIGHT_FORMULA_VERSION,
    claim_policy_for_dpro_spend_signal,
    classify_dpro_spend,
    strategy_priority_weight,
)


UPDATED_FIELDS = (
    "score_formula_version",
    "dpro_spend_weight_schema_version",
    "dpro_spend_curve_shape",
    "dpro_spend_yen",
    "dpro_spend_tier_code",
    "dpro_spend_tier_label",
    "dpro_reference_weight",
    "strategy_priority_weight",
    "public_safe_label",
    "claim_policy",
)


def audit_dpro_spend_weight_runtimes(root: str | Path) -> dict[str, Any]:
    return _scan_runtimes(Path(root), write=False)


def audit_legacy_dpro_reingest_candidates(root: str | Path) -> dict[str, Any]:
    root_path = Path(root)
    runtimes = []
    totals = {
        "runtime_count": 0,
        "legacy_chunk_count": 0,
        "legacy_source_count": 0,
        "raw_dpro_mcp_json_candidate_count": 0,
        "derived_summary_count": 0,
        "missing_raw_path_count": 0,
        "invalid_json_count": 0,
    }
    for db_path in _metadata_db_paths(root_path):
        runtime = _audit_legacy_dpro_db(db_path, root=root_path)
        if runtime is None:
            continue
        runtimes.append(runtime)
        totals["runtime_count"] += 1
        for key in (
            "legacy_chunk_count",
            "legacy_source_count",
            "raw_dpro_mcp_json_candidate_count",
            "derived_summary_count",
            "missing_raw_path_count",
            "invalid_json_count",
        ):
            totals[key] += int(runtime.get(key, 0))
    return {
        "ok": True,
        "mode": "audit_legacy_dpro_reingest",
        "root": str(root_path),
        "totals": totals,
        "runtimes": runtimes,
    }


def backfill_dpro_spend_weight_runtimes(root: str | Path, *, yes: bool) -> dict[str, Any]:
    if not yes:
        raise ValueError("backfill-dpro-spend-weights requires --yes to mutate metadata.sqlite files")
    return _scan_runtimes(Path(root), write=True)


def _scan_runtimes(root: Path, *, write: bool) -> dict[str, Any]:
    runtimes = []
    totals = {
        "runtime_count": 0,
        "scored_dpro_chunk_count": 0,
        "needs_update_count": 0,
        "updated_count": 0,
        "backup_count": 0,
        "unscored_legacy_count": 0,
        "skipped_count": 0,
    }
    for db_path in _metadata_db_paths(root):
        runtime = _audit_or_backfill_db(db_path, write=write)
        if runtime is None:
            continue
        runtimes.append(runtime)
        totals["runtime_count"] += 1
        for key in ("scored_dpro_chunk_count", "needs_update_count", "updated_count", "backup_count", "unscored_legacy_count", "skipped_count"):
            totals[key] += int(runtime.get(key, 0))
    return {
        "ok": True,
        "mode": "backfill" if write else "audit",
        "root": str(root),
        "updated_fields": list(UPDATED_FIELDS),
        "totals": totals,
        "runtimes": runtimes,
    }


def _metadata_db_paths(root: Path) -> list[Path]:
    paths = []
    for path in root.rglob("metadata.sqlite"):
        parts = set(path.parts)
        if ".git" in parts or ".venv" in parts or "node_modules" in parts:
            continue
        if ".marag" not in parts and "deliverables" not in parts:
            continue
        paths.append(path)
    return sorted(paths)


def _audit_legacy_dpro_db(db_path: Path, *, root: Path) -> dict[str, Any] | None:
    if not db_path.is_file():
        return None
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        if not _has_chunks_table(connection):
            return None
        sources = _source_payloads(connection)
        grouped: dict[str, dict[str, Any]] = {}
        for row in connection.execute("SELECT chunk_id, source_id, payload_json FROM chunks"):
            payload = loads_json(row["payload_json"])
            metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
            if not _is_legacy_dpro_payload(metadata):
                continue
            source_id = str(row["source_id"])
            group = grouped.setdefault(
                source_id,
                {
                    "source_id": source_id,
                    "chunk_count": 0,
                    "project_ids": set(),
                    "product_ids": set(),
                    "sample_chunk_ids": [],
                    "source": sources.get(source_id, {}),
                },
            )
            group["chunk_count"] += 1
            if payload.get("project_id"):
                group["project_ids"].add(str(payload["project_id"]))
            if payload.get("product_id"):
                group["product_ids"].add(str(payload["product_id"]))
            if len(group["sample_chunk_ids"]) < 5:
                group["sample_chunk_ids"].append(str(row["chunk_id"]))

        legacy_sources = [_legacy_source_summary(group, db_path=db_path, root=root) for group in grouped.values()]
        if not legacy_sources:
            return None
        return {
            "runtime_path": str(_runtime_path_for_db(db_path)),
            "metadata_db_path": str(db_path),
            "legacy_chunk_count": sum(int(source["chunk_count"]) for source in legacy_sources),
            "legacy_source_count": len(legacy_sources),
            "raw_dpro_mcp_json_candidate_count": sum(1 for source in legacy_sources if source["reingest_status"] == "raw_dpro_mcp_json_candidate"),
            "derived_summary_count": sum(1 for source in legacy_sources if str(source["reingest_status"]).startswith("derived_")),
            "missing_raw_path_count": sum(1 for source in legacy_sources if source["reingest_status"] == "missing_raw_path"),
            "invalid_json_count": sum(1 for source in legacy_sources if source["reingest_status"] == "invalid_json"),
            "legacy_sources": legacy_sources,
        }
    finally:
        connection.close()


def _audit_or_backfill_db(db_path: Path, *, write: bool) -> dict[str, Any] | None:
    if not db_path.is_file():
        return None
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        if not _has_chunks_table(connection):
            return None
        rows = connection.execute("SELECT chunk_id, payload_json FROM chunks").fetchall()
        updates: list[tuple[str, dict[str, Any]]] = []
        scored_dpro_chunk_count = 0
        unscored = 0
        skipped = 0
        for row in rows:
            payload = loads_json(row["payload_json"])
            metadata = payload.get("metadata") if isinstance(payload.get("metadata"), dict) else {}
            score = metadata.get("market_creative_score") if isinstance(metadata.get("market_creative_score"), dict) else None
            if score is None:
                if metadata.get("market_creative_score_missing") or metadata.get("dpro_like_legacy_market"):
                    unscored += 1
                continue
            if not _looks_like_dpro_chunk(payload, score):
                skipped += 1
                continue
            scored_dpro_chunk_count += 1
            updated_payload = _payload_with_spend_weight(payload)
            if updated_payload != payload:
                updates.append((str(row["chunk_id"]), updated_payload))

        backup_path = ""
        if write and updates:
            backup_path = _backup_db(db_path)
            for chunk_id, payload in updates:
                connection.execute("UPDATE chunks SET payload_json = ? WHERE chunk_id = ?", (dumps_json(payload), chunk_id))
            connection.commit()

        return {
            "runtime_path": str(_runtime_path_for_db(db_path)),
            "metadata_db_path": str(db_path),
            "scored_dpro_chunk_count": scored_dpro_chunk_count,
            "needs_update_count": len(updates),
            "updated_count": len(updates) if write else 0,
            "backup_count": 1 if backup_path else 0,
            "backup_path": backup_path,
            "unscored_legacy_count": unscored,
            "skipped_count": skipped,
            "updated_fields": list(UPDATED_FIELDS),
            "skip_reason": "" if updates or unscored else "no scored DPro chunks requiring spend-weight fields",
        }
    finally:
        connection.close()


def _source_payloads(connection: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    if connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='sources'").fetchone() is None:
        return {}
    sources = {}
    for row in connection.execute("SELECT source_id, payload_json FROM sources"):
        payload = loads_json(row["payload_json"])
        sources[str(row["source_id"])] = payload if isinstance(payload, dict) else {}
    return sources


def _is_legacy_dpro_payload(metadata: dict[str, Any]) -> bool:
    if metadata.get("market_creative_score"):
        return False
    return bool(metadata.get("market_creative_score_missing") or metadata.get("dpro_like_legacy_market"))


def _legacy_source_summary(group: dict[str, Any], *, db_path: Path, root: Path) -> dict[str, Any]:
    source = group["source"] if isinstance(group.get("source"), dict) else {}
    raw_path = str(source.get("raw_path") or "")
    resolved_path = _resolve_path(raw_path, root=root, db_path=db_path)
    status, candidate_count = _legacy_reingest_status(resolved_path)
    project_ids = sorted(group["project_ids"])
    product_ids = sorted(group["product_ids"])
    runtime_path = _runtime_path_for_db(db_path)
    return {
        "source_id": group["source_id"],
        "chunk_count": group["chunk_count"],
        "project_ids": project_ids,
        "product_ids": product_ids,
        "sample_chunk_ids": group["sample_chunk_ids"],
        "source_type": source.get("source_type", ""),
        "locator": source.get("locator", ""),
        "raw_path": raw_path,
        "resolved_raw_path": str(resolved_path) if resolved_path else "",
        "candidate_creative_count": candidate_count,
        "reingest_status": status,
        "recommended_action": _legacy_reingest_action(
            status=status,
            runtime_path=runtime_path,
            raw_path=resolved_path,
            project_id=project_ids[0] if project_ids else "",
            product_id=product_ids[0] if product_ids else "",
        ),
    }


def _resolve_path(raw_path: str, *, root: Path, db_path: Path) -> Path | None:
    if not raw_path:
        return None
    candidates = [Path(raw_path)]
    if not Path(raw_path).is_absolute():
        candidates.extend([root / raw_path, db_path.parent / raw_path])
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def _legacy_reingest_status(path: Path | None) -> tuple[str, int]:
    if path is None:
        return "missing_raw_path", 0
    suffix = path.suffix.lower()
    if suffix not in {".json", ".jsonl"}:
        return "derived_summary_not_raw_dpro", 0
    if suffix == ".jsonl":
        return "derived_summary_not_raw_dpro", 0
    try:
        payload = loads_json(path.read_text(encoding="utf-8"))
    except Exception:
        return "invalid_json", 0
    if isinstance(payload, dict) and isinstance(payload.get("chunks"), list):
        return "derived_chunk_bundle_not_raw_dpro", 0
    from marketing_agentic_rag_os.rag.market_scoring import extract_dpro_creatives

    extracted = extract_dpro_creatives(payload)
    candidate_count = len(extracted.get("creatives", []))
    if candidate_count:
        return "raw_dpro_mcp_json_candidate", candidate_count
    return "unsupported_json_not_raw_dpro", 0


def _legacy_reingest_action(
    *,
    status: str,
    runtime_path: Path,
    raw_path: Path | None,
    project_id: str,
    product_id: str,
) -> str:
    if status == "raw_dpro_mcp_json_candidate" and raw_path is not None and project_id and product_id:
        return (
            f"MARAG_DATA_DIR={runtime_path} uv run marag ingest-dpro-mcp-json "
            f"--project-id {project_id} --product-id {product_id} --path {raw_path}"
        )
    if status == "raw_dpro_mcp_json_candidate":
        return "Raw DPro MCP JSON exists, but project_id/product_id is missing; inspect source before ingest."
    if status == "missing_raw_path":
        return "Locate the original DPro MCP JSON or re-collect via DPro MCP before ingest."
    return "Do not auto-reingest derived summaries; locate original DPro MCP JSON or re-collect via DPro MCP."


def _payload_with_spend_weight(payload: dict[str, Any]) -> dict[str, Any]:
    updated = json.loads(json.dumps(payload, ensure_ascii=False))
    metadata = updated.setdefault("metadata", {})
    score = metadata.setdefault("market_creative_score", {})
    cost = _number(metadata.get("cost", score.get("cost", 0.0)))
    cost_difference = _number(metadata.get("cost_difference", score.get("cost_difference", 0.0)))
    spend = cost if cost > 0 else cost_difference
    spend_signal = classify_dpro_spend(spend)
    components = score.get("components") if isinstance(score.get("components"), dict) else {}
    priority_weight = strategy_priority_weight(
        dpro_reference_weight=spend_signal["dpro_reference_weight"],
        product_fit=_number(components.get("product_fit", 0.5)),
        semantic_fit=_number(score.get("semantic_fit_score", 0.5)),
        acquisition_intent_score=_number(components.get("acquisition_intent_score", metadata.get("acquisition_intent_score", 0.5))),
        transition_quality_score=_number(components.get("transition_quality_score", metadata.get("transition_quality_score", 0.5))),
        sustained_delivery_score=_number(components.get("sustained_delivery_score", metadata.get("sustained_delivery_score", 0.5))),
        competition_multiplier=_number(score.get("competition_multiplier", 1.0)),
        risk_multiplier=_number(score.get("risk_multiplier", 1.0)),
        status=str(score.get("status") or "usable"),
    )
    claim_policy = claim_policy_for_dpro_spend_signal()
    score.update(spend_signal)
    score.update(
        {
            "score_formula_version": DPRO_SPEND_WEIGHT_FORMULA_VERSION,
            "strategy_priority_weight": priority_weight,
            "claim_policy": claim_policy,
            "usable_for_claim": False,
        }
    )
    for key in UPDATED_FIELDS:
        if key in score:
            metadata[key] = score[key]
    evidence_metadata = updated.setdefault("evidence_metadata", {})
    for key in UPDATED_FIELDS:
        if key in score:
            evidence_metadata[key] = score[key]
    if isinstance(metadata.get("evidence_metadata"), dict):
        for key in UPDATED_FIELDS:
            if key in score:
                metadata["evidence_metadata"][key] = score[key]
    return updated


def _looks_like_dpro_chunk(payload: dict[str, Any], score: dict[str, Any]) -> bool:
    return (
        payload.get("domain") == "market"
        or payload.get("modality") == "dpro_cr"
        or score.get("score_type") == "market_creative_opportunity"
    )


def _has_chunks_table(connection: sqlite3.Connection) -> bool:
    row = connection.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='chunks'").fetchone()
    return row is not None


def _backup_db(db_path: Path) -> str:
    from datetime import datetime, timezone

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = db_path.with_name(f"{db_path.name}.bak-{stamp}")
    shutil.copy2(db_path, backup)
    return str(backup)


def _runtime_path_for_db(db_path: Path) -> Path:
    return db_path.parent.parent if db_path.parent.name == "db" else db_path.parent


def _number(value: Any) -> float:
    if value in (None, "") or isinstance(value, bool):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
