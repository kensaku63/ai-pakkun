#!/usr/bin/env bash
set -euo pipefail

export MARAG_DATA_DIR="${MARAG_DATA_DIR:-.marag-distribution-smoke}"
export MARAG_RUNTIME_PROFILE="${MARAG_RUNTIME_PROFILE:-dev}"
export MARAG_ALLOW_FAKE_EMBEDDINGS="${MARAG_ALLOW_FAKE_EMBEDDINGS:-1}"
export MARAG_EMBEDDING_PROVIDER="${MARAG_EMBEDDING_PROVIDER:-fake}"
export MARAG_EMBEDDING_MODEL="${MARAG_EMBEDDING_MODEL:-fake-deterministic}"
export MARAG_EMBEDDING_DIM="${MARAG_EMBEDDING_DIM:-16}"
export MARAG_VECTOR_SPACE_STRICT="${MARAG_VECTOR_SPACE_STRICT:-0}"

case "$MARAG_DATA_DIR" in
  .marag-distribution-smoke|*/.marag-distribution-smoke) ;;
  *)
    echo "Refusing to delete MARAG_DATA_DIR=$MARAG_DATA_DIR for distribution fake smoke" >&2
    echo "Set MARAG_DATA_DIR=.marag-distribution-smoke for this smoke test." >&2
    exit 2
    ;;
esac
rm -rf -- "$MARAG_DATA_DIR"

uv run marag ingest_sources --project-id demo --product-id demo --path tests/fixtures/product.md
uv run marag ingest_sources --project-id demo --product-id demo --path tests/fixtures/lp.html --domain lp
uv run marag search_rag --project-id demo --product-id demo --query "USP" --top-k 3
uv run marag create_insights --project-id demo --product-id demo --type auto
uv run marag get_marketing_brief --project-id demo --product-id demo --output-type lp
uv run marag identify_missing_info --project-id demo --product-id demo --target-output lp

TOOLS_JSON="$(printf '{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}\n' | uv run marag-mcp)"
export TOOLS_JSON

python3 - <<'PY'
import json
import os

payload = json.loads(os.environ["TOOLS_JSON"])
tools = {tool["name"] for tool in payload["result"]["tools"]}
expected = {
    "ingest_sources",
    "search_rag",
    "get_evidence",
    "create_insights",
    "get_marketing_brief",
    "identify_missing_info",
}
missing = sorted(expected - tools)
if missing:
    raise SystemExit(f"missing MCP tools: {missing}")
print("distribution fake RAG smoke passed")
PY
