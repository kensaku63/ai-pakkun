"""Absolute DPro spend tiers and internal acquisition-proxy weighting."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


DPRO_SPEND_WEIGHT_SCHEMA_VERSION = "dpro_spend_weight_v0.3.1"
DPRO_SPEND_WEIGHT_FORMULA_VERSION = "absolute_spend_reference_weight_v0.3.1"
DPRO_SPEND_CURVE_SHAPE = "singularity_like_late_acceleration_v0.3.1"
DPRO_STRONG_REFERENCE_MIN_TIER_CODE = "B5"
DPRO_STRONG_REFERENCE_TIER_CODES = frozenset({"B5", "B6", "B7", "B8"})
DPRO_STRONG_STRATEGY_PRIORITY_WEIGHT_MIN = 0.3
DPRO_STRONG_REFERENCE_BLOCKED_STATUSES = frozenset(
    {"market_learning_only", "reject_for_product_strategy", "do_not_use_for_this_brief"}
)


@dataclass(frozen=True)
class DProSpendTier:
    code: str
    lower_yen: float
    upper_yen: float | None
    label: str
    internal_roas_hypothesis_band: str
    reference_start: float
    reference_end: float
    strategy_start: float
    strategy_end: float
    interpolation_exp: float = 2.0


DPRO_SPEND_TIERS: tuple[DProSpendTier, ...] = (
    DProSpendTier("B0", 0, 100_000, "noise_test_lte_120_internal", "120%以下", 0.03, 0.045, 0.02, 0.035),
    DProSpendTier("B1", 100_000, 500_000, "light_validation_120_130_internal", "120-130%", 0.045, 0.075, 0.035, 0.06),
    DProSpendTier("B2", 500_000, 1_000_000, "emerging_signal_around_150_internal", "約150%", 0.075, 0.115, 0.06, 0.095),
    DProSpendTier("B3", 1_000_000, 2_000_000, "validated_signal_170_190_internal", "170-190%", 0.115, 0.18, 0.095, 0.15),
    DProSpendTier("B4", 2_000_000, 3_000_000, "strong_mid_hit_around_200_internal", "約200%", 0.18, 0.28, 0.15, 0.24),
    DProSpendTier("B5", 3_000_000, 5_000_000, "big_hit_critical_zone_220_280_internal", "220-280%", 0.28, 0.44, 0.24, 0.38, 2.4),
    DProSpendTier("B6", 5_000_000, 10_000_000, "big_hit_300_plus_internal", "300%+", 0.44, 0.66, 0.38, 0.58, 2.4),
    DProSpendTier("B7", 10_000_000, 20_000_000, "top_priority_400_plus_internal", "400%+", 0.66, 0.92, 0.58, 0.82, 2.4),
    DProSpendTier("B8", 20_000_000, None, "benchmark_500_plus_hypothesis_internal", "500%+仮説", 0.92, 0.995, 0.82, 0.95, 4.0),
)


def classify_dpro_spend(spend_yen: float | int | None) -> dict[str, Any]:
    spend = max(float(spend_yen or 0.0), 0.0)
    tier = _tier_for_spend(spend)
    reference_weight = _tier_weight(spend, tier, tier.reference_start, tier.reference_end)
    strategy_range_weight = _tier_weight(spend, tier, tier.strategy_start, tier.strategy_end)
    return {
        "dpro_spend_weight_schema_version": DPRO_SPEND_WEIGHT_SCHEMA_VERSION,
        "dpro_spend_curve_shape": DPRO_SPEND_CURVE_SHAPE,
        "dpro_spend_yen": round(spend, 4),
        "dpro_spend_tier_code": tier.code,
        "dpro_spend_tier_label": tier.label,
        "dpro_reference_weight": round(reference_weight, 4),
        "dpro_reference_weight_range": [tier.reference_start, tier.reference_end],
        "strategy_priority_weight_range": [tier.strategy_start, tier.strategy_end],
        "strategy_priority_tier_weight": round(strategy_range_weight, 4),
        "internal_roas_hypothesis_band": tier.internal_roas_hypothesis_band,
        "internal_label_only": True,
        "public_safe_label": "high_exposure_market_observation",
    }


def is_strong_dpro_reference(score: dict[str, Any] | None) -> bool:
    if not isinstance(score, dict):
        return False
    if str(score.get("status") or "") in DPRO_STRONG_REFERENCE_BLOCKED_STATUSES:
        return False
    tier_code = _tier_code_from_score(score)
    if tier_code not in DPRO_STRONG_REFERENCE_TIER_CODES:
        return False
    return _number(score.get("strategy_priority_weight")) >= DPRO_STRONG_STRATEGY_PRIORITY_WEIGHT_MIN


def strategy_priority_weight(
    *,
    dpro_reference_weight: float,
    product_fit: float,
    semantic_fit: float,
    acquisition_intent_score: float,
    transition_quality_score: float,
    sustained_delivery_score: float,
    competition_multiplier: float,
    risk_multiplier: float,
    status: str,
) -> float:
    if status in {"market_learning_only", "reject_for_product_strategy", "do_not_use_for_this_brief"}:
        return 0.0
    if product_fit < 0.12 or semantic_fit < 0.15:
        return 0.0

    product_multiplier = _clamp(0.35 + 0.65 * product_fit, 0.0, 1.0)
    semantic_multiplier = _clamp(0.35 + 0.65 * semantic_fit, 0.0, 1.0)
    acquisition_multiplier = _clamp(0.45 + 0.55 * acquisition_intent_score, 0.0, 1.0)
    transition_multiplier = _clamp(0.70 + 0.30 * transition_quality_score, 0.0, 1.0)
    sustained_multiplier = _clamp(0.70 + 0.30 * sustained_delivery_score, 0.0, 1.0)
    priority = (
        dpro_reference_weight
        * product_multiplier
        * semantic_multiplier
        * acquisition_multiplier
        * transition_multiplier
        * sustained_multiplier
        * _clamp(competition_multiplier, 0.0, 1.0)
        * _clamp(risk_multiplier, 0.0, 1.0)
    )
    return round(_clamp(priority, 0.0, 0.95), 4)


def claim_policy_for_dpro_spend_signal() -> dict[str, Any]:
    return {
        "evidence_state": "market_observation",
        "signal_type": "internal_acquisition_proxy_signal",
        "public_claim_eligible": False,
        "internal_tier_label_only": True,
        "internal_roas_hypothesis_publicly_visible": False,
        "owned_outcome_required_for_performance_claim": True,
        "not_owned_outcome": True,
        "forbidden_public_claims": [
            "ROAS",
            "CVR",
            "CPA",
            "sales",
            "revenue",
            "profit",
            "No.1",
            "guaranteed_outcome",
            "proven_result",
        ],
        "public_rewrite_label": "DPro上で高消化額・高露出として観測された訴求傾向",
    }


def public_dpro_score_view(score: dict[str, Any]) -> dict[str, Any]:
    public = redact_internal_dpro_fields(score)
    public["claim_policy"] = claim_policy_for_dpro_spend_signal()
    return public


def redact_internal_dpro_fields(payload: Any) -> Any:
    if isinstance(payload, dict):
        return {
            key: redact_internal_dpro_fields(value)
            for key, value in payload.items()
            if key != "internal_roas_hypothesis_band"
        }
    if isinstance(payload, list):
        return [redact_internal_dpro_fields(value) for value in payload]
    return payload


def _tier_for_spend(spend: float) -> DProSpendTier:
    if spend <= DPRO_SPEND_TIERS[0].upper_yen:
        return DPRO_SPEND_TIERS[0]
    for tier in DPRO_SPEND_TIERS[1:]:
        if tier.upper_yen is None:
            return tier
        if tier.lower_yen <= spend < tier.upper_yen:
            return tier
    return DPRO_SPEND_TIERS[-1]


def _tier_code_from_score(score: dict[str, Any]) -> str:
    explicit = score.get("dpro_spend_tier_code")
    if explicit:
        return str(explicit)
    spend = score.get("dpro_spend_yen")
    if spend is None:
        return ""
    return str(classify_dpro_spend(_number(spend))["dpro_spend_tier_code"])


def _tier_weight(spend: float, tier: DProSpendTier, start: float, end: float) -> float:
    if tier.upper_yen is None:
        if spend <= tier.lower_yen:
            return start
        t = 1.0 - ((tier.lower_yen / spend) ** tier.interpolation_exp)
        return start + (end - start) * _clamp(t, 0.0, 1.0)
    if tier.upper_yen <= tier.lower_yen:
        return end
    if spend <= tier.lower_yen:
        return start
    if spend >= tier.upper_yen:
        return end
    t = (spend - tier.lower_yen) / (tier.upper_yen - tier.lower_yen)
    return start + (end - start) * (t ** tier.interpolation_exp)


def _clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, float(value)))


def _number(value: Any) -> float:
    if value in (None, "") or isinstance(value, bool):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
