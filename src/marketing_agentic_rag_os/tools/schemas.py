"""MCP-compatible schemas for the six local tool contracts."""

from __future__ import annotations

from copy import deepcopy
from typing import Any


SIX_TOOL_NAMES = (
    "ingest_sources",
    "search_rag",
    "get_evidence",
    "create_insights",
    "get_marketing_brief",
    "identify_missing_info",
)

TOOL_VERSION = "0.1.0"

ERROR_SCHEMA: dict[str, Any] = {
    "type": "object",
    "required": ["ok", "error", "tool_name"],
    "properties": {
        "ok": {"type": "boolean", "const": False},
        "tool_name": {"type": "string"},
        "error": {
            "type": "object",
            "required": ["code", "message"],
            "properties": {
                "code": {"type": "string"},
                "message": {"type": "string"},
                "details": {"type": "object"},
            },
        },
    },
}


TOOL_SCHEMAS: dict[str, dict[str, Any]] = {
    "ingest_sources": {
        "name": "ingest_sources",
        "description": "Ingest a local text, markdown, HTML, or skill-generated JSON source into the local RAG Core.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["project_id", "product_id", "path"],
            "properties": {
                "project_id": {"type": "string"},
                "product_id": {"type": "string"},
                "path": {"type": "string"},
                "domain": {"type": ["string", "null"]},
                "ownership": {"type": "string", "default": "owned"},
                "modality": {"type": ["string", "null"]},
                "asset_type": {"type": ["string", "null"]},
                "usage_hint": {"type": ["string", "null"]},
                "reuse_permission": {"type": ["string", "null"]},
                "metadata_path": {"type": ["string", "null"]},
                "ingest_kind": {
                    "type": ["string", "null"],
                    "description": "Use dpro_mcp_json to normalize and score a saved DPro MCP JSON payload as market creatives.",
                },
            },
        },
        "output_schema": {
            "type": "object",
            "required": ["source_id", "chunk_count", "raw_path", "duplicate_source"],
            "properties": {
                "source_id": {"type": "string"},
                "chunk_count": {"type": "integer"},
                "raw_path": {"type": "string"},
                "duplicate_source": {"type": "boolean"},
                "embedding_provider": {"type": "string"},
                "embedding_model": {"type": "string"},
                "embedding_dim": {"type": "integer"},
                "asset_id": {"type": ["string", "null"]},
                "source_ids": {"type": "array", "items": {"type": "string"}},
                "chunk_ids": {"type": "array", "items": {"type": "string"}},
                "creative_count": {"type": "integer"},
                "wrapper": {"type": "string"},
                "pagination": {"type": "object"},
                "skipped_duplicate_chunk_count": {"type": "integer"},
            },
        },
    },
    "search_rag": {
        "name": "search_rag",
        "description": "Search chunks, insights, hypotheses, learnings, and creative outcomes in the single local RAG Core.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["query"],
            "properties": {
                "query": {"type": "string"},
                "project_id": {"type": ["string", "null"]},
                "product_id": {"type": ["string", "null"]},
                "domain": {"type": ["string", "null"]},
                "source_type": {"type": ["string", "null"]},
                "ownership": {"type": ["string", "null"]},
                "modality": {"type": ["string", "null"]},
                "chunk_type": {"type": ["string", "null"]},
                "target_types": {"type": ["array", "null"], "items": {"type": "string"}},
                "top_k": {"type": "integer", "default": 5, "minimum": 1},
                "include_logs": {"type": "boolean", "default": False},
                "allow_keyword_fallback": {
                    "type": "boolean",
                    "default": False,
                    "description": "Diagnostic-only fallback for human recovery/debugging when canonical Gemini vectors are missing. Results must not be used as marketing brief evidence.",
                },
            },
        },
        "output_schema": {
            "type": "object",
            "required": ["answer", "useful_chunks", "evidence", "confidence", "missing_info"],
            "properties": {
                "answer": {"type": "string"},
                "useful_chunks": {"type": "array", "items": {"type": "object"}},
                "useful_insights": {"type": "array", "items": {"type": "object"}},
                "useful_hypotheses": {"type": "array", "items": {"type": "object"}},
                "useful_learnings": {"type": "array", "items": {"type": "object"}},
                "useful_creative_outcomes": {"type": "array", "items": {"type": "object"}},
                "evidence": {"type": "array", "items": {"type": "object"}},
                "confidence": {"type": "number"},
                "missing_info": {"type": "array", "items": {"type": "string"}},
                "recommended_next_action": {"type": ["string", "null"]},
            },
        },
    },
    "get_evidence": {
        "name": "get_evidence",
        "description": "Return evidence and provenance for a source_id, chunk_id, insight_id, hypothesis_id, reflection_id, or creative_outcome_id.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["id"],
            "properties": {
                "id": {
                    "type": "string",
                    "description": "Any supported evidence target ID: source, chunk, insight, hypothesis, reflection, or creative outcome.",
                }
            },
        },
        "output_schema": {
            "type": "object",
            "required": ["found", "target_type", "target_id"],
            "properties": {
                "found": {"type": "boolean"},
                "target_type": {"type": "string"},
                "target_id": {"type": "string"},
                "source": {"type": "object"},
                "insight": {"type": "object"},
                "hypothesis": {"type": "object"},
                "reflection": {"type": "object"},
                "creative_outcome": {"type": "object"},
                "metadata": {"type": "object"},
                "evidence_metadata": {"type": "object"},
                "source_evidence_metadata": {"type": "object"},
                "evidence_origin": {"type": "string"},
                "evidence_kind": {"type": "string"},
                "trust_tier": {"type": "string"},
                "performance_proxy_strength": {"type": "number"},
                "commercial_signal_tier": {"type": "string"},
                "dpro_spend_tier_code": {"type": "string"},
                "dpro_reference_weight": {"type": "number"},
                "strategy_priority_weight": {"type": "number"},
                "public_safe_label": {"type": "string"},
                "claim_policy": {"type": "object"},
                "reuse_permission": {"type": "string"},
                "usage_policy": {"type": "string"},
                "not_direct_cvr_proof": {"type": "boolean"},
                "learning_evidence_status": {"type": "string"},
                "outcome_validation_source": {"type": "string"},
                "owned_outcome_validated": {"type": "boolean"},
                "learning_record_id": {"type": "string"},
                "learning_insight_ids": {"type": "array", "items": {"type": "string"}},
                "supporting_chunks": {"type": "array", "items": {"type": "object"}},
                "related_hypothesis_ids": {"type": "array", "items": {"type": "string"}},
                "related_creative_outcome_ids": {"type": "array", "items": {"type": "string"}},
                "related_reflection_ids": {"type": "array", "items": {"type": "string"}},
                "assumptions": {"type": "array", "items": {"type": "string"}},
            },
        },
    },
    "create_insights": {
        "name": "create_insights",
        "description": "Create or reuse evidence-backed marketing insights from ingested chunks.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["project_id", "product_id"],
            "properties": {
                "project_id": {"type": "string"},
                "product_id": {"type": "string"},
                "insight_type": {"type": ["string", "null"], "default": "auto"},
                "query": {"type": ["string", "null"]},
                "domain": {"type": ["string", "null"]},
                "chunk_ids": {"type": ["array", "null"], "items": {"type": "string"}},
                "source_ids": {"type": ["array", "null"], "items": {"type": "string"}},
                "max_insights": {"type": "integer", "default": 10, "minimum": 1},
            },
        },
        "output_schema": {
            "type": "object",
            "required": ["created_insights", "reused_insights", "evidence_chunk_ids"],
            "properties": {
                "created_insights": {"type": "array", "items": {"type": "object"}},
                "reused_insights": {"type": "array", "items": {"type": "object"}},
                "skipped_count": {"type": "integer"},
                "evidence_chunk_ids": {"type": "array", "items": {"type": "string"}},
                "assumptions": {"type": "array", "items": {"type": "string"}},
                "owner_questions": {"type": "array", "items": {"type": "string"}},
                "next_actions": {"type": "array", "items": {"type": "string"}},
                "confidence_summary": {"type": "object"},
            },
        },
    },
    "get_marketing_brief": {
        "name": "get_marketing_brief",
        "description": "Assemble an evidence-backed marketing brief from product truth, demand, learnings, outcomes, and missing information.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["project_id", "product_id"],
            "properties": {
                "project_id": {"type": "string"},
                "product_id": {"type": "string"},
                "output_type": {"type": "string", "default": "lp"},
                "target_audience": {"type": ["string", "null"]},
                "auto_create_insights": {"type": "boolean", "default": True},
                "run_id": {"type": ["string", "null"]},
                "product_slug": {"type": ["string", "null"]},
                "input_manifest": {"type": ["string", "null"]},
                "export_dir": {"type": ["string", "null"]},
            },
        },
        "output_schema": {
            "type": "object",
            "required": ["product_understanding", "usp", "new_belief", "evidence", "confidence"],
            "properties": {
                "product_understanding": {"type": "object"},
                "usp": {"type": "object"},
                "core_competence": {"type": "object"},
                "priority_demand": {"type": "object"},
                "demand_score": {"type": "object"},
                "n1_profile": {"type": "object"},
                "existing_belief": {"type": "object"},
                "buying_barrier": {"type": "object"},
                "new_belief": {"type": "object"},
                "ad_concept": {"type": "object"},
                "copy_direction": {"type": "object"},
                "key_visual_direction": {"type": "object"},
                "sales_writing_direction": {"type": "object"},
                "required_proof": {"type": "array", "items": {"type": "object"}},
                "high_exposure_fit_creatives": {"type": "array", "items": {"type": "object"}},
                "dpro_acquisition_winner_proxies": {"type": "array", "items": {"type": "object"}},
                "dpro_high_exposure_market_observations": {"type": "array", "items": {"type": "object"}},
                "dpro_objective_breakdown": {"type": "object"},
                "dpro_budget_expansion_patterns": {"type": "array", "items": {"type": "object"}},
                "dpro_performance_backed_angles": {"type": "array", "items": {"type": "object"}},
                "dpro_direct_response_hooks": {"type": "array", "items": {"type": "object"}},
                "dpro_article_lp_winning_structures": {"type": "array", "items": {"type": "object"}},
                "dpro_risk_adjusted_opportunities": {"type": "array", "items": {"type": "object"}},
                "dpro_proxy_disclaimer": {"type": "string"},
                "market_scan_summary": {"type": "object"},
                "dpro_appeal_axis_map": {"type": "object"},
                "dpro_reference_article_lps": {"type": "array", "items": {"type": "object"}},
                "dpro_risk_warnings": {"type": "array", "items": {"type": "object"}},
                "usable_owned_assets": {"type": "array", "items": {"type": "object"}},
                "reference_article_patterns": {"type": "array", "items": {"type": "object"}},
                "sales_sequence": {"type": "array", "items": {"type": "object"}},
                "owned_asset_recommendations": {"type": "array", "items": {"type": "object"}},
                "image2_brief": {"type": "object"},
                "media_coverage_report": {"type": "object"},
                "agent_work_order": {"type": "object"},
                "n1_concept_hypothesis": {"type": "object"},
                "new_cognition_map": {"type": "object"},
                "concept_proof_plan": {"type": "object"},
                "what_we_learn": {"type": "object"},
                "reference_constraints": {"type": "object"},
                "sales_atom_sequence": {"type": "array", "items": {"type": "object"}},
                "image_slot_plan": {"type": "object"},
                "qa_gates": {"type": "array", "items": {"type": "object"}},
                "decision_engine": {"type": "object"},
                "demand_voice_map": {"type": "object"},
                "creative_vector_map": {"type": "object"},
                "experiment_matrix": {"type": "array", "items": {"type": "object"}},
                "tracking_plan": {"type": "object"},
                "shot_board": {"type": "array", "items": {"type": "object"}},
                "image_prompts": {"type": "array", "items": {"type": "object"}},
                "retrieval_audit_summary": {"type": "array", "items": {"type": "object"}},
                "missing_information": {"type": "array", "items": {"type": "object"}},
                "relevant_winning_learnings": {"type": "array", "items": {"type": "object"}},
                "relevant_losing_learnings": {"type": "array", "items": {"type": "object"}},
                "avoidance_rules": {"type": "array", "items": {"type": "object"}},
                "rejected_or_weakened_hypotheses": {"type": "array", "items": {"type": "object"}},
                "evidence": {"type": "array", "items": {"type": "object"}},
                "confidence": {"type": "number"},
            },
        },
    },
    "identify_missing_info": {
        "name": "identify_missing_info",
        "description": "Identify missing evidence, weak hypotheses, missing assets, owner questions, and next actions.",
        "input_schema": {
            "type": "object",
            "additionalProperties": False,
            "required": ["project_id", "product_id"],
            "properties": {
                "project_id": {"type": "string"},
                "product_id": {"type": "string"},
                "target_output": {"type": ["string", "null"]},
                "domain": {"type": ["string", "null"]},
            },
        },
        "output_schema": {
            "type": "object",
            "required": ["missing_info", "weak_hypotheses", "missing_evidence", "owner_questions"],
            "properties": {
                "missing_info": {"type": "array", "items": {"type": "object"}},
                "weak_hypotheses": {"type": "array", "items": {"type": "object"}},
                "missing_evidence": {"type": "array", "items": {"type": "object"}},
                "missing_assets": {"type": "array", "items": {"type": "object"}},
                "learning_warnings": {"type": "array", "items": {"type": "object"}},
                "owner_questions": {"type": "array", "items": {"type": "string"}},
                "recommended_next_actions": {"type": "array", "items": {"type": "string"}},
                "confidence": {"type": "number"},
            },
        },
    },
}

TOOL_IDEMPOTENCY: dict[str, str] = {
    "ingest_sources": "Idempotent by project_id, product_id, and content hash; duplicate sources are reused.",
    "search_rag": "Read-only; repeated calls may log tool calls but do not change searchable RAG records.",
    "get_evidence": "Read-only; repeated calls may log tool calls but do not change evidence records.",
    "create_insights": "Idempotent for matching insight type, text, and supporting chunks; matching insights are reused.",
    "get_marketing_brief": "Deterministic for current local state; may auto-create missing heuristic insights unless disabled.",
    "identify_missing_info": "Read-only analysis over current local state; repeated calls may log tool calls.",
}

TOOL_EXAMPLES: dict[str, list[dict[str, Any]]] = {
    "ingest_sources": [
        {"project_id": "demo", "product_id": "demo", "path": "tests/fixtures/product.md"},
        {"project_id": "demo", "product_id": "demo", "path": "dpro-mcp-result.json", "ingest_kind": "dpro_mcp_json"},
    ],
    "search_rag": [
        {"project_id": "demo", "product_id": "demo", "query": "USP", "top_k": 5}
    ],
    "get_evidence": [
        {"id": "chk_example"},
        {"id": "src_example"},
    ],
    "create_insights": [
        {"project_id": "demo", "product_id": "demo", "insight_type": "auto", "max_insights": 10}
    ],
    "get_marketing_brief": [
        {"project_id": "demo", "product_id": "demo", "output_type": "lp"}
    ],
    "identify_missing_info": [
        {"project_id": "demo", "product_id": "demo", "target_output": "lp"}
    ],
}

for tool_name, schema in TOOL_SCHEMAS.items():
    schema["version"] = TOOL_VERSION
    schema["error_schema"] = deepcopy(ERROR_SCHEMA)
    schema["idempotency"] = TOOL_IDEMPOTENCY[tool_name]
    schema["examples"] = deepcopy(TOOL_EXAMPLES[tool_name])


def get_tool_schemas() -> dict[str, dict[str, Any]]:
    """Return a defensive copy of the six MCP-compatible tool schemas."""

    return deepcopy(TOOL_SCHEMAS)
