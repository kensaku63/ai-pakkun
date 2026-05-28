# Goal: Complete Production Core v0 of Marketing Agentic RAG OS

## Final outcome

Build and ship Production Core v0 of the Marketing Agentic RAG OS.

The system must let AI agents ingest, search, reason over, generate from, evaluate, and learn from marketing knowledge for:

- product analysis
- market / demand analysis
- LP and article LP analysis
- owned asset retrieval
- ad concept creation
- copy direction
- key visual direction
- sales-writing strategy
- learning from creative outcomes

The end state is not a static RAG.
The end state is a learning advertising improvement OS.

## Core loop

The OS must support this loop:

Product evidence
→ Market evidence
→ Demand-STP
→ N1
→ Existing belief
→ Buying barrier
→ New belief
→ Hypotheses
→ Creative / brief generation
→ Self-Refine
→ Creative outcome
→ Reflection
→ Learning
→ Next hypothesis / next creative

## Non-negotiable architecture

- local-first
- OSS-friendly
- uv Python
- one RAG Core
- LanceDB local as default vector DB
- embedding provider adapter
- Gemini Embedding 2 as default provider
- optional Notion sync
- optional Supabase adapter
- optional DPro adapter
- optional Squad beyond adapter
- no mandatory cloud dependency for local MVP

## Required core tables/entities

Minimum core entities:

- sources
- chunks
- insights
- assets

Learning Loop entities:

- hypotheses
- self_refine_runs
- reflections
- creative_outcomes
- agent_runs
- tool_call_logs
- retrieval_logs
- generation_logs
- evaluation_logs
- owner_feedback_logs

## Required tool surface

Implement or expose these six tools:

1. ingest_sources
2. search_rag
3. get_evidence
4. create_insights
5. get_marketing_brief
6. identify_missing_info

A local CLI is acceptable first.
MCP-compatible structure should be documented and easy to expose later.

## Done when

Production Core v0 is complete when:

- uv sync works
- package imports successfully
- local fixture ingestion works
- search_rag works
- get_evidence works
- create_insights works
- get_marketing_brief works
- identify_missing_info works
- product analysis workflow works with fixtures
- LP / article LP analysis workflow works with fixtures
- Demand-STP workflow works with fixtures
- hypotheses are saved with status
- generated outputs can pass through Self-Refine
- Self-Refine logs evaluation, critique, and refinement
- creative_outcomes connect to hypotheses
- creative_outcomes can create reflections
- reflections can create learning insights
- learning insights are searchable
- get_marketing_brief uses winning / losing learnings and avoidance rules
- rejected / weakened hypotheses are not reused uncritically
- raw logs are saved but excluded from default search
- evidence traceability is maintained
- README explains setup, env vars, sample data, CLI/MCP usage, and limitations
- docs/distribution_run_log.md has final verification status
