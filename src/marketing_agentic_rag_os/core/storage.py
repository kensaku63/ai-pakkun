"""SQLite metadata repositories for Milestone 1 local storage."""

from __future__ import annotations

import sqlite3
from dataclasses import asdict, dataclass, fields, replace
from pathlib import Path
from typing import Generic, TypeVar

from marketing_agentic_rag_os.config import RuntimeConfig
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.json_utils import dumps_json, loads_json
from marketing_agentic_rag_os.core.models import (
    AgentRun,
    AggregateVectorRef,
    Asset,
    Chunk,
    CreativeOutcome,
    DemandHypothesis,
    EvaluationLog,
    Experiment,
    GenerationLog,
    Hypothesis,
    Insight,
    LearningRecord,
    N1Voice,
    OwnerFeedbackLog,
    Reflection,
    RetrievalLog,
    SelfRefineRun,
    Source,
    ToolCallLog,
)
from marketing_agentic_rag_os.core.timestamps import utc_now

T = TypeVar("T")


@dataclass(frozen=True)
class TableSpec:
    table: str
    id_field: str
    id_prefix: str
    columns: tuple[str, ...]


TABLE_SPECS: dict[type[object], TableSpec] = {
    Source: TableSpec(
        table="sources",
        id_field="source_id",
        id_prefix="src",
        columns=(
            "source_id",
            "project_id",
            "product_id",
            "source_type",
            "ownership",
            "locator",
            "raw_path",
            "content_hash",
            "created_at",
        ),
    ),
    Chunk: TableSpec(
        table="chunks",
        id_field="chunk_id",
        id_prefix="chk",
        columns=(
            "chunk_id",
            "source_id",
            "project_id",
            "product_id",
            "domain",
            "modality",
            "chunk_type",
            "content_hash",
            "created_at",
        ),
    ),
    Insight: TableSpec(
        table="insights",
        id_field="insight_id",
        id_prefix="ins",
        columns=("insight_id", "project_id", "product_id", "insight_type", "created_at"),
    ),
    Asset: TableSpec(
        table="assets",
        id_field="asset_id",
        id_prefix="ast",
        columns=("asset_id", "project_id", "product_id", "source_id", "asset_type", "created_at"),
    ),
    Hypothesis: TableSpec(
        table="hypotheses",
        id_field="hypothesis_id",
        id_prefix="hyp",
        columns=("hypothesis_id", "project_id", "product_id", "hypothesis_type", "status", "created_at", "updated_at"),
    ),
    SelfRefineRun: TableSpec(
        table="self_refine_runs",
        id_field="self_refine_run_id",
        id_prefix="srr",
        columns=("self_refine_run_id", "project_id", "product_id", "hypothesis_id", "status", "created_at", "updated_at"),
    ),
    Reflection: TableSpec(
        table="reflections",
        id_field="reflection_id",
        id_prefix="ref",
        columns=("reflection_id", "project_id", "product_id", "created_at"),
    ),
    CreativeOutcome: TableSpec(
        table="creative_outcomes",
        id_field="creative_outcome_id",
        id_prefix="out",
        columns=("creative_outcome_id", "project_id", "product_id", "output_type", "status", "created_at", "updated_at"),
    ),
    DemandHypothesis: TableSpec(
        table="demand_hypotheses",
        id_field="demand_hypothesis_id",
        id_prefix="dhp",
        columns=("demand_hypothesis_id", "project_id", "product_id", "run_id", "demand_cluster_id", "status", "created_at", "updated_at"),
    ),
    N1Voice: TableSpec(
        table="n1_voices",
        id_field="n1_voice_id",
        id_prefix="n1v",
        columns=("n1_voice_id", "project_id", "product_id", "run_id", "demand_hypothesis_id", "demand_cluster_id", "role", "created_at", "updated_at"),
    ),
    Experiment: TableSpec(
        table="experiments",
        id_field="experiment_id",
        id_prefix="exp",
        columns=("experiment_id", "project_id", "product_id", "run_id", "voice_id", "demand_cluster_id", "output_type", "status", "created_at", "updated_at"),
    ),
    LearningRecord: TableSpec(
        table="learning_records",
        id_field="learning_record_id",
        id_prefix="lrn",
        columns=("learning_record_id", "project_id", "product_id", "run_id", "scope", "learning_type", "status", "created_at", "updated_at"),
    ),
    AggregateVectorRef: TableSpec(
        table="aggregate_vector_refs",
        id_field="aggregate_vector_ref_id",
        id_prefix="avr",
        columns=("aggregate_vector_ref_id", "project_id", "product_id", "run_id", "demand_cluster_id", "vector_role", "record_type", "record_id", "source_type", "created_at"),
    ),
    AgentRun: TableSpec(
        table="agent_runs",
        id_field="agent_run_id",
        id_prefix="agr",
        columns=("agent_run_id", "project_id", "product_id", "agent_name", "status", "created_at", "updated_at"),
    ),
    ToolCallLog: TableSpec(
        table="tool_call_logs",
        id_field="tool_call_log_id",
        id_prefix="tcl",
        columns=("tool_call_log_id", "project_id", "product_id", "agent_run_id", "tool_name", "status", "created_at"),
    ),
    RetrievalLog: TableSpec(
        table="retrieval_logs",
        id_field="retrieval_log_id",
        id_prefix="rtl",
        columns=("retrieval_log_id", "project_id", "product_id", "agent_run_id", "created_at"),
    ),
    GenerationLog: TableSpec(
        table="generation_logs",
        id_field="generation_log_id",
        id_prefix="gnl",
        columns=("generation_log_id", "project_id", "product_id", "agent_run_id", "created_at"),
    ),
    EvaluationLog: TableSpec(
        table="evaluation_logs",
        id_field="evaluation_log_id",
        id_prefix="evl",
        columns=("evaluation_log_id", "project_id", "product_id", "agent_run_id", "evaluation_type", "created_at"),
    ),
    OwnerFeedbackLog: TableSpec(
        table="owner_feedback_logs",
        id_field="owner_feedback_log_id",
        id_prefix="ofl",
        columns=("owner_feedback_log_id", "project_id", "product_id", "agent_run_id", "created_at"),
    ),
}


class EntityRepository(Generic[T]):
    """Small repository with create/get/list and status update where supported."""

    def __init__(self, connection: sqlite3.Connection, model_type: type[T], spec: TableSpec) -> None:
        self._connection = connection
        self._model_type = model_type
        self._spec = spec

    def create(self, record: T) -> T:
        stored = self._with_id(record)
        payload = dumps_json(asdict(stored))
        columns = (*self._spec.columns, "payload_json")
        placeholders = ", ".join("?" for _ in columns)
        column_names = ", ".join(columns)
        values = [self._column_value(stored, column) for column in self._spec.columns]
        values.append(payload)

        self._connection.execute(
            f"INSERT INTO {self._spec.table} ({column_names}) VALUES ({placeholders})",
            values,
        )
        self._connection.commit()
        return stored

    def get(self, record_id: str) -> T | None:
        cursor = self._connection.execute(
            f"SELECT payload_json FROM {self._spec.table} WHERE {self._spec.id_field} = ?",
            (record_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return self._from_payload(row["payload_json"])

    def list(self, project_id: str, product_id: str | None = None) -> list[T]:
        query = f"SELECT payload_json FROM {self._spec.table} WHERE project_id = ?"
        params: list[str] = [project_id]
        if product_id is not None:
            query += " AND product_id = ?"
            params.append(product_id)
        query += " ORDER BY created_at, " + self._spec.id_field

        cursor = self._connection.execute(query, params)
        return [self._from_payload(row["payload_json"]) for row in cursor.fetchall()]

    def list_all(self, project_id: str | None = None, product_id: str | None = None) -> list[T]:
        query = f"SELECT payload_json FROM {self._spec.table}"
        filters: list[str] = []
        params: list[str] = []
        if project_id is not None:
            filters.append("project_id = ?")
            params.append(project_id)
        if product_id is not None:
            filters.append("product_id = ?")
            params.append(product_id)
        if filters:
            query += " WHERE " + " AND ".join(filters)
        query += " ORDER BY created_at, " + self._spec.id_field

        cursor = self._connection.execute(query, params)
        return [self._from_payload(row["payload_json"]) for row in cursor.fetchall()]

    def update_status(self, record_id: str, status: str) -> T:
        existing = self.get(record_id)
        if existing is None:
            raise KeyError(f"{self._spec.table} record not found: {record_id}")
        if not hasattr(existing, "status"):
            raise TypeError(f"{self._spec.table} records do not have status")

        updates = {"status": status}
        if hasattr(existing, "updated_at"):
            updates["updated_at"] = utc_now()
        updated = replace(existing, **updates)
        payload = dumps_json(asdict(updated))
        columns = [column for column in self._spec.columns if column != self._spec.id_field]
        set_clause = ", ".join(f"{column} = ?" for column in (*columns, "payload_json"))
        values = [self._column_value(updated, column) for column in columns]
        values.append(payload)
        values.append(record_id)
        self._connection.execute(
            f"UPDATE {self._spec.table} SET {set_clause} WHERE {self._spec.id_field} = ?",
            values,
        )
        self._connection.commit()
        return updated

    def update(self, record: T) -> T:
        record_id = getattr(record, self._spec.id_field)
        if not record_id:
            raise ValueError(f"{self._spec.table} update requires {self._spec.id_field}")
        if self.get(record_id) is None:
            raise KeyError(f"{self._spec.table} record not found: {record_id}")

        payload = dumps_json(asdict(record))
        columns = [column for column in self._spec.columns if column != self._spec.id_field]
        set_clause = ", ".join(f"{column} = ?" for column in (*columns, "payload_json"))
        values = [self._column_value(record, column) for column in columns]
        values.append(payload)
        values.append(record_id)
        self._connection.execute(
            f"UPDATE {self._spec.table} SET {set_clause} WHERE {self._spec.id_field} = ?",
            values,
        )
        self._connection.commit()
        return record

    def _with_id(self, record: T) -> T:
        if getattr(record, self._spec.id_field):
            return record

        payload = asdict(record)
        payload.pop(self._spec.id_field, None)
        payload.pop("created_at", None)
        payload.pop("updated_at", None)
        record_id = stable_id(self._spec.id_prefix, self._spec.table, payload)
        return replace(record, **{self._spec.id_field: record_id})

    def _from_payload(self, payload_json: str) -> T:
        payload = loads_json(payload_json)
        valid_fields = {field.name for field in fields(self._model_type)}
        filtered = {key: value for key, value in payload.items() if key in valid_fields}
        return self._model_type(**filtered)

    @staticmethod
    def _column_value(record: T, column: str) -> str | int | float | None:
        value = getattr(record, column)
        if isinstance(value, (dict, list)):
            return dumps_json(value)
        return value


class SQLiteMetadataStore:
    """Owns the local SQLite schema and repositories."""

    def __init__(self, config: RuntimeConfig | None = None) -> None:
        self.config = config or RuntimeConfig.from_env()
        self.config.ensure_runtime_dirs()
        self.connection = sqlite3.connect(self.config.metadata_db_path)
        self.connection.row_factory = sqlite3.Row
        self.initialize()

        self.sources = self.repository(Source)
        self.chunks = self.repository(Chunk)
        self.insights = self.repository(Insight)
        self.assets = self.repository(Asset)
        self.hypotheses = self.repository(Hypothesis)
        self.self_refine_runs = self.repository(SelfRefineRun)
        self.reflections = self.repository(Reflection)
        self.creative_outcomes = self.repository(CreativeOutcome)
        self.demand_hypotheses = self.repository(DemandHypothesis)
        self.n1_voices = self.repository(N1Voice)
        self.experiments = self.repository(Experiment)
        self.learning_records = self.repository(LearningRecord)
        self.aggregate_vector_refs = self.repository(AggregateVectorRef)
        self.agent_runs = self.repository(AgentRun)
        self.tool_call_logs = self.repository(ToolCallLog)
        self.retrieval_logs = self.repository(RetrievalLog)
        self.generation_logs = self.repository(GenerationLog)
        self.evaluation_logs = self.repository(EvaluationLog)
        self.owner_feedback_logs = self.repository(OwnerFeedbackLog)

    @classmethod
    def from_env(cls) -> "SQLiteMetadataStore":
        return cls(RuntimeConfig.from_env())

    def initialize(self) -> None:
        for spec in TABLE_SPECS.values():
            self._create_table(spec)
        self.connection.commit()

    def repository(self, model_type: type[T]) -> EntityRepository[T]:
        spec = TABLE_SPECS[model_type]
        return EntityRepository(self.connection, model_type, spec)

    def close(self) -> None:
        self.connection.close()

    def __enter__(self) -> "SQLiteMetadataStore":
        return self

    def __exit__(self, _exc_type: object, _exc: object, _traceback: object) -> None:
        self.close()

    def _create_table(self, spec: TableSpec) -> None:
        column_defs = []
        for column in spec.columns:
            if column == spec.id_field:
                column_defs.append(f"{column} TEXT PRIMARY KEY")
            else:
                column_defs.append(f"{column} TEXT")
        column_defs.append("payload_json TEXT NOT NULL")
        self.connection.execute(
            f"CREATE TABLE IF NOT EXISTS {spec.table} ({', '.join(column_defs)})"
        )
        self.connection.execute(
            f"CREATE INDEX IF NOT EXISTS idx_{spec.table}_project_product "
            f"ON {spec.table} (project_id, product_id)"
        )
        if "status" in spec.columns:
            self.connection.execute(
                f"CREATE INDEX IF NOT EXISTS idx_{spec.table}_status "
                f"ON {spec.table} (status)"
            )


def initialize_local_storage(config: RuntimeConfig | None = None) -> SQLiteMetadataStore:
    """Create runtime directories, metadata DB, schema, and repository handles."""

    return SQLiteMetadataStore(config=config)


def metadata_db_exists(path: Path) -> bool:
    return path.exists() and path.is_file()
