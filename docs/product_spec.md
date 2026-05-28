# Marketing Agentic RAG OS - Product Specification v1.0

## 0. Purpose

Build a marketing-specialized Agentic RAG OS that AI agents can use autonomously to create:

- LPs
- article LPs
- banner ads
- video ads
- marketing strategy
- ad concepts
- sales-writing briefs
- key visual directions

This is not a human-facing Notion knowledge base.
It is an evidence-backed decision substrate for marketing agents.

The system must help agents:

- understand product value
- extract USP and core competence
- identify demand segments where the product can win
- define N1 per demand
- identify existing beliefs and buying barriers
- design new beliefs
- create ad concepts, copy, KV direction, and LP/story structure
- reuse owned-outcome-validated ads and LP structures
- retrieve owned assets
- identify missing information
- learn from hypotheses, outputs, outcomes, feedback, and reflections

## 1. Design philosophy

### 1.1 RAG is an agent decision base

Prioritize:

- fast retrieval
- evidence traceability
- product truth
- demand discovery
- generation-ready knowledge
- missing-info detection
- continuous learning

Do not prioritize:

- beautiful human browsing
- excessive metadata
- separate DBs per domain
- mandatory cloud
- mandatory Notion
- mandatory Supabase
- heavy admin UI

### 1.2 Keep it small but powerful

MVP must remain local-first and useful.

Keep:

- local-first
- LanceDB local
- uv Python
- raw / chunk / insight layers
- minimal metadata
- evidence traceability
- product USP and core competence extraction
- Demand-STP
- N1 deep dive
- existing-belief to new-belief transformation
- LP structure decomposition
- six core tools
- optional Notion sync
- Learning Loop Layer

## 2. Architecture

### 2.1 Storage

Default:

- Vector DB: LanceDB local
- Metadata DB: SQLite or local JSON with tested repository layer
- Raw files: local filesystem
- Embedding: provider adapter
- Production/default embedding provider: Gemini Embedding 2 with `GEMINI_API_KEY`
- Local dev/test embedding provider: deterministic fake embeddings only when `MARAG_EMBEDDING_PROVIDER=fake` is explicitly allowed by `MARAG_RUNTIME_PROFILE=dev|test` or `MARAG_ALLOW_FAKE_EMBEDDINGS=1`
- Runtime: uv Python
- Search interface: CLI first, MCP-compatible interface later

Optional:

- Notion sync
- Supabase adapter
- Qdrant adapter
- DPro adapter
- Squad beyond adapter

### 2.2 One RAG Core

Do not create four independent RAG DBs.

Use one RAG Core with `domain` classification:

- product
- market
- lp
- article_lp
- creative_asset
- creative_outcome
- learning

Search profiles and filters should make it feel specialized without physically splitting the DB.

## 3. Data layers

### 3.1 raw

Original evidence.

Examples:

- URL
- LP HTML
- article LP HTML
- screenshots
- images
- videos
- PDFs
- DPro data
- Squad beyond data
- official site
- official LP
- owned assets
- manually entered product info

Raw evidence must be preserved so every important conclusion can return to source.

### 3.2 chunk

Searchable unit.

Examples:

- LP section
- article LP section
- ad text
- video subtitle
- video on-screen text
- banner text
- image OCR text
- CTA
- offer
- testimonial
- proof
- FAQ
- comparison table
- product explanation
- asset explanation

Chunking should be based on marketing / sales-writing units, not only character count.

### 3.3 insight

Reusable marketing knowledge.

Examples:

- USP
- core competence
- implicit values
- owned-outcome-validated angle
- demand segment
- demand score
- N1 profile
- existing belief
- mental competition
- buying barrier
- new belief
- ad concept
- copy hypothesis
- key visual hypothesis
- LP structure
- market gap
- proof cluster
- asset usage suggestion
- learning
- winning_learning
- losing_learning
- avoidance_rule
- creative_principle

Each insight must have `supporting_chunk_ids`, or be marked as assumption.

## 4. Minimal schema

### 4.1 sources

Fields:

- source_id
- project_id
- product_id
- source_type
- ownership
- locator
- raw_path
- content_hash
- created_at

### 4.2 chunks

Fields:

- chunk_id
- source_id
- project_id
- product_id
- domain
- modality
- chunk_type
- text
- embedding
- embedding_provider
- embedding_model
- embedding_dim
- schema_version
- content_hash
- created_at

### 4.3 insights

Fields:

- insight_id
- project_id
- product_id
- insight_type
- insight_text
- supporting_chunk_ids
- supporting_insight_ids
- confidence
- assumptions
- owner_questions
- next_actions
- created_at

### 4.4 assets

Fields:

- asset_id
- project_id
- product_id
- source_id
- asset_type
- file_path
- usage_hint
- reuse_permission
- created_at

## 5. Metadata policy

Metadata is for retrieval, filtering, and evidence confirmation.
Marketing interpretation should usually be stored as insights or hypotheses.

Required chunk metadata:

- id
- project_id
- product_id
- domain
- source_id
- source_type
- source_locator
- ownership
- modality
- chunk_type
- content_hash
- embedding_provider
- embedding_model
- embedding_dim
- schema_version
- created_at

Optional metadata for ad creatives:

- spend_amount
- impressions
- clicks
- cv
- cvr
- media
- delivery_period
- creative_format

Optional metadata for LP / article LP:

- section_type
- page_order
- cta_position
- scroll_depth_hint

Optional metadata for assets:

- asset_type
- contains_logo
- contains_human
- contains_product
- contains_badge
- reuse_permission

Optional metadata for risky claims:

- legal_risk_level
- claim_risk_type

Do not use metadata for:

- persona
- desire
- pain
- benefit_type
- proof_type
- claim_type
- offer_type
- cta_type
- USP
- core_competence
- positioning
- owned_outcome_validated_angle
- ideal_future
- anxiety
- objection
- demand_segment
- existing_belief
- new_belief

Those are analysis outputs, so store them as insights or hypotheses.

## 6. Required tools

### 6.1 ingest_sources

Purpose:

- ingest URLs, files, DPro data, Squad beyond data, and owned assets

Must:

- store raw
- extract text
- OCR where practical
- transcribe where practical or support transcript input
- ingest skill-generated JSON for article LP blocks, image OCR, GIF OCR, video OCR, video transcripts, and owned-asset descriptions
- chunk
- embed
- add minimal metadata
- prevent duplicates with hashes
- log agent/tool run

Optional inputs include `modality`, `asset_type`, `usage_hint`, `reuse_permission`, and `metadata_path`. These extend the tool without adding new public tool names.

### 6.2 search_rag

Purpose:

- generic and profile-based search

Arguments should include:

- query
- project_id
- product_id
- domain
- source_type
- ownership
- modality
- chunk_type
- target_types
- top_k
- include_logs

Search should combine where practical:

- semantic search
- keyword search
- metadata filter
- source filter
- reranking

Default target types:

- chunks
- insights
- hypotheses
- learnings
- creative_outcomes

Do not search raw logs by default.

Response shape:

- answer
- useful_chunks
- useful_insights
- useful_hypotheses
- useful_learnings
- evidence
- confidence
- missing_info
- recommended_next_action

### 6.3 get_evidence

Purpose:

- return evidence for generated insights, hypotheses, reflections, outcomes, and chunks

Input can be:

- chunk_id
- insight_id
- hypothesis_id
- reflection_id
- creative_outcome_id

Returns:

- original text
- URL
- file path
- screenshot path
- timestamp
- source ID
- supporting chunks
- assumptions if evidence is missing

### 6.4 create_insights

Purpose:

- create reusable marketing knowledge from chunks, evidence, outcomes, and reflections

Must create:

- USP
- core_competence
- demand_segment
- demand_score
- n1_profile
- existing_belief
- mental_competition
- buying_barrier
- new_belief
- owned_outcome_validated_angle
- lp_pattern
- proof_cluster
- concept_hypothesis
- copy_hypothesis
- key_visual_hypothesis
- sales_writing_strategy
- reflection
- learning
- winning_learning
- losing_learning
- avoidance_rule
- creative_principle
- hypothesis status update

### 6.5 get_marketing_brief

Purpose:

- return integrated brief for LP, article LP, banner ad, video ad, and strategy generation

Must include:

- product understanding
- USP
- core competence
- priority demand
- demand score
- N1 profile
- existing belief
- mental competition
- buying barrier
- new belief
- ad concept
- copy direction
- key visual direction
- sales-writing direction
- required proof
- usable owned assets
- reference_article_patterns
- sales_sequence
- owned_asset_recommendations
- image2_brief
- media_coverage_report
- missing information
- owner questions
- relevant_hypotheses
- relevant_winning_learnings
- relevant_losing_learnings
- avoidance_rules
- previous_creative_outcomes
- reflection_summary
- supported_hypotheses
- rejected_or_weakened_hypotheses

### 6.6 identify_missing_info

Purpose:

- identify missing information, missing evidence, missing assets, weak hypotheses, and next research actions

Examples:

- official LP needed
- reference article LP needed, high severity for `target_output="article_lp"`
- competitor LP needed
- media text OCR needed when article LP images/GIF/video exist without OCR/transcript chunks
- testimonials missing
- proof missing
- owned assets missing, medium severity with official HP/LP pull or Image2 generation recommendation
- N1 resolution weak
- DPro creative collection needed
- outcome data missing
- weak new-belief hypothesis
- weak proof hypothesis

## 7. Product Analysis RAG

Goal:

- reveal the product's essential value, not just specs

Prioritize:

- USP
- core competence
- implicit values
- product philosophy
- ideal customer future
- proof
- objection handling
- words usable in ads and LPs

Deep questions:

- Why is this product hard to copy?
- Why can this brand uniquely offer it?
- Why would customers love it?
- Why choose this over competitors?
- What is the hidden advantage?
- What values are behind the product?

Research modes:

- light: official LP, product docs, official site
- standard: official LP, docs, reference article LPs, existing ads
- deep: competitor LPs, competitor ads, reviews, SNS, DPro
- full: product RAG and market RAG together, redefining USP and market position

## 8. Demand-STP Market Analysis

The point of market analysis is not competitor collection or generic STP.
The point is to find the demand where this product can win.

Segment by demand, not by demographic attributes.

A demand includes:

- what the customer wants to achieve
- what they want to avoid
- what they are struggling with
- what they may pay for
- why they need it now
- what alternatives they already consider
- what mental competitors exist
- how strongly product strengths match the demand

Demand scoring axes:

- demand size
- payment possibility
- urgency
- low mental competition
- fit with product strength
- ease of new-belief formation
- creative convertibility
- LP/story convertibility

Each demand output must include:

- demand name
- description
- customer state
- existing belief
- mental competition
- payment willingness
- fit with product
- ease of new-belief formation
- priority score
- reason to target
- risk
- next validation hypothesis

## 9. N1 and belief shift

For each priority demand, define a concrete N1.

N1 is not a generic persona.
N1 is the one concrete person whose buying decision the ad/LP must change.

Analyze:

- profile
- life situation
- current struggle
- desired future
- already tried solutions
- failures
- alternatives compared
- mental competition
- existing belief
- buying barrier
- unspoken anxiety
- resonant words
- non-resonant words
- trusted proof
- distrusted expressions
- required belief shift

Advertising and LPs must transform:

existing belief
→ new belief
→ no reason not to buy now

## 10. Ad concept

Ad concept structure:

Whose existing belief are we changing into what new belief, and why should they choose this product now?

Output:

- target demand
- N1
- existing belief
- buying barrier
- new belief
- core message
- USP to communicate
- benefit to communicate
- required proof
- expressions to avoid
- ad concept
- catch copy
- key visual
- LP first-view direction
- article LP angle
- video ad hook
- CTA

## 11. Copy, key visual, and sales writing

### Copy

Do not start from product features.

Sequence:

1. choose demand
2. define N1
3. understand existing belief
4. identify buying barrier
5. define new belief
6. connect USP / core competence / benefits
7. add proof
8. create copy

Good copy breaks a reason not to buy and creates a new selection standard.

### Key visual

Do not start from appearance.

Reverse-engineer from:

- whether N1 instantly feels it is about them
- whether existing belief is shaken
- whether new belief is intuitive
- whether product strength is visualized
- whether benefit is understood quickly
- whether proof / trust is reinforced
- whether it looks different from competitors

### Sales writing

Structure:

1. enter N1's existing belief
2. make the issue self-relevant
3. verbalize buying barrier
4. show limits of existing options
5. offer a new selection criterion
6. show core competence
7. show USP
8. connect benefit to ideal future
9. prove it
10. remove anxiety
11. create reason to buy now
12. CTA

## 12. LP / Article LP Analysis RAG

Goal:

- decompose LPs and article LPs so a similar structure can be reused

Do not merely summarize.

Targets:

- owned LP
- owned article LP
- competitor LP
- competitor article LP
- reference LP
- reference article LP
- high-exposure DPro article LP reference (exposure proxy, not sales/CV proof)
- Squad beyond owned article LP

Process:

- HTML acquisition
- screenshot
- OCR for image text
- GIF frame text OCR
- video text OCR where practical
- transcription where practical
- section decomposition
- sales-writing structure extraction
- chunking
- embedding
- metadata
- source URL preservation
- reusable template creation

Article LP production gate:

- at least one reference article LP is required
- text-only analysis is not enough when images/GIF/video/PDF are present
- every media item must be OCR/transcribed or explicitly marked `no_text`
- required outputs are `blocks_with_ocr.json`, `chunks.json`, `block_sequence_template.yaml`, `sales_technique_report.md`, and `coverage_report.json`
- extracted structure must include sales techniques, belief shifts, CTA repetition positions, and the role of text inside images/GIF/video

Chunk by sales units:

- first view
- hook
- problem
- empathy
- loss avoidance
- fear appeal
- ideal future
- product introduction
- mechanism
- authority
- proof
- results
- testimonials
- comparison
- FAQ
- offer
- scarcity
- CTA
- postscript
- exit-prevention element

## 13. Owned Asset RAG

The purpose is not asset organization.
The purpose is letting agents find usable materials for ads and LPs.

Targets:

- owned articles
- owned LPs
- owned video ads
- owned banners
- product images
- usage-scene images
- logo
- badges
- authority assets
- testimonial images
- comparison tables
- diagrams
- before-after assets
- representative images
- official website
- official LP
- past CV assets
- folder images/videos/PDFs

MVP treatment:

- support assets table
- ingest local asset files where feasible
- OCR text
- GIF/video/PDF text or transcript ingestion through skill-generated JSON/Markdown
- asset_type
- usage_hint
- reuse_permission
- source_locator
- best_for
- simple metadata
- advanced image understanding is post-MVP

Agent must be able to decide:

- usable asset exists
- usable asset does not exist
- new asset should be created
- asset should be pulled from official HP/LP
- asset can support trust/proof/authority

Production gate:

- LP/article LP/video/banner generation must search `domain=creative_asset` first.
- Missing owned assets should be recorded, not silently ignored.
- If usable assets are absent, agents should recommend official HP/LP extraction or Image2 generation.
- Image2 prompts should use 10 items or fewer and then route generated article LP images through `lp-image-optimizer`.

## 14. Learning Loop Layer

Production Core v0 must include a Learning Loop Layer.

This is the core of the advertising improvement OS.

Loop:

Hypothesis
→ Production
→ Self-Refine
→ Delivery / Outcome
→ Reflection
→ Learning
→ Next hypothesis / production

### 14.1 Hypotheses

Treat hypotheses as first-class data.

Types:

- demand
- n1
- existing_belief
- mental_competition
- buying_barrier
- new_belief
- concept
- hook
- copy
- key_visual
- offer
- cta
- lp_structure
- proof
- sales_writing

Fields:

- hypothesis_id
- project_id
- product_id
- hypothesis_type
- hypothesis_text
- status
- confidence
- priority
- supporting_chunk_ids
- supporting_insight_ids
- contradicting_chunk_ids
- parent_hypothesis_id
- created_from_run_id
- created_at
- updated_at

Statuses:

- proposed
- active
- testing
- supported
- weakened
- rejected
- superseded

### 14.2 Self-Refine

Run Self-Refine for:

- ad concept
- catch copy
- key visual direction
- LP structure
- sales-writing strategy

Flow:

draft
→ evaluate
→ critique
→ refine
→ final

Default iterations: 2 or 3.

Evaluation scores:

- n1_relevance
- belief_shift_power
- usp_clarity
- core_competence_usage
- proof_strength
- mental_competition_advantage
- urgency
- creative_strength
- sales_writing_strength
- risk_level

Fields:

- self_refine_run_id
- project_id
- product_id
- target_type
- target_id
- iteration
- draft_text
- evaluation_scores
- critique_text
- refined_text
- final_text
- evaluator_model
- optimizer_model
- stop_reason
- created_at

Stop conditions:

- max_iterations reached
- evaluator score passes threshold
- improvement delta becomes small
- critiques repeat
- cost limit reached

### 14.3 Reflections

Reflection happens after execution or failure.

Triggers:

- creative win
- creative loss
- creative_outcome above spend threshold
- eval failure
- search failure
- generation failure
- owner feedback
- repeated failed hypothesis
- repeated owned-outcome-validated hypothesis
- market shift

Fields:

- reflection_id
- project_id
- product_id
- reflection_type
- trigger_type
- trigger_id
- reflection_text
- what_worked
- what_failed
- why
- lesson
- next_action
- related_hypothesis_ids
- related_creative_outcome_ids
- supporting_chunk_ids
- confidence
- created_at

Reflection's purpose is not to write a reflection essay.
Its purpose is to leave a lesson usable in the next creative generation.

### 14.4 Learnings

Convert reflections into reusable insights.

Learning insight types:

- learning
- winning_learning
- losing_learning
- avoidance_rule
- creative_principle
- market_learning
- n1_learning
- belief_shift_learning
- retrieval_learning

Examples:

- In this market, assurance for the "do not want to fail" demand works better than cheapness.
- This N1 does not reject because of proof of effect; they reject because they doubt they can continue.
- For this product, user transformation proof works better than expert authority after the hook.

### 14.5 Logs

Save raw logs but do not search them by default.

Cold logs:

- agent_runs
- tool_call_logs
- retrieval_logs
- generation_logs
- evaluation_logs
- owner_feedback_logs

Agent-facing memory:

- chunks
- insights
- hypotheses
- learnings
- creative_outcomes
- reflections

## 15. Creative outcomes

creative_outcomes must connect reality back to hypotheses.

Fields should include:

- creative_outcome_id
- project_id
- product_id
- creative_id
- creative_type
- concept_id
- hypothesis_ids
- self_refine_run_ids
- reflection_ids
- learning_insight_ids
- media
- spend_amount
- impressions
- clicks
- conversions
- ctr
- cvr
- cpa
- roas
- delivery_period
- result_label
- notes
- created_at

## 16. Evals

Add evals for:

- ingestion idempotency
- chunk evidence traceability
- search_rag evidence retrieval
- get_evidence for chunk / insight / hypothesis / reflection / outcome
- evidence-backed insight creation
- get_marketing_brief includes learning
- get_marketing_brief avoids rejected/weakened hypotheses
- Self-Refine logs evaluation, critique, and refinement
- creative_outcome can create reflection
- reflection can create learning insight
- learning insight is searchable
- raw logs are not searched by default

Add files:

- evals/learning_loop_eval.py
- evals/self_refine_eval.py
- evals/reflection_eval.py

## 17. Implementation order

1. Repository setup
2. Core schema and storage
3. Embedding adapter
4. ingest_sources
5. search_rag
6. get_evidence
7. create_insights
8. Product Analysis RAG
9. LP / Article LP Analysis RAG
10. Demand-STP RAG
11. get_marketing_brief
12. Learning Loop Layer
13. CLI / MCP-compatible tools
14. Minimal Notion sync
15. Final evals and docs

## 18. MVP boundary

In scope:

- local-first
- LanceDB
- uv Python
- sources / chunks / insights / assets
- six tools
- product analysis
- LP/article LP analysis
- Demand-STP
- Learning Loop basics
- minimal Notion sync adapter or documented placeholder

Post-MVP:

- advanced owned asset intelligence
- Supabase adapter
- legal-risk deep checker
- detailed Notion dashboard
- full DPro integration
- full Squad beyond integration
- advanced long-term memory pruning
