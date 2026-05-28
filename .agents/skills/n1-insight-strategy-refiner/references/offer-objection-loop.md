# Offer Objection Loop

Use this reference when the owner wants skeptical N1 roleplay, direct sales, or "今すぐ買わない理由がない" strategy refinement.

## Serious Mode Default

This skill defaults to serious mode. Use separate subagents for the three core critics whenever the runtime supports subagents. Single-agent roleplay is only a fallback and must be labeled `FALLBACK_MAIN_AGENT_ROLEPLAY`.

The main agent owns synthesis and product/offer decisions. Critic subagents only attack the offer, expose objections, and report what would make them buy or still refuse.

## Three N1 Critics

Run at least three distinct skeptical N1-adjacent critics:

1. `busy_buyer`: wants the result but has no time or attention.
2. `anxious_buyer`: wants safety, certainty, and low regret.
3. `value_skeptic`: sees alternatives, free content, cheaper competitors, or doing nothing.

For some products, add a fourth critic:

- `identity_guardian`: afraid the purchase makes them look naive, fake, desperate, uncultured, irresponsible, or low-status.

## Round Structure

Each round must include:

- current offer pitch in 5-8 lines;
- each critic's reaction;
- strongest objection;
- hidden objection behind the stated objection;
- what would make them say "conditional buy";
- required change type;
- revised offer or strategy;
- re-sell result.

## Subagent Assignment

Give each critic only the necessary product/offer context and the current pitch. Do not tell them the intended answer. Ask them to maximize the strongest honest reason not to buy.

Use these assignments:

- `busy_buyer_subagent`: "I am interested, but I am overloaded. I will postpone unless this removes decisions now."
- `anxious_buyer_subagent`: "I want the outcome, but I fear failure, regret, embarrassment, safety, or hidden commitment."
- `value_skeptic_subagent`: "I compare price, alternatives, free content, doing nothing, and competitors. I reject vague value."

Each subagent returns:

- buyability score 1-5;
- stated objection;
- hidden objection;
- exact line that made them resist;
- what would make them conditional-buy;
- required change type;
- whether the change is copy, offer, product, CTA, proof, or owner/legal.

## Change Type Taxonomy

Separate changes into:

- `copy_change`: wording, framing, hook, order.
- `offer_presentation_change`: same product, clearer package or proof order.
- `product_change`: deliverable, support, format, guarantee, onboarding, included assets.
- `pricing_change`: price, plan, split pay, deposit, trial, anchor.
- `cta_flow_change`: checkout, form, diagnosis, call, application, feasibility check.
- `proof_change`: source, demonstration, case, authority, sample, audit, comparison.
- `legal_or_owner_confirmation`: refund, safety, medical/financial/legal, certification, claims.

Never hide product changes inside copy decisions.

## Stop Rule

Continue rounds until one of these is true:

- all critics are `buy` or `conditional_buy`;
- remaining objections require owner/legal/product decisions;
- the product cannot ethically or practically satisfy the N1;
- evidence is too weak and must be collected first.

## Direct Sales Scoring

Use this score per critic:

| Score | Meaning |
|---|---|
| 5 | Would buy now with current CTA |
| 4 | Conditional buy if one concrete condition is met |
| 3 | Interested but still likely delays |
| 2 | Understands but chooses competitor/status quo |
| 1 | Rejects the premise |

The final strategy should not pass if any core critic remains below 4 unless the reason is marked as an owner-side blocker.

## Required Summary

End with:

- `resolved_objections`;
- `remaining_objections`;
- `copy_changes`;
- `offer_or_product_changes`;
- `human_side_adjustments`;
- `do_not_claim`;
- `final_buyability_score`.
