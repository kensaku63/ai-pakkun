"""Local LanceDB vector store for chunk vectors."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import lancedb
import pyarrow as pa

from marketing_agentic_rag_os.config import RuntimeConfig


@dataclass(frozen=True)
class ChunkVectorRecord:
    chunk_id: str
    source_id: str
    project_id: str
    product_id: str
    domain: str
    chunk_type: str
    text: str
    vector: list[float]
    embedding_provider: str
    embedding_model: str
    embedding_dim: int
    schema_version: str
    content_hash: str
    created_at: str


@dataclass(frozen=True)
class MarketingVectorRecord:
    vector_id: str
    record_type: str
    record_id: str
    project_id: str
    product_id: str
    run_id: str
    vector_role: str
    source_type: str
    demand_cluster_id: str
    voice_id: str
    text: str
    vector: list[float]
    embedding_provider: str
    embedding_model: str
    embedding_dim: int
    schema_version: str
    content_hash: str
    created_at: str


class LanceDBVectorStore:
    """Chunk vector table backed by local LanceDB."""

    legacy_table_name = "chunks"
    legacy_marketing_table_name = "marketing_vectors"

    def __init__(self, config: RuntimeConfig | None = None) -> None:
        self.config = config or RuntimeConfig.from_env()
        self.config.ensure_runtime_dirs()
        self._db = lancedb.connect(str(self.config.lancedb_dir))

    @property
    def table_name(self) -> str:
        return self._vector_space_table_name("chunks")

    @property
    def marketing_table_name(self) -> str:
        return self._vector_space_table_name("marketing_vectors")

    @property
    def expected_provider(self) -> str:
        return self.config.embedding_provider

    @property
    def expected_model(self) -> str:
        return self.config.embedding_model

    @property
    def expected_dim(self) -> int:
        return self.config.embedding_dim

    @property
    def expected_schema_version(self) -> str:
        return self.config.embedding_schema_version

    @property
    def canonical_vector_space_id(self) -> str:
        return self.config.canonical_embedding_space_id

    def ensure_schema(self) -> None:
        if self.table_name in self._table_names():
            table = self._db.open_table(self.table_name)
            self._validate_table_dimension(table)
            return

        self._db.create_table(
            self.table_name,
            schema=self._schema(),
            mode="create",
        )

    def upsert_chunk_vector(
        self,
        *,
        chunk_id: str,
        source_id: str,
        project_id: str,
        product_id: str,
        domain: str,
        chunk_type: str,
        text: str,
        vector: list[float],
        embedding_provider: str,
        embedding_model: str,
        embedding_dim: int,
        schema_version: str,
        content_hash: str,
        created_at: str,
    ) -> ChunkVectorRecord:
        self.ensure_schema()
        self._validate_vector_space(
            vector=vector,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=embedding_dim,
            schema_version=schema_version,
        )

        record = ChunkVectorRecord(
            chunk_id=chunk_id,
            source_id=source_id,
            project_id=project_id,
            product_id=product_id,
            domain=domain,
            chunk_type=chunk_type,
            text=text,
            vector=[float(value) for value in vector],
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=embedding_dim,
            schema_version=schema_version,
            content_hash=content_hash,
            created_at=created_at,
        )

        table = self._db.open_table(self.table_name)
        table.delete(f"chunk_id = {self._quote(chunk_id)}")
        table.add([self._record_to_row(record)])
        return record

    def get_chunk_vector(self, chunk_id: str) -> dict[str, Any] | None:
        self.ensure_schema()
        for row in self._rows_for_table(self.table_name):
            if row["chunk_id"] == chunk_id:
                return row
        if self.config.allow_legacy_vector_fallback:
            for row in self._legacy_rows_if_compatible(self.legacy_table_name):
                if row["chunk_id"] == chunk_id:
                    return row
        return None

    def list_chunk_vectors(
        self,
        project_id: str | None = None,
        product_id: str | None = None,
    ) -> list[dict[str, Any]]:
        self.ensure_schema()
        rows = self._rows_for_table(self.table_name)
        if self.config.allow_legacy_vector_fallback:
            rows.extend(self._legacy_rows_if_compatible(self.legacy_table_name))
        rows = self._dedupe_rows(rows, "chunk_id")
        if project_id is not None:
            rows = [row for row in rows if row["project_id"] == project_id]
        if product_id is not None:
            rows = [row for row in rows if row["product_id"] == product_id]
        return rows

    def search_by_vector(
        self,
        vector: list[float],
        project_id: str | None = None,
        product_id: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if len(vector) != self.expected_dim:
            raise ValueError(
                f"Query vector dimension mismatch: expected {self.expected_dim}, got {len(vector)}"
            )
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        self.ensure_schema()
        results = self._search_table(self.table_name, vector, self._where_clause(project_id, product_id), top_k)
        if results:
            return results
        if self.config.allow_legacy_vector_fallback and self._legacy_table_is_compatible(self.legacy_table_name):
            return self._search_table(self.legacy_table_name, vector, self._where_clause(project_id, product_id), top_k)
        return []

    def audit_chunk_vector_coverage(self, chunks: list[Any]) -> dict[str, Any]:
        rows = self._rows_for_table(self.table_name)
        row_by_chunk_id = {str(row.get("chunk_id")): row for row in rows if row.get("chunk_id")}
        stale_chunk_ids: list[str] = []
        missing_chunk_ids: list[str] = []
        embedded = 0
        for chunk in chunks:
            chunk_id = str(getattr(chunk, "chunk_id", ""))
            if not chunk_id:
                continue
            row = row_by_chunk_id.get(chunk_id)
            if row is None:
                missing_chunk_ids.append(chunk_id)
                continue
            if self._is_stale_chunk_vector(chunk, row):
                stale_chunk_ids.append(chunk_id)
                continue
            embedded += 1

        total = len([chunk for chunk in chunks if getattr(chunk, "chunk_id", "")])
        return {
            "total_chunks": total,
            "embedded_chunks": embedded,
            "missing_vectors": len(missing_chunk_ids),
            "stale_vectors": len(stale_chunk_ids),
            "active_vector_table": self.table_name,
            "provider": self.expected_provider,
            "model": self.expected_model,
            "dim": self.expected_dim,
            "schema_version": self.expected_schema_version,
            "ok": total == embedded and not missing_chunk_ids and not stale_chunk_ids,
            "missing_chunk_ids": missing_chunk_ids,
            "stale_chunk_ids": stale_chunk_ids,
        }

    def ensure_marketing_schema(self) -> None:
        if self.marketing_table_name in self._table_names():
            table = self._db.open_table(self.marketing_table_name)
            self._validate_table_dimension(table)
            return

        self._db.create_table(
            self.marketing_table_name,
            schema=self._marketing_schema(),
            mode="create",
        )

    def upsert_marketing_vector(
        self,
        *,
        vector_id: str,
        record_type: str,
        record_id: str,
        project_id: str,
        product_id: str,
        run_id: str,
        vector_role: str,
        source_type: str = "",
        demand_cluster_id: str = "",
        voice_id: str = "",
        text: str,
        vector: list[float],
        embedding_provider: str,
        embedding_model: str,
        embedding_dim: int,
        schema_version: str,
        content_hash: str,
        created_at: str,
    ) -> MarketingVectorRecord:
        self.ensure_marketing_schema()
        self._validate_vector_space(
            vector=vector,
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=embedding_dim,
            schema_version=schema_version,
        )
        record = MarketingVectorRecord(
            vector_id=vector_id,
            record_type=record_type,
            record_id=record_id,
            project_id=project_id,
            product_id=product_id,
            run_id=run_id,
            vector_role=vector_role,
            source_type=source_type,
            demand_cluster_id=demand_cluster_id,
            voice_id=voice_id,
            text=text,
            vector=[float(value) for value in vector],
            embedding_provider=embedding_provider,
            embedding_model=embedding_model,
            embedding_dim=embedding_dim,
            schema_version=schema_version,
            content_hash=content_hash,
            created_at=created_at,
        )
        table = self._db.open_table(self.marketing_table_name)
        table.delete(f"vector_id = {self._quote(vector_id)}")
        table.add([self._marketing_record_to_row(record)])
        return record

    def list_marketing_vectors(
        self,
        *,
        project_id: str | None = None,
        product_id: str | None = None,
        record_type: str | None = None,
        run_id: str | None = None,
        demand_cluster_id: str | None = None,
        voice_id: str | None = None,
    ) -> list[dict[str, Any]]:
        self.ensure_marketing_schema()
        rows = self._rows_for_table(self.marketing_table_name)
        if self.config.allow_legacy_vector_fallback:
            rows.extend(self._legacy_rows_if_compatible(self.legacy_marketing_table_name))
        rows = self._dedupe_rows(rows, "vector_id")
        filters = {
            "project_id": project_id,
            "product_id": product_id,
            "record_type": record_type,
            "run_id": run_id,
            "demand_cluster_id": demand_cluster_id,
            "voice_id": voice_id,
        }
        for key, value in filters.items():
            if value is not None:
                rows = [row for row in rows if row[key] == value]
        return rows

    def search_marketing_vectors(
        self,
        vector: list[float],
        *,
        project_id: str | None = None,
        product_id: str | None = None,
        record_type: str | None = None,
        run_id: str | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if len(vector) != self.expected_dim:
            raise ValueError(
                f"Query vector dimension mismatch: expected {self.expected_dim}, got {len(vector)}"
            )
        if top_k <= 0:
            raise ValueError("top_k must be greater than zero")

        self.ensure_marketing_schema()
        where_clause = self._marketing_where_clause(project_id, product_id, record_type, run_id)
        results = self._search_table(self.marketing_table_name, vector, where_clause, top_k)
        if results:
            return results
        if self.config.allow_legacy_vector_fallback and self._legacy_table_is_compatible(self.legacy_marketing_table_name):
            return self._search_table(self.legacy_marketing_table_name, vector, where_clause, top_k)
        return []

    def _search_table(
        self,
        table_name: str,
        vector: list[float],
        where_clause: str,
        top_k: int,
    ) -> list[dict[str, Any]]:
        table = self._db.open_table(table_name)
        self._validate_table_dimension(table)
        query = (
            table.search([float(value) for value in vector])
            .where(where_clause)
            .limit(top_k)
        )
        return query.to_arrow().to_pylist()

    def _table_names(self) -> list[str]:
        response = self._db.list_tables()
        return list(getattr(response, "tables", response))

    def _rows_for_table(self, table_name: str) -> list[dict[str, Any]]:
        if table_name not in self._table_names():
            return []
        return self._db.open_table(table_name).to_arrow().to_pylist()

    def _legacy_rows_if_compatible(self, table_name: str) -> list[dict[str, Any]]:
        if not self._legacy_table_is_compatible(table_name):
            return []
        rows = self._rows_for_table(table_name)
        return [
            row
            for row in rows
            if row.get("embedding_provider") == self.expected_provider
            and row.get("embedding_model") == self.expected_model
            and row.get("embedding_dim") == self.expected_dim
            and row.get("schema_version") == self.expected_schema_version
        ]

    def _legacy_table_is_compatible(self, table_name: str) -> bool:
        if table_name not in self._table_names():
            return False
        table = self._db.open_table(table_name)
        return "vector" in table.schema.names and table.schema.field("vector").type.list_size == self.expected_dim

    @staticmethod
    def _dedupe_rows(rows: list[dict[str, Any]], key: str) -> list[dict[str, Any]]:
        deduped: dict[Any, dict[str, Any]] = {}
        for row in rows:
            deduped[row.get(key)] = row
        return [row for row in deduped.values() if row.get(key) is not None]

    def _vector_space_table_name(self, base: str) -> str:
        provider = self._safe_identifier(self.expected_provider)
        model = self._safe_identifier(self.expected_model)
        version = self._safe_identifier(self.expected_schema_version)
        return f"{base}__{provider}__{model}__{self.expected_dim}__v{version}"

    def _is_stale_chunk_vector(self, chunk: Any, row: dict[str, Any]) -> bool:
        if row.get("content_hash") != getattr(chunk, "content_hash", ""):
            return True
        if (
            row.get("embedding_provider") != self.expected_provider
            or row.get("embedding_model") != self.expected_model
            or int(row.get("embedding_dim") or 0) != self.expected_dim
            or str(row.get("schema_version") or "") != self.expected_schema_version
        ):
            return True
        metadata = getattr(chunk, "metadata", {}) or {}
        chunk_canonical = metadata.get("canonical_embedding_space") if isinstance(metadata, dict) else None
        if chunk_canonical is not None:
            return chunk_canonical != {
                "provider": row.get("embedding_provider"),
                "model": row.get("embedding_model"),
                "dim": int(row.get("embedding_dim") or 0),
                "schema_version": str(row.get("schema_version") or ""),
            }
        if self.config.vector_space_strict and self.config.is_canonical_embedding_space:
            return True
        return False

    def _schema(self) -> pa.Schema:
        return pa.schema(
            [
                pa.field("chunk_id", pa.string()),
                pa.field("source_id", pa.string()),
                pa.field("project_id", pa.string()),
                pa.field("product_id", pa.string()),
                pa.field("domain", pa.string()),
                pa.field("chunk_type", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), self.expected_dim)),
                pa.field("embedding_provider", pa.string()),
                pa.field("embedding_model", pa.string()),
                pa.field("embedding_dim", pa.int32()),
                pa.field("schema_version", pa.string()),
                pa.field("content_hash", pa.string()),
                pa.field("created_at", pa.string()),
            ]
        )

    def _marketing_schema(self) -> pa.Schema:
        return pa.schema(
            [
                pa.field("vector_id", pa.string()),
                pa.field("record_type", pa.string()),
                pa.field("record_id", pa.string()),
                pa.field("project_id", pa.string()),
                pa.field("product_id", pa.string()),
                pa.field("run_id", pa.string()),
                pa.field("vector_role", pa.string()),
                pa.field("source_type", pa.string()),
                pa.field("demand_cluster_id", pa.string()),
                pa.field("voice_id", pa.string()),
                pa.field("text", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), self.expected_dim)),
                pa.field("embedding_provider", pa.string()),
                pa.field("embedding_model", pa.string()),
                pa.field("embedding_dim", pa.int32()),
                pa.field("schema_version", pa.string()),
                pa.field("content_hash", pa.string()),
                pa.field("created_at", pa.string()),
            ]
        )

    def _validate_table_dimension(self, table: Any) -> None:
        vector_field = table.schema.field("vector")
        table_dim = vector_field.type.list_size
        if table_dim != self.expected_dim:
            raise ValueError(
                f"LanceDB vector table dimension mismatch: expected {self.expected_dim}, got {table_dim}"
            )

    def _validate_vector_space(
        self,
        *,
        vector: list[float],
        embedding_provider: str,
        embedding_model: str,
        embedding_dim: int,
        schema_version: str,
    ) -> None:
        if len(vector) != embedding_dim:
            raise ValueError(
                f"Vector length does not match embedding_dim: length {len(vector)}, embedding_dim {embedding_dim}"
            )
        if embedding_dim != self.expected_dim:
            raise ValueError(
                f"Embedding dimension mismatch: expected {self.expected_dim}, got {embedding_dim}"
            )
        if embedding_provider != self.expected_provider:
            raise ValueError(
                f"Embedding provider mismatch: expected {self.expected_provider}, got {embedding_provider}"
            )
        if embedding_model != self.expected_model:
            raise ValueError(
                f"Embedding model mismatch: expected {self.expected_model}, got {embedding_model}"
            )
        if schema_version != self.expected_schema_version:
            raise ValueError(
                f"Embedding schema version mismatch: expected {self.expected_schema_version}, got {schema_version}"
            )

    def _where_clause(self, project_id: str | None, product_id: str | None) -> str:
        filters = [
            f"embedding_provider = {self._quote(self.expected_provider)}",
            f"embedding_model = {self._quote(self.expected_model)}",
            f"embedding_dim = {self.expected_dim}",
            f"schema_version = {self._quote(self.expected_schema_version)}",
        ]
        if project_id is not None:
            filters.append(f"project_id = {self._quote(project_id)}")
        if product_id is not None:
            filters.append(f"product_id = {self._quote(product_id)}")
        return " AND ".join(filters)

    def _marketing_where_clause(
        self,
        project_id: str | None,
        product_id: str | None,
        record_type: str | None,
        run_id: str | None,
    ) -> str:
        filters = [
            f"embedding_provider = {self._quote(self.expected_provider)}",
            f"embedding_model = {self._quote(self.expected_model)}",
            f"embedding_dim = {self.expected_dim}",
            f"schema_version = {self._quote(self.expected_schema_version)}",
        ]
        if project_id is not None:
            filters.append(f"project_id = {self._quote(project_id)}")
        if product_id is not None:
            filters.append(f"product_id = {self._quote(product_id)}")
        if record_type is not None:
            filters.append(f"record_type = {self._quote(record_type)}")
        if run_id is not None:
            filters.append(f"run_id = {self._quote(run_id)}")
        return " AND ".join(filters)

    @staticmethod
    def _quote(value: str) -> str:
        return "'" + value.replace("'", "''") + "'"

    @staticmethod
    def _safe_identifier(value: str) -> str:
        normalized = "".join(character if character.isalnum() else "_" for character in value.lower())
        return "_".join(part for part in normalized.split("_") if part) or "unknown"

    @staticmethod
    def _record_to_row(record: ChunkVectorRecord) -> dict[str, Any]:
        return {
            "chunk_id": record.chunk_id,
            "source_id": record.source_id,
            "project_id": record.project_id,
            "product_id": record.product_id,
            "domain": record.domain,
            "chunk_type": record.chunk_type,
            "text": record.text,
            "vector": record.vector,
            "embedding_provider": record.embedding_provider,
            "embedding_model": record.embedding_model,
            "embedding_dim": record.embedding_dim,
            "schema_version": record.schema_version,
            "content_hash": record.content_hash,
            "created_at": record.created_at,
        }

    @staticmethod
    def _marketing_record_to_row(record: MarketingVectorRecord) -> dict[str, Any]:
        return {
            "vector_id": record.vector_id,
            "record_type": record.record_type,
            "record_id": record.record_id,
            "project_id": record.project_id,
            "product_id": record.product_id,
            "run_id": record.run_id,
            "vector_role": record.vector_role,
            "source_type": record.source_type,
            "demand_cluster_id": record.demand_cluster_id,
            "voice_id": record.voice_id,
            "text": record.text,
            "vector": record.vector,
            "embedding_provider": record.embedding_provider,
            "embedding_model": record.embedding_model,
            "embedding_dim": record.embedding_dim,
            "schema_version": record.schema_version,
            "content_hash": record.content_hash,
            "created_at": record.created_at,
        }
