"""Vector-first marketing decision engine for article LP production."""

from __future__ import annotations

import csv
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig, validate_embedding_runtime
from marketing_agentic_rag_os.core.hashes import content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import (
    AggregateVectorRef,
    Chunk,
    DemandHypothesis,
    Experiment,
    Insight,
    N1Voice,
    RetrievalLog,
)
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.timestamps import utc_now
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider
from marketing_agentic_rag_os.rag.outcome_policy import (
    EXTERNAL_MARKET_OBSERVATION_ONLY,
    OWNED_OUTCOME_VALIDATED,
    is_learning_record_usable_for_query_expansion,
    learning_record_evidence_status,
    learning_record_validation_source,
)
from marketing_agentic_rag_os.rag.dpro_spend_weighting import is_strong_dpro_reference
from marketing_agentic_rag_os.rag.market_scoring import (
    is_unscored_dpro_like_market_chunk as _market_scoring_unscored_dpro_like,
    market_creative_score_from_chunk,
    market_signal_score_for_retrieved_chunk,
)


DEFAULT_RUN_ID = "default-run"
SOURCE_TYPE_ORDER = ("product_evidence", "dpro_cr", "reference_article", "ocr_image_text")
TOP_K = 8


@dataclass(frozen=True)
class DecisionEngineRequest:
    project_id: str
    product_id: str
    output_type: str = "article_lp"
    run_id: str | None = None
    product_slug: str | None = None
    input_manifest: str | None = None
    export_dir: str | None = None
    top_k: int = TOP_K


@dataclass(frozen=True)
class DecisionEngineResponse:
    decision_engine: dict[str, Any]
    demand_voice_map: dict[str, Any]
    creative_vector_map: dict[str, Any]
    experiment_matrix: list[dict[str, Any]]
    tracking_plan: dict[str, Any]
    shot_board: list[dict[str, Any]]
    image_prompts: list[dict[str, Any]]
    retrieval_audit_summary: list[dict[str, Any]]


def run_marketing_decision_engine(
    request: DecisionEngineRequest,
    *,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> DecisionEngineResponse:
    runtime_config = config or RuntimeConfig.from_env()
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)
    try:
        run_id = request.run_id or DEFAULT_RUN_ID
        product_slug = request.product_slug or request.product_id
        chunks = metadata_store.chunks.list_all(request.project_id, request.product_id)
        if runtime_config.vector_space_strict:
            validate_embedding_runtime(runtime_config, operation="run_marketing_decision_engine")
            coverage = vectors.audit_chunk_vector_coverage(chunks)
            if not coverage["ok"]:
                raise RuntimeError(
                    "canonical vector missing / run reembed-vectors "
                    f"(active_vector_table={coverage['active_vector_table']}, "
                    f"total_chunks={coverage['total_chunks']}, "
                    f"missing_vectors={coverage['missing_vectors']}, "
                    f"stale_vectors={coverage['stale_vectors']})"
                )
        insights = metadata_store.insights.list_all(request.project_id, request.product_id)
        learning_records = metadata_store.learning_records.list_all(None, None)
        if not chunks:
            return _blocked_response(request, run_id, product_slug, "no_chunks")

        chunk_vectors = {row["chunk_id"]: row for row in vectors.list_chunk_vectors(request.project_id, request.product_id)}
        enriched_chunks = [_enrich_chunk(chunk, chunk_vectors.get(chunk.chunk_id)) for chunk in chunks]
        candidate_demands = _candidate_demands(enriched_chunks, insights, product_slug)
        demand_records: list[DemandHypothesis] = []
        voice_records: list[N1Voice] = []
        experiment_records: list[Experiment] = []
        retrieval_audit: list[dict[str, Any]] = []
        aggregate_refs: list[AggregateVectorRef] = []

        for index, candidate in enumerate(candidate_demands[:5], start=1):
            demand_id = stable_id("dhp", request.project_id, request.product_id, run_id, candidate["demand_text"])
            cluster_id = candidate["demand_cluster_id"] or f"demand_cluster_{index:03d}"
            evidence_triangle = buildEvidenceTriangle(
                query=candidate["voice"],
                project_id=request.project_id,
                product_id=request.product_id,
                chunks=enriched_chunks,
                vector_store=vectors,
                embedding_provider=provider,
                top_k=request.top_k,
            )
            demand_score = _score_demand(evidence_triangle, candidate)
            demand = DemandHypothesis(
                demand_hypothesis_id=demand_id,
                project_id=request.project_id,
                product_id=request.product_id,
                run_id=run_id,
                demand_cluster_id=cluster_id,
                demand_text=candidate["demand_text"],
                status="candidate",
                score=demand_score,
                evidence_triangle=evidence_triangle,
                source_chunk_ids=_triangle_chunk_ids(evidence_triangle),
                source_insight_ids=candidate.get("source_insight_ids", []),
                assumptions=candidate.get("assumptions", []),
            )
            demand = _upsert(metadata_store.demand_hypotheses, demand, "demand_hypothesis_id")
            demand_records.append(demand)
            _upsert_marketing_vector(
                vectors,
                provider,
                record_type="demand_hypothesis",
                record_id=demand.demand_hypothesis_id,
                project_id=request.project_id,
                product_id=request.product_id,
                run_id=run_id,
                vector_role="demand_hypothesis",
                demand_cluster_id=cluster_id,
                text=demand.demand_text,
            )

            voice = _voice_from_candidate(
                request=request,
                run_id=run_id,
                product_slug=product_slug,
                demand=demand,
                candidate=candidate,
                evidence_triangle=evidence_triangle,
            )
            voice_records.append(_upsert(metadata_store.n1_voices, voice, "n1_voice_id"))
            _upsert_marketing_vector(
                vectors,
                provider,
                record_type="n1_voice",
                record_id=voice.n1_voice_id,
                project_id=request.project_id,
                product_id=request.product_id,
                run_id=run_id,
                vector_role="n1_voice",
                demand_cluster_id=cluster_id,
                voice_id=voice.n1_voice_id,
                text=voice.voice,
            )
            retrieval_audit.append(
                _log_retrieval(
                    metadata_store,
                    request=request,
                    run_id=run_id,
                    decision_id=f"{voice.n1_voice_id}_evidence_triangle",
                    query=voice.voice,
                    evidence_triangle=evidence_triangle,
                    reason="Built evidence triangle across product, market, reference article, and OCR/image text.",
                    top_k=request.top_k,
                )
            )
            aggregate_refs.extend(
                buildAggregateVectorForDemandCluster(
                    project_id=request.project_id,
                    product_id=request.product_id,
                    run_id=run_id,
                    demand_cluster_id=cluster_id,
                    evidence_triangle=evidence_triangle,
                    chunks_by_id={chunk["chunk_id"]: chunk for chunk in enriched_chunks},
                    vector_store=vectors,
                    embedding_provider=provider,
                    store=metadata_store,
                )
            )

        voice_records = _assign_voice_roles(voice_records)
        for voice in voice_records:
            voice = _upsert(metadata_store.n1_voices, voice, "n1_voice_id")
            experiment = _experiment_from_voice(request, run_id, product_slug, voice)
            experiment_records.append(_upsert(metadata_store.experiments, experiment, "experiment_id"))
            _upsert_marketing_vector(
                vectors,
                provider,
                record_type="experiment",
                record_id=experiment.experiment_id,
                project_id=request.project_id,
                product_id=request.product_id,
                run_id=run_id,
                vector_role="creative_hypothesis",
                demand_cluster_id=voice.demand_cluster_id,
                voice_id=voice.n1_voice_id,
                text=" ".join([experiment.fv_copy, experiment.hero_image_prompt, experiment.cta]),
            )

        selected = next((voice for voice in voice_records if voice.role == "champion"), voice_records[0])
        retrieval_audit.append(
            _log_retrieval(
                metadata_store,
                request=request,
                run_id=run_id,
                decision_id="select_champion_voice",
                query=selected.voice,
                evidence_triangle=_voice_triangle(selected, demand_records),
                reason="Champion selected by balanced vector evidence, product fit, creative expandability, and manageable risk.",
                top_k=request.top_k,
            )
        )

        product_learnings = findPastLearningsForProduct(
            project_id=request.project_id,
            product_id=request.product_id,
            learning_records=learning_records,
            store=metadata_store,
        )
        market_learnings = findPastLearningsForMarket(
            product_id=request.product_id,
            voices=voice_records,
            learning_records=learning_records,
            store=metadata_store,
        )
        response = _response_from_records(
            request=request,
            run_id=run_id,
            product_slug=product_slug,
            demands=demand_records,
            voices=voice_records,
            experiments=experiment_records,
            aggregate_refs=aggregate_refs,
            retrieval_audit=retrieval_audit,
            product_learnings=product_learnings,
            market_learnings=market_learnings,
        )
        if request.export_dir:
            export_decision_artifacts(response, Path(request.export_dir))
        return response
    finally:
        if close_store:
            metadata_store.close()


def retrieveEvidenceForN1Voice(
    *,
    voice: str,
    project_id: str,
    product_id: str,
    chunks: list[dict[str, Any]],
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
    top_k: int = TOP_K,
) -> list[dict[str, Any]]:
    vector = embedding_provider.embed_text(voice)
    strict = vector_store.config.vector_space_strict
    try:
        rows = vector_store.search_by_vector(vector, project_id, product_id, top_k=max(top_k * 5, 20))
        score_by_id = {row["chunk_id"]: _distance_score(row.get("_distance", 0.0)) for row in rows}
    except Exception:
        if strict:
            raise
        score_by_id = {}
    results = []
    for chunk in chunks:
        vector_score = score_by_id.get(chunk["chunk_id"], 0.0)
        keyword_score = _keyword_score(voice, chunk["text"])
        score = vector_score if strict else max(vector_score, keyword_score)
        if score > 0:
            match_type = "vector" if strict or vector_score >= keyword_score else "keyword"
            results.append({**chunk, "score": round(score, 6), "match_type": match_type})
    return sorted(results, key=lambda item: (-item["score"], item["chunk_id"]))[:top_k]


def findSimilarDemandHypotheses(
    *,
    query: str,
    project_id: str,
    product_id: str | None,
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
    top_k: int = TOP_K,
) -> list[dict[str, Any]]:
    vector = embedding_provider.embed_text(query)
    return vector_store.search_marketing_vectors(
        vector,
        project_id=project_id,
        product_id=product_id,
        record_type="demand_hypothesis",
        top_k=top_k,
    )


def findCreativePatternsByVoice(
    *,
    voice: str,
    project_id: str,
    product_id: str,
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
    top_k: int = TOP_K,
) -> list[dict[str, Any]]:
    vector = embedding_provider.embed_text(voice)
    return vector_store.search_marketing_vectors(
        vector,
        project_id=project_id,
        product_id=product_id,
        record_type="experiment",
        top_k=top_k,
    )


def findPastLearningsForProduct(
    *,
    project_id: str,
    product_id: str,
    learning_records: list[Any],
    store: SQLiteMetadataStore | None = None,
) -> list[dict[str, Any]]:
    return [
        _learning_record_summary(record, store)
        for record in learning_records
        if record.project_id == project_id
        and record.product_id == product_id
        and record.status != "quarantined"
        and record.scope == "product"
        and record.evidence_ids
    ]


def findPastLearningsForMarket(
    *,
    product_id: str,
    voices: list[N1Voice],
    learning_records: list[Any],
    store: SQLiteMetadataStore | None = None,
) -> list[dict[str, Any]]:
    voice_terms = {term for voice in voices for term in _tokens(voice.voice)}
    results = []
    for record in learning_records:
        if record.product_id == product_id or record.scope != "market" or record.status == "quarantined" or not record.evidence_ids:
            continue
        if voice_terms.intersection(_tokens(record.text)):
            results.append(_learning_record_summary(record, store))
    return results


def _learning_record_summary(record: Any, store: SQLiteMetadataStore | None = None) -> dict[str, Any]:
    data = asdict(record)
    status = learning_record_evidence_status(record, store)
    data["learning_evidence_status"] = status
    data["outcome_validation_source"] = learning_record_validation_source(record, store)
    data["owned_outcome_validated"] = status == OWNED_OUTCOME_VALIDATED
    data["usable_for_query_expansion"] = is_learning_record_usable_for_query_expansion(record, store)
    return data


def buildEvidenceTriangle(
    *,
    query: str,
    project_id: str,
    product_id: str,
    chunks: list[dict[str, Any]],
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
    top_k: int = TOP_K,
) -> dict[str, Any]:
    evidence = retrieveEvidenceForN1Voice(
        voice=query,
        project_id=project_id,
        product_id=product_id,
        chunks=chunks,
        vector_store=vector_store,
        embedding_provider=embedding_provider,
        top_k=max(top_k * 4, 24),
    )
    triangle: dict[str, Any] = {}
    for source_type in SOURCE_TYPE_ORDER:
        source_rows = [item for item in evidence if item["source_type"] == source_type]
        blocked_rows: list[dict[str, Any]] = []
        unscored_rows: list[dict[str, Any]] = []
        if source_type == "dpro_cr":
            scored_rows = []
            for item in source_rows:
                if _is_unscored_dpro_like_market_chunk(item):
                    unscored_rows.append({**item, "source_signal_score": 0.0})
                    continue
                signal_score = _source_signal_score(source_type, item)
                scored_item = {**item, "source_signal_score": signal_score}
                if signal_score > 0:
                    scored_rows.append(scored_item)
                else:
                    blocked_rows.append(scored_item)
            rows = scored_rows[:top_k]
        else:
            rows = source_rows[:top_k]
        triangle[source_type] = {
            "chunk_ids": [item["chunk_id"] for item in rows],
            "scores": [item.get("source_signal_score", _source_signal_score(source_type, item)) for item in rows],
            "retrieval_scores": [item["score"] for item in rows],
            "excerpts": [_excerpt(item["text"]) for item in rows[:3]],
            "coverage": "present" if rows else "missing",
        }
        if source_type == "dpro_cr":
            triangle[source_type]["market_creative_scores"] = [
                item["market_creative_score"]
                for item in rows
                if isinstance(item.get("market_creative_score"), dict)
            ]
            triangle[source_type]["blocked_chunk_ids"] = [item["chunk_id"] for item in blocked_rows[:top_k]]
            triangle[source_type]["unscored_observation_chunk_ids"] = [item["chunk_id"] for item in unscored_rows[:top_k]]
    return triangle


def buildAggregateVectorForDemandCluster(
    *,
    project_id: str,
    product_id: str,
    run_id: str,
    demand_cluster_id: str,
    evidence_triangle: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    vector_store: LanceDBVectorStore,
    embedding_provider: EmbeddingProvider,
    store: SQLiteMetadataStore,
) -> list[AggregateVectorRef]:
    refs: list[AggregateVectorRef] = []
    all_source_ids: list[str] = []
    for source_type, vector_role in (
        ("product_evidence", "product_evidence_centroid"),
        ("dpro_cr", "dpro_cr_centroid"),
        ("reference_article", "reference_article_centroid"),
        ("ocr_image_text", "ocr_image_text_centroid"),
    ):
        chunk_ids = evidence_triangle.get(source_type, {}).get("chunk_ids", [])
        all_source_ids.extend(chunk_ids)
        texts = [chunks_by_id[chunk_id]["text"] for chunk_id in chunk_ids if chunk_id in chunks_by_id]
        if not texts:
            continue
        text = "\n".join(texts)
        vector_id = stable_id("vec", project_id, product_id, run_id, demand_cluster_id, vector_role)
        vector_store.upsert_marketing_vector(
            vector_id=vector_id,
            record_type="aggregate_vector",
            record_id=demand_cluster_id,
            project_id=project_id,
            product_id=product_id,
            run_id=run_id,
            vector_role=vector_role,
            source_type=source_type,
            demand_cluster_id=demand_cluster_id,
            text=text,
            vector=embedding_provider.embed_text(text),
            embedding_provider=embedding_provider.provider_name,
            embedding_model=embedding_provider.model_name,
            embedding_dim=embedding_provider.dimension,
            schema_version=embedding_provider.schema_version,
            content_hash=content_hash(text),
            created_at=utc_now(),
        )
        refs.append(
            _upsert(
                store.aggregate_vector_refs,
                AggregateVectorRef(
                    aggregate_vector_ref_id=stable_id("avr", project_id, product_id, run_id, demand_cluster_id, vector_role),
                    project_id=project_id,
                    product_id=product_id,
                    run_id=run_id,
                    demand_cluster_id=demand_cluster_id,
                    vector_role=vector_role,
                    record_type="aggregate_vector",
                    record_id=demand_cluster_id,
                    source_type=source_type,
                    vector_id=vector_id,
                    source_record_ids=chunk_ids,
                ),
                "aggregate_vector_ref_id",
            )
        )
    if all_source_ids:
        overall_text = "\n".join(chunks_by_id[chunk_id]["text"] for chunk_id in all_source_ids if chunk_id in chunks_by_id)
        vector_id = stable_id("vec", project_id, product_id, run_id, demand_cluster_id, "overall_centroid")
        vector_store.upsert_marketing_vector(
            vector_id=vector_id,
            record_type="aggregate_vector",
            record_id=demand_cluster_id,
            project_id=project_id,
            product_id=product_id,
            run_id=run_id,
            vector_role="overall_centroid",
            demand_cluster_id=demand_cluster_id,
            text=overall_text,
            vector=embedding_provider.embed_text(overall_text),
            embedding_provider=embedding_provider.provider_name,
            embedding_model=embedding_provider.model_name,
            embedding_dim=embedding_provider.dimension,
            schema_version=embedding_provider.schema_version,
            content_hash=content_hash(overall_text),
            created_at=utc_now(),
        )
        refs.append(
            _upsert(
                store.aggregate_vector_refs,
                AggregateVectorRef(
                    aggregate_vector_ref_id=stable_id("avr", project_id, product_id, run_id, demand_cluster_id, "overall_centroid"),
                    project_id=project_id,
                    product_id=product_id,
                    run_id=run_id,
                    demand_cluster_id=demand_cluster_id,
                    vector_role="overall_centroid",
                    record_type="aggregate_vector",
                    record_id=demand_cluster_id,
                    vector_id=vector_id,
                    source_record_ids=all_source_ids,
                ),
                "aggregate_vector_ref_id",
            )
        )
    return refs


def export_decision_artifacts(response: DecisionEngineResponse, export_dir: Path) -> None:
    export_dir.mkdir(parents=True, exist_ok=True)
    _write_json(export_dir / "demand-voice-map.json", response.demand_voice_map)
    _write_json(export_dir / "creative-vector-map.json", response.creative_vector_map)
    _write_json(export_dir / "image-prompts.json", response.image_prompts)
    _write_json(export_dir / "tracking-plan.json", response.tracking_plan)
    _write_text(export_dir / "tracking-plan.md", _tracking_plan_markdown(response.tracking_plan))
    _write_text(export_dir / "shot-board.md", _shot_board_markdown(response.shot_board))
    _write_csv(export_dir / "experiment-matrix.csv", response.experiment_matrix)
    _write_text(
        export_dir / "retrieval-audit.jsonl",
        "\n".join(json.dumps(item, ensure_ascii=False) for item in response.retrieval_audit_summary),
    )


def _blocked_response(request: DecisionEngineRequest, run_id: str, product_slug: str, reason: str) -> DecisionEngineResponse:
    manifest = _input_manifest_info(request.input_manifest)
    decision = {
        "status": "blocked",
        "reason": reason,
        "run_id": run_id,
        "product_slug": product_slug,
        **manifest,
    }
    return DecisionEngineResponse(
        decision_engine=decision,
        demand_voice_map={"run_id": run_id, "product_slug": product_slug, **manifest, "voices": []},
        creative_vector_map={"run_id": run_id, "product_slug": product_slug, **manifest, "assets": []},
        experiment_matrix=[],
        tracking_plan={"run_id": run_id, "product_slug": product_slug, **manifest, "ids": []},
        shot_board=[],
        image_prompts=[],
        retrieval_audit_summary=[],
    )


def _candidate_demands(chunks: list[dict[str, Any]], insights: list[Insight], product_slug: str) -> list[dict[str, Any]]:
    candidates = []
    chunks_by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    demand_insights = [insight for insight in insights if insight.insight_type in {"demand_segment", "n1_hint", "buying_barrier"}]
    for insight in demand_insights:
        if _looks_like_meta_rationale(insight.insight_text):
            continue
        if not _is_candidate_seed_insight(insight, chunks_by_id):
            continue
        candidates.append(_candidate_from_text(insight.insight_text, product_slug, [insight.insight_id]))
    candidate_seed_chunks = [chunk for chunk in chunks if _is_candidate_seed_chunk(chunk)]
    market_chunks = [chunk for chunk in candidate_seed_chunks if chunk["source_type"] == "dpro_cr"]
    for chunk in market_chunks[:4]:
        candidates.append(_candidate_from_text(chunk["text"], product_slug, [], [chunk["chunk_id"]]))
    if len(candidates) < 4:
        for chunk in candidate_seed_chunks[: 4 - len(candidates)]:
            candidates.append(_candidate_from_text(chunk["text"], product_slug, [], [chunk["chunk_id"]]))
    deduped = []
    seen = set()
    for candidate in candidates:
        key = candidate["demand_text"][:80]
        if key in seen:
            continue
        seen.add(key)
        deduped.append(candidate)
    if len(deduped) < 4:
        for chunk in candidate_seed_chunks:
            candidate = _candidate_from_text(chunk["text"], product_slug, [], [chunk["chunk_id"]])
            key = candidate["demand_text"][:80]
            if key in seen:
                continue
            seen.add(key)
            deduped.append(candidate)
            if len(deduped) >= 4:
                break
    return deduped[:5]


def _is_candidate_seed_chunk(chunk: dict[str, Any]) -> bool:
    if _is_unscored_dpro_like_market_chunk(chunk):
        return False
    if chunk.get("source_type") != "dpro_cr":
        return True
    score = chunk.get("market_creative_score")
    if not isinstance(score, dict):
        return True
    if str(score.get("status") or "") != "usable":
        return False
    if not is_strong_dpro_reference(score):
        return False
    metadata = dict(chunk.get("metadata") or {})
    metadata.setdefault("market_creative_score", score)
    return market_signal_score_for_retrieved_chunk({**chunk, "metadata": metadata, "score": 1.0}) > 0


def _is_unscored_dpro_like_market_chunk(chunk: dict[str, Any]) -> bool:
    return _market_scoring_unscored_dpro_like(chunk)


def _is_candidate_seed_insight(insight: Insight, chunks_by_id: dict[str, dict[str, Any]]) -> bool:
    if insight.insight_type not in {"demand_segment", "n1_hint", "buying_barrier"}:
        return True
    if not insight.supporting_chunk_ids:
        return True
    supporting_chunks = [chunks_by_id[chunk_id] for chunk_id in insight.supporting_chunk_ids if chunk_id in chunks_by_id]
    if not supporting_chunks:
        return True
    return not all(_is_unscored_dpro_like_market_chunk(chunk) for chunk in supporting_chunks)


def _looks_like_meta_rationale(text: str) -> bool:
    markers = ("RAG", "DPro", "evidence", "source", "参考記事", "根拠", "接続", "構造")
    return sum(1 for marker in markers if marker in text) >= 2


def _candidate_from_text(
    text: str,
    product_slug: str,
    source_insight_ids: list[str] | None = None,
    source_chunk_ids: list[str] | None = None,
) -> dict[str, Any]:
    phrase = _summary_phrase(text)
    cluster_id = stable_id("cluster", product_slug, phrase)[:18]
    return {
        "demand_text": phrase,
        "demand_cluster_id": cluster_id,
        "voice": f"{phrase}。この状況を、手作業や勘に頼らず前に進められるこういうのないかな？",
        "situation": f"{phrase}がボトルネックになっている状況",
        "trigger": f"{phrase}を改善しないと次の成果が伸びにくいと感じたタイミング",
        "anxiety": "新しい施策を入れても、根拠が弱いまま工数だけ増える不安",
        "current_alternative": ["手作業", "外注", "既存ツール", "広告"],
        "desired_outcome": "判断と実行の前工程が軽くなり、重要な行動に集中できる",
        "source_insight_ids": source_insight_ids or [],
        "source_chunk_ids": source_chunk_ids or [],
        "origin": "synthesized_insight" if source_insight_ids else "source_chunk",
        "assumptions": [] if source_insight_ids or source_chunk_ids else ["Demand candidate was generated from sparse local RAG evidence."],
    }


def _summary_phrase(text: str, limit: int = 42) -> str:
    normalized = _normalize_candidate_text(text)
    for prefix in ("Demand segment:", "N1 hint:", "Buying barrier:", "Objection:"):
        normalized = normalized.replace(prefix, "")
    if len(normalized) <= limit:
        return normalized
    return normalized[:limit].rstrip("、。,. ") + "..."


def _normalize_candidate_text(text: str) -> str:
    line_based = _best_line_segment(text)
    normalized = " ".join((line_based or text).replace("\n", " ").split()).strip()
    parsed = _parse_jsonish(normalized)
    if isinstance(parsed, dict):
        for key in ("scene", "selected", "demand", "priority_demand", "underlying_demand", "new_cognition"):
            value = parsed.get(key)
            if isinstance(value, str) and value.strip():
                label = parsed.get("label")
                return f"{label}: {value}" if isinstance(label, str) and label.strip() and key == "scene" else value.strip()
        belief_shift = parsed.get("beliefShift") or parsed.get("belief_shift")
        if isinstance(belief_shift, dict):
            for key in ("hole", "before", "after", "why_barrier_disappears"):
                value = belief_shift.get(key)
                if isinstance(value, str) and value.strip():
                    return value.strip()
    if "|" in normalized:
        normalized = _best_pipe_segment(normalized)
    normalized = _strip_noise(normalized)
    return normalized or "いまの施策では前に進みにくい"


def _parse_jsonish(text: str) -> Any:
    if not text or text[0] not in "[{":
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _best_pipe_segment(text: str) -> str:
    segments = [_strip_noise(segment) for segment in text.split("|")]
    return _best_segment(segments, fallback=text)


def _best_line_segment(text: str) -> str:
    lines = [_strip_noise(line) for line in text.splitlines()]
    return _best_segment(lines, fallback="")


def _best_segment(segments: list[str], fallback: str) -> str:
    segments = [segment for segment in segments if len(segment) >= 8 and segment not in {"ビジネスサービス(BtoB)", "-"}]
    if not segments:
        return fallback
    markers = (
        "困",
        "悩",
        "不安",
        "できない",
        "取れない",
        "足りない",
        "重い",
        "低い",
        "作成",
        "削減",
        "効率",
        "成果",
        "反応",
        "商談",
        "顧客",
        "リスト",
        "営業",
        "AI",
        "自動",
        "支援",
    )

    def score(segment: str) -> tuple[int, int]:
        marker_hits = sum(1 for marker in markers if marker in segment)
        length_penalty = -abs(min(len(segment), 90) - 42)
        return (marker_hits, length_penalty)

    return max(segments, key=score)


def _strip_noise(text: str) -> str:
    cleaned = (
        text.replace("✅", "")
        .replace("☑", "")
        .replace("💡", "")
        .replace("＼", "")
        .replace("／", "")
        .replace("﻿", "")
        .strip()
    )
    cleaned = " ".join(cleaned.split())
    return cleaned.strip(" -_▶︎。,.、")


def _enrich_chunk(chunk: Chunk, vector_row: dict[str, Any] | None) -> dict[str, Any]:
    market_creative_score = market_creative_score_from_chunk(chunk)
    return {
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "project_id": chunk.project_id,
        "product_id": chunk.product_id,
        "domain": chunk.domain,
        "modality": chunk.modality,
        "chunk_type": chunk.chunk_type,
        "text": chunk.text,
        "source_type": _source_type(chunk),
        "stored_score": chunk.score,
        "metadata": chunk.metadata,
        "evidence_refs": chunk.evidence_refs,
        "market_creative_score": market_creative_score,
        "has_vector": vector_row is not None,
    }


def _source_type(chunk: Chunk) -> str:
    if chunk.domain == "product":
        return "product_evidence"
    if chunk.domain == "market" or chunk.modality == "dpro_cr":
        return "dpro_cr"
    if chunk.domain == "article_lp" and chunk.modality in {"image_ocr", "gif_ocr", "video_ocr", "video_transcript"}:
        return "ocr_image_text"
    if chunk.domain == "article_lp":
        return "reference_article"
    if chunk.domain == "creative_asset":
        return "creative_asset"
    return chunk.domain or "unknown"


def _score_demand(evidence_triangle: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    coverage = {key: 1 if evidence_triangle.get(key, {}).get("chunk_ids") else 0 for key in SOURCE_TYPE_ORDER}
    evidence_coverage = sum(coverage.values()) / len(SOURCE_TYPE_ORDER)
    avg = _average([score for key in SOURCE_TYPE_ORDER for score in evidence_triangle.get(key, {}).get("scores", [])])
    risk = 0.28 if any(word in candidate["voice"] for word in ("必ず", "絶対", "No.1", "成果保証")) else 0.12
    synthesis_bonus = 0.16 if candidate.get("source_insight_ids") else 0.0
    raw_source_penalty = 0.10 if candidate.get("source_chunk_ids") and not candidate.get("source_insight_ids") else 0.0
    final_priority = (
        evidence_coverage * 0.34
        + min(avg, 1.0) * 0.24
        + coverage["product_evidence"] * 0.16
        + coverage["dpro_cr"] * 0.12
        + coverage["reference_article"] * 0.08
        + coverage["ocr_image_text"] * 0.08
        + synthesis_bonus
        - risk * 0.08
        - raw_source_penalty
    )
    return {
        "market_signal_score": round(_average(evidence_triangle.get("dpro_cr", {}).get("scores", [])), 4),
        "product_fit_score": round(_average(evidence_triangle.get("product_evidence", {}).get("scores", [])), 4),
        "creative_expandability_score": round(_average(evidence_triangle.get("reference_article", {}).get("scores", [])), 4),
        "evidence_coverage_score": round(evidence_coverage, 4),
        "synthesis_bonus": synthesis_bonus,
        "raw_source_penalty": raw_source_penalty,
        "compliance_risk_score": risk,
        "final_priority": round(final_priority, 4),
    }


def _source_signal_score(source_type: str, item: dict[str, Any]) -> float:
    if source_type == "dpro_cr":
        return round(market_signal_score_for_retrieved_chunk(item), 4)
    return float(item["score"])


def _voice_from_candidate(
    *,
    request: DecisionEngineRequest,
    run_id: str,
    product_slug: str,
    demand: DemandHypothesis,
    candidate: dict[str, Any],
    evidence_triangle: dict[str, Any],
) -> N1Voice:
    voice_id = stable_id("n1v", request.project_id, request.product_id, run_id, candidate["voice"])
    evidence_ids = _triangle_chunk_ids(evidence_triangle)
    return N1Voice(
        n1_voice_id=voice_id,
        project_id=request.project_id,
        product_id=request.product_id,
        run_id=run_id,
        demand_hypothesis_id=demand.demand_hypothesis_id,
        demand_cluster_id=demand.demand_cluster_id,
        voice=candidate["voice"],
        situation=candidate["situation"],
        trigger=candidate["trigger"],
        anxiety=candidate["anxiety"],
        current_alternative=candidate["current_alternative"],
        desired_outcome=candidate["desired_outcome"],
        fv_copy=_fv_copy(candidate["demand_text"]),
        hero_image_prompt=_hero_prompt(product_slug, candidate["demand_text"], candidate["voice"]),
        cta=_cta(candidate["demand_text"]),
        expected_emotion="納得",
        evidence_ids=evidence_ids,
        score=demand.score,
    )


def _assign_voice_roles(voices: list[N1Voice]) -> list[N1Voice]:
    ranked = sorted(voices, key=lambda item: (-float(item.score.get("final_priority", 0.0)), item.n1_voice_id))
    assigned: list[N1Voice] = []
    for index, voice in enumerate(ranked):
        role = "champion" if index == 0 else "challenger" if index <= 3 else "rejected"
        assigned.append(
            N1Voice(
                **{
                    **asdict(voice),
                    "role": role,
                }
            )
        )
    return assigned


def _experiment_from_voice(request: DecisionEngineRequest, run_id: str, product_slug: str, voice: N1Voice) -> Experiment:
    experiment_id = stable_id("exp", request.project_id, request.product_id, run_id, voice.n1_voice_id)
    tracking_ids = {
        "run_id": run_id,
        "product_slug": product_slug,
        "voice_id": voice.n1_voice_id,
        "demand_cluster_id": voice.demand_cluster_id,
        "asset_id": stable_id("ast", run_id, voice.n1_voice_id, "hero"),
        "experiment_id": experiment_id,
        "claim_id": stable_id("clm", run_id, voice.n1_voice_id, "fv"),
        "cta_id": stable_id("cta", run_id, voice.n1_voice_id, "primary"),
    }
    return Experiment(
        experiment_id=experiment_id,
        project_id=request.project_id,
        product_id=request.product_id,
        run_id=run_id,
        voice_id=voice.n1_voice_id,
        demand_cluster_id=voice.demand_cluster_id,
        output_type=request.output_type,
        fv_copy=voice.fv_copy,
        hero_image_prompt=voice.hero_image_prompt,
        cta=voice.cta,
        expected_emotion=voice.expected_emotion,
        tracking_ids=tracking_ids,
        evidence_ids=voice.evidence_ids,
        status="planned",
    )


def _response_from_records(
    *,
    request: DecisionEngineRequest,
    run_id: str,
    product_slug: str,
    demands: list[DemandHypothesis],
    voices: list[N1Voice],
    experiments: list[Experiment],
    aggregate_refs: list[AggregateVectorRef],
    retrieval_audit: list[dict[str, Any]],
    product_learnings: list[dict[str, Any]],
    market_learnings: list[dict[str, Any]],
) -> DecisionEngineResponse:
    champion = next((voice for voice in voices if voice.role == "champion"), voices[0] if voices else None)
    manifest = _input_manifest_info(request.input_manifest)
    voice_items = []
    for voice in voices:
        experiment = next((item for item in experiments if item.voice_id == voice.n1_voice_id), None)
        voice_items.append(
            {
                **asdict(voice),
                "experiment_id": experiment.experiment_id if experiment else "",
                "tracking_ids": experiment.tracking_ids if experiment else {},
                "decision": "selected" if voice.role == "champion" else voice.role,
            }
        )
    experiment_matrix = [
        {
            "experiment_id": experiment.experiment_id,
            "role": next((voice.role for voice in voices if voice.n1_voice_id == experiment.voice_id), "challenger"),
            "voice_id": experiment.voice_id,
            "demand_cluster_id": experiment.demand_cluster_id,
            "fv_copy": experiment.fv_copy,
            "hero_image_prompt": experiment.hero_image_prompt,
            "cta": experiment.cta,
            "expected_emotion": experiment.expected_emotion,
            "evidence_ids": "|".join(experiment.evidence_ids[:8]),
            "tracking_ids": json.dumps(experiment.tracking_ids, ensure_ascii=False),
        }
        for experiment in experiments
    ]
    image_prompts = [
        {
            "asset_id": experiment.tracking_ids.get("asset_id", ""),
            "experiment_id": experiment.experiment_id,
            "voice_id": experiment.voice_id,
            "demand_cluster_id": experiment.demand_cluster_id,
            "prompt": experiment.hero_image_prompt,
            "on_image_copy": experiment.fv_copy,
            "expected_emotion": experiment.expected_emotion,
            "evidence_ids": experiment.evidence_ids[:8],
        }
        for experiment in experiments
    ]
    shot_board = [
        {
            "shot_id": f"shot_{index:03d}",
            "experiment_id": experiment.experiment_id,
            "voice_id": experiment.voice_id,
            "section": "first_view",
            "copy": experiment.fv_copy,
            "visual_role": "Make the N1 voice concrete without over-specifying Image2 composition.",
            "prompt": experiment.hero_image_prompt,
            "cta": experiment.cta,
        }
        for index, experiment in enumerate(experiments, start=1)
    ]
    tracking_plan = {
        "run_id": run_id,
        "product_slug": product_slug,
        **manifest,
        "required_ids": ["run_id", "product_slug", "voice_id", "demand_cluster_id", "asset_id", "experiment_id", "claim_id", "cta_id"],
        "experiments": [asdict(experiment) for experiment in experiments],
    }
    decision_engine = {
        "status": "pass" if champion else "blocked",
        "run_id": run_id,
        "product_slug": product_slug,
        **manifest,
        "selected_voice_id": champion.n1_voice_id if champion else "",
        "champion_count": len([voice for voice in voices if voice.role == "champion"]),
        "challenger_count": len([voice for voice in voices if voice.role == "challenger"]),
        "aggregate_vector_count": len(aggregate_refs),
        "past_product_learnings": product_learnings,
        "past_market_learnings": market_learnings,
        "query_expansion": [
            item["text"]
            for item in [*product_learnings, *market_learnings]
            if item.get("learning_type") == "winning"
            and item.get("learning_evidence_status") == OWNED_OUTCOME_VALIDATED
            and item.get("usable_for_query_expansion") is True
        ][:5],
        "negative_constraints": [
            _negative_constraint_text(item)
            for item in [*product_learnings, *market_learnings]
            if item.get("learning_type") in {"losing", "weakened", "rejected"}
        ][:5],
    }
    return DecisionEngineResponse(
        decision_engine=decision_engine,
        demand_voice_map={
            "run_id": run_id,
            "product_slug": product_slug,
            **manifest,
            "selected_voice_id": champion.n1_voice_id if champion else "",
            "voices": voice_items,
            "demand_hypotheses": [asdict(demand) for demand in demands],
        },
        creative_vector_map={
            "run_id": run_id,
            "product_slug": product_slug,
            **manifest,
            "assets": image_prompts,
            "query_expansion": decision_engine["query_expansion"],
            "negative_constraints": decision_engine["negative_constraints"],
        },
        experiment_matrix=experiment_matrix,
        tracking_plan=tracking_plan,
        shot_board=shot_board,
        image_prompts=image_prompts,
        retrieval_audit_summary=retrieval_audit,
    )


def _negative_constraint_text(item: dict[str, Any]) -> str:
    if item.get("learning_evidence_status") == EXTERNAL_MARKET_OBSERVATION_ONLY:
        return f"Market caution (not owned outcome): {item['text']}"
    return item["text"]


def _input_manifest_info(input_manifest: str | None) -> dict[str, str]:
    if not input_manifest:
        return {"input_manifest": "", "input_manifest_hash": ""}
    path = Path(input_manifest).expanduser()
    if not path.exists():
        return {"input_manifest": str(path), "input_manifest_hash": "missing"}
    return {"input_manifest": str(path), "input_manifest_hash": content_hash(path.read_text(encoding="utf-8"))}


def _voice_triangle(voice: N1Voice, demands: list[DemandHypothesis]) -> dict[str, Any]:
    demand = next((item for item in demands if item.demand_hypothesis_id == voice.demand_hypothesis_id), None)
    return demand.evidence_triangle if demand else {}


def _log_retrieval(
    store: SQLiteMetadataStore,
    *,
    request: DecisionEngineRequest,
    run_id: str,
    decision_id: str,
    query: str,
    evidence_triangle: dict[str, Any],
    reason: str,
    top_k: int,
) -> dict[str, Any]:
    retrieved = _triangle_chunk_ids(evidence_triangle)
    scores = [score for key in SOURCE_TYPE_ORDER for score in evidence_triangle.get(key, {}).get("scores", [])]
    selected = retrieved[: min(len(retrieved), 12)]
    rejected = retrieved[min(len(retrieved), 12) :]
    log = RetrievalLog(
        retrieval_log_id=stable_id("rtl", request.project_id, request.product_id, run_id, decision_id, query),
        project_id=request.project_id,
        product_id=request.product_id,
        agent_run_id=run_id,
        decision_id=decision_id,
        query=query,
        top_k=top_k,
        retrieved_chunk_ids=retrieved,
        scores=scores,
        selected_evidence_ids=selected,
        rejected_evidence_ids=rejected,
        reason=reason,
    )
    _upsert(store.retrieval_logs, log, "retrieval_log_id")
    return {
        "decision_id": decision_id,
        "query": query,
        "top_k": top_k,
        "retrieved_ids": retrieved,
        "scores": scores,
        "selected_evidence_ids": selected,
        "rejected_evidence_ids": rejected,
        "reason": reason,
    }


def _upsert(repository: Any, record: Any, id_field: str) -> Any:
    record_id = getattr(record, id_field)
    existing = repository.get(record_id) if record_id else None
    if existing is None:
        return repository.create(record)
    return repository.update(record)


def _upsert_marketing_vector(
    vector_store: LanceDBVectorStore,
    provider: EmbeddingProvider,
    *,
    record_type: str,
    record_id: str,
    project_id: str,
    product_id: str,
    run_id: str,
    vector_role: str,
    text: str,
    source_type: str = "",
    demand_cluster_id: str = "",
    voice_id: str = "",
) -> None:
    vector_store.upsert_marketing_vector(
        vector_id=stable_id("vec", project_id, product_id, run_id, record_type, record_id, vector_role),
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
        vector=provider.embed_text(text),
        embedding_provider=provider.provider_name,
        embedding_model=provider.model_name,
        embedding_dim=provider.dimension,
        schema_version=provider.schema_version,
        content_hash=content_hash(text),
        created_at=utc_now(),
    )


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")


def _triangle_chunk_ids(evidence_triangle: dict[str, Any]) -> list[str]:
    ids: list[str] = []
    for source_type in SOURCE_TYPE_ORDER:
        ids.extend(evidence_triangle.get(source_type, {}).get("chunk_ids", []))
    return ids


def _distance_score(distance: Any) -> float:
    return 1.0 / (1.0 + max(float(distance or 0.0), 0.0))


def _keyword_score(query: str, text: str) -> float:
    query_terms = _tokens(query)
    if not query_terms:
        return 0.0
    text_terms = set(_tokens(text))
    hits = len([term for term in query_terms if term in text_terms])
    return hits / max(len(query_terms), 1)


def _tokens(text: str) -> list[str]:
    normalized = "".join(char.lower() if char.isalnum() else " " for char in text)
    return [token for token in normalized.split() if len(token) >= 2]


def _average(values: list[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def _excerpt(text: str, limit: int = 120) -> str:
    normalized = " ".join(text.split())
    return normalized if len(normalized) <= limit else normalized[: limit - 3] + "..."


def _fv_copy(demand_text: str) -> str:
    return f"{demand_text}を、勘ではなく根拠から変える。"


def _cta(demand_text: str) -> str:
    clean = demand_text.replace("...", "")
    return f"{clean}の改善余地を見る"


def _hero_prompt(product_slug: str, demand_text: str, voice: str) -> str:
    return (
        "Japanese acquisition article LP hero visual. "
        f"Product context: {product_slug}. "
        f"N1 voice: {voice}. "
        f"Key concept: {demand_text}. "
        "Show the before/after tension in a trustworthy modern visual, keep composition simple, no fake metrics, no guaranteed-result wording, 16:9."
    )


def _write_json(path: Path, value: Any) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_text(path: Path, value: str) -> None:
    path.write_text(value if value.endswith("\n") else value + "\n", encoding="utf-8")


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _tracking_plan_markdown(tracking_plan: dict[str, Any]) -> str:
    lines = ["# Tracking Plan", "", f"- run_id: `{tracking_plan.get('run_id', '')}`", f"- product_slug: `{tracking_plan.get('product_slug', '')}`", ""]
    lines.append("## Required IDs")
    for item in tracking_plan.get("required_ids", []):
        lines.append(f"- `{item}`")
    lines.append("")
    lines.append("## Experiments")
    for experiment in tracking_plan.get("experiments", []):
        lines.append(f"- `{experiment['experiment_id']}` voice=`{experiment['voice_id']}` cta=`{experiment['tracking_ids'].get('cta_id', '')}`")
    return "\n".join(lines)


def _shot_board_markdown(shot_board: list[dict[str, Any]]) -> str:
    lines = ["# Shot Board", ""]
    for shot in shot_board:
        lines.extend(
            [
                f"## {shot['shot_id']}",
                f"- experiment_id: `{shot['experiment_id']}`",
                f"- voice_id: `{shot['voice_id']}`",
                f"- section: {shot['section']}",
                f"- copy: {shot['copy']}",
                f"- visual_role: {shot['visual_role']}",
                f"- prompt: {shot['prompt']}",
                f"- cta: {shot['cta']}",
                "",
            ]
        )
    return "\n".join(lines)
