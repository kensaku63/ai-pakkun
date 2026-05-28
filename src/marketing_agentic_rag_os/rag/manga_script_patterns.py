"""Respectful DPro manga script pattern ingestion.

This module turns DPro manga/video ad references into structure-only RAG chunks.
The raw competitor script stays in copied evidence files; embedded chunk text is
limited to abstract pattern observations and transfer rules.
"""

from __future__ import annotations

import json
import re
import shutil
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from marketing_agentic_rag_os.config import RuntimeConfig, canonical_embedding_space, validate_embedding_runtime
from marketing_agentic_rag_os.core.hashes import content_hash, file_content_hash
from marketing_agentic_rag_os.core.ids import stable_id
from marketing_agentic_rag_os.core.models import Chunk, Source
from marketing_agentic_rag_os.core.storage import SQLiteMetadataStore
from marketing_agentic_rag_os.core.vector_store import LanceDBVectorStore
from marketing_agentic_rag_os.embeddings import EmbeddingProvider, FakeEmbeddingProvider, GeminiEmbeddingProvider


DOMAIN = "manga_script_pattern"
MODALITY = "dpro_script_pattern"
SOURCE_TYPE_YOUTUBE = "dpro_manga_youtube_script_analysis"
SOURCE_TYPE_ARTICLE = "dpro_manga_article_rag"
SOURCE_TYPE_COMBINED = "dpro_manga_script_patterns"
SIMILARITY_NGRAM = 24
DIALOGUE_MICRO_CHUNK_TYPE = "dialogue_micro_pattern"

CHUNK_TYPES = (
    "hook_disruption",
    "n1_conflict_memory",
    "role_split",
    "proof_scene",
    "value_inversion",
    "objection_turn",
    "emotional_payoff",
    "cta_bridge",
    DIALOGUE_MICRO_CHUNK_TYPE,
)

V1_AXIS_TO_CHUNK_TYPE = {
    "first_3_second_hook": "hook_disruption",
    "conflict": "n1_conflict_memory",
    "skeptic_explainer_roles": "role_split",
    "demo_or_proof": "proof_scene",
    "value_price_inversion": "value_inversion",
    "scarcity_or_timing": "cta_bridge",
    "cta_repetition": "cta_bridge",
    "final_reminder": "emotional_payoff",
}

V2_TAG_TO_CHUNK_TYPE = {
    "before_after_emotion": "emotional_payoff",
    "authority_proof": "proof_scene",
    "choice_architecture": "value_inversion",
    "urgency_or_timing": "cta_bridge",
    "family_self_projection": "n1_conflict_memory",
}

PANEL_AXIS_TO_CHUNK_TYPE = {
    **V1_AXIS_TO_CHUNK_TYPE,
    **V2_TAG_TO_CHUNK_TYPE,
    "proof_sequence": "proof_scene",
    "belief_shift": "value_inversion",
    "problem_decomposition": "proof_scene",
    "summary_without_flatness": "value_inversion",
    "cta": "cta_bridge",
    "final_cta": "cta_bridge",
}

PANEL_ROLE_TO_CHUNK_TYPE = {
    "hook": "hook_disruption",
    "conflict": "n1_conflict_memory",
    "skeptic": "objection_turn",
    "proof": "proof_scene",
    "choice": "value_inversion",
    "value": "value_inversion",
    "emotion": "emotional_payoff",
    "payoff": "emotional_payoff",
    "cta": "cta_bridge",
}

LESSON_KEYWORDS_TO_CHUNK_TYPE = (
    (("登場人物", "生活場面", "失敗記憶"), "n1_conflict_memory"),
    (("不安な表情", "安心した表情", "感情変化"), "emotional_payoff"),
    (("証明", "公式", "専門", "制度", "梱包"), "proof_scene"),
    (("選択肢", "気配り", "感情ベネフィット"), "value_inversion"),
    (("CTA", "行動自信", "終盤"), "cta_bridge"),
    (("疑い役", "反論", "会話"), "objection_turn"),
)

CHUNK_COPY_BOUNDARY = (
    "競合の文言、固有シーン、固有オファー、固有キャラクター、数値主張、CTA文言はコピーしない。"
    "現在の商材、N1、証拠、ブランドトーンに合わせて構造だけを再設計する。"
)

DIALOGUE_COPY_BOUNDARY = (
    "競合セリフの引用、語尾の丸写し、具体的な言い回し、固有CTA文言は使わない。"
    "語尾、間、温度感、短文/長文リズムは抽象特性だけを使い、現在の商材、N1、証拠、ブランドトーンに合わせて再設計する。"
)

TYPE_TEMPLATES = {
    "hook_disruption": {
        "observed": "冒頭は商品説明より先に、読者の思い込みや見落としを崩す問いで止める。",
        "why": "最初に認知のズレを起こすと、次の説明を読む理由が生まれる。",
        "transfer": "漫画LPでは1枚目にN1の焦り、違和感、図星の表情を置き、商品名より先に未解決の不安を見せる。",
    },
    "n1_conflict_memory": {
        "observed": "読者の過去失敗、恥、損失回避、家族や周囲との関係不安を対立軸にする。",
        "why": "抽象的な悩みより、具体的な失敗記憶の方が自己投影されやすい。",
        "transfer": "漫画LPでは主人公の回想、冷や汗、言い訳、沈黙などで葛藤を描き、説明役の前に感情を立てる。",
    },
    "role_split": {
        "observed": "疑う人、説明する人、体験する人、権威や家族などの役割を分けて理解を進める。",
        "why": "一人語りを避けることで、読者の反論を会話として自然に処理できる。",
        "transfer": "漫画LPではN1が疑い、案内人が整理し、受け手や第三者が結果を見せる役割設計にする。",
    },
    "proof_scene": {
        "observed": "証明は長い説明ではなく、実演、比較、制度、専門性、梱包、口コミなど一場面に圧縮する。",
        "why": "証明を一枚一論点にすると、スマホ漫画でも理解負荷を抑えられる。",
        "transfer": "漫画LPでは図表の羅列ではなく、手元の変化、選択画面、到着、実食、確認行動として証拠を見せる。",
    },
    "value_inversion": {
        "observed": "高い、面倒、迷う、逃げに見える行動を、安心、気配り、低リスクな選択へ反転させる。",
        "why": "購入前の抵抗を否定せず、意味を変えることで行動しやすくなる。",
        "transfer": "漫画LPでは案内人の短い一言とN1の表情変化で価値転換を見せ、説明を増やしすぎない。",
    },
    "objection_turn": {
        "observed": "読者が言いそうな反論を先に出し、会話の折り返しで安心材料を提示する。",
        "why": "先回りした反論処理は、売り込み感を下げながら離脱理由を減らす。",
        "transfer": "漫画LPでは『でも』『それって』の一言から始め、答えは短く、次の体験シーンへつなぐ。",
    },
    "emotional_payoff": {
        "observed": "最後は機能説明ではなく、不安から安心、後悔回避から喜びへの感情変化で回収する。",
        "why": "読者は論理よりも、行動後に得たい表情や関係性を見て意思決定しやすい。",
        "transfer": "漫画LPでは受け手の喜び、主人公の安堵、感謝の連絡などを独立した小ストーリーとして描く。",
    },
    "cta_bridge": {
        "observed": "CTAは唐突なボタンではなく、今なら選べる、損しない、確認だけできるという行動自信でつなぐ。",
        "why": "同じ導線を中盤から終盤で繰り返すと、行動先の迷いが減る。",
        "transfer": "漫画LPでは最終2枚で同じCTAを反復し、HTMLは透明hotspotだけにして画像内の行動文脈を保つ。",
    },
}

DIALOGUE_ROLE_TEMPLATES = {
    "hook_self_projection": {
        "observed": "冒頭の発話は断定よりも、自分ごと化しやすい小さな違和感や問いで始める。",
        "why": "読者が反射的に同意や不安を感じる余白を残すと、次のコマを読む理由が生まれる。",
        "transfer": "N1には正解を言わせず、迷い、焦り、図星感を短い発話テンポでこぼさせる。",
    },
    "skeptic_objection": {
        "observed": "疑い役は強い否定ではなく、ためらい混じりの反論や自己弁護で読者の本音を代弁する。",
        "why": "売り込みへの抵抗を会話に出すと、説明役の返答が押し付けではなく安心材料として読まれる。",
        "transfer": "反論は短く出し、説明役は正論で潰さず、受け止めてから意味を反転する。",
    },
    "guide_reframe": {
        "observed": "説明役は長く説得せず、抵抗の意味を変える一言で会話の空気を反転させる。",
        "why": "価値の置き換えが短いほど、スマホ漫画でも理解負荷が下がり、売り込み感も弱まる。",
        "transfer": "案内人の発話は短文で、読者の不安を否定せず別の良い意味へ置き換える。",
    },
    "proof_assurance": {
        "observed": "証明の発話はスペック羅列ではなく、見れば安心できる確認行動へ誘導する。",
        "why": "読者は細かい説明より、何を確認すれば安全かが分かる時に前へ進みやすい。",
        "transfer": "証明セリフは一文一安心に分け、制度、手元変化、選択画面、到着などの視覚証拠へつなぐ。",
    },
    "emotional_payoff": {
        "observed": "終盤は機能説明を減らし、短い反応、安堵、感謝で感情の着地を作る。",
        "why": "最後の意思決定は、情報量より行動後に得たい表情を想像できるかに左右される。",
        "transfer": "受け手や主人公の反応は短く、説明より表情と余韻で回収する。",
    },
    "cta_nudge": {
        "observed": "CTA直前は命令調ではなく、今なら確認できる、選べそう、損しにくいという行動自信を渡す。",
        "why": "押し込みよりも確認行動として見せる方が、読後の心理抵抗が下がる。",
        "transfer": "行動前のセリフは短い安心と選択可能性に絞り、ボタン文言の直接コピーは避ける。",
    },
}


@dataclass(frozen=True)
class MangaScriptPatternIngestionResult:
    project_id: str
    product_id: str
    source_ids: list[str]
    chunk_ids: list[str]
    chunk_count: int
    skipped_duplicate_chunk_count: int
    output_dir: str
    chunks_path: str
    report_path: str
    policy_path: str
    respectful_reuse_audit_path: str
    script_similarity_audit_path: str
    embedding_provider: str
    embedding_model: str
    embedding_dim: int
    input_counts: dict[str, int]
    chunk_type_counts: dict[str, int]
    raw_text_leak_count: int


@dataclass(frozen=True)
class PatternRecord:
    source_kind: str
    source_id: str
    source_run_id: str
    source_file: str
    raw_path: str
    source_dpro_id: str
    transition_type: str
    cost_difference: str
    play_count_difference: str
    chunk_type: str
    pattern_axis: str
    text: str
    evidence_refs: dict[str, Any]
    metadata: dict[str, Any]


def ingest_dpro_manga_scripts(
    *,
    project_id: str,
    product_id: str,
    youtube_analysis_path: str | Path | None = None,
    manga_article_rag_path: str | Path | None = None,
    output_dir: str | Path | None = None,
    generated_ocr_path: str | Path | None = None,
    panel_manifest_path: str | Path | None = None,
    config: RuntimeConfig | None = None,
    store: SQLiteMetadataStore | None = None,
    vector_store: LanceDBVectorStore | None = None,
    embedding_provider: EmbeddingProvider | None = None,
) -> MangaScriptPatternIngestionResult:
    """Ingest DPro manga script references as structure-only RAG chunks."""

    if youtube_analysis_path is None and manga_article_rag_path is None:
        raise ValueError("At least one DPro manga script input is required")

    runtime_config = config or RuntimeConfig.from_env()
    validate_embedding_runtime(runtime_config, operation="ingest_dpro_manga_scripts")
    close_store = store is None
    metadata_store = store or SQLiteMetadataStore(runtime_config)
    vectors = vector_store or LanceDBVectorStore(runtime_config)
    provider = embedding_provider or _embedding_provider_from_config(runtime_config)

    resolved_output_dir = Path(output_dir) if output_dir is not None else _default_output_dir(youtube_analysis_path, manga_article_rag_path)
    resolved_output_dir.mkdir(parents=True, exist_ok=True)

    try:
        inputs = _load_inputs(
            project_id=project_id,
            product_id=product_id,
            youtube_analysis_path=Path(youtube_analysis_path) if youtube_analysis_path else None,
            manga_article_rag_path=Path(manga_article_rag_path) if manga_article_rag_path else None,
            config=runtime_config,
            store=metadata_store,
        )
        patterns: list[PatternRecord] = []
        raw_scripts: list[dict[str, str]] = []
        for item in inputs:
            if item["kind"] == "youtube_analysis":
                records, scripts = _patterns_from_youtube_analysis(item)
            else:
                records, scripts = _patterns_from_manga_article_rag(item)
            patterns.extend(records)
            raw_scripts.extend(scripts)

        chunk_ids: list[str] = []
        skipped = 0
        chunk_rows: list[dict[str, Any]] = []
        raw_text_leaks: list[dict[str, Any]] = []
        for index, pattern in enumerate(patterns):
            chunk_hash = content_hash(f"{pattern.chunk_type}:{pattern.source_dpro_id}:{pattern.text}")
            chunk_id = stable_id("chk", DOMAIN, pattern.source_id, pattern.source_dpro_id, pattern.chunk_type, chunk_hash)
            leak = _raw_similarity(pattern.text, raw_scripts)
            if leak["status"] == "BLOCKED":
                raw_text_leaks.append({"chunk_id": chunk_id, **leak})
            metadata = {
                **pattern.metadata,
                "source_dpro_id": pattern.source_dpro_id,
                "source_run_id": pattern.source_run_id,
                "transition_type": pattern.transition_type,
                "cost_difference": pattern.cost_difference,
                "play_count_difference": pattern.play_count_difference,
                "pattern_axis": pattern.pattern_axis,
                "abstraction_level": "structure_only",
                "copy_reuse_allowed": False,
                "raw_competitor_text_embedded": False,
                "respectful_reuse_policy": "structure_only_no_competitor_copy",
            }
            if _is_canonical(provider):
                metadata["canonical_embedding_space"] = canonical_embedding_space()
            chunk = Chunk(
                chunk_id=chunk_id,
                source_id=pattern.source_id,
                project_id=project_id,
                product_id=product_id,
                domain=DOMAIN,
                modality=MODALITY,
                chunk_type=pattern.chunk_type,
                text=pattern.text,
                score={"pattern_proxy_score": _pattern_proxy_score(pattern)},
                metadata=metadata,
                evidence_refs=pattern.evidence_refs,
                embedding_provider=provider.provider_name,
                embedding_model=provider.model_name,
                embedding_dim=provider.dimension,
                schema_version=provider.schema_version,
                content_hash=chunk_hash,
            )
            existing = metadata_store.chunks.get(chunk_id)
            if existing is None:
                stored = metadata_store.chunks.create(chunk)
            else:
                skipped += 1
                stored = chunk
                metadata_store.chunks.update(stored)
            vector = provider.embed_text(stored.text)
            vectors.upsert_chunk_vector(
                chunk_id=stored.chunk_id,
                source_id=stored.source_id,
                project_id=stored.project_id,
                product_id=stored.product_id,
                domain=stored.domain,
                chunk_type=stored.chunk_type,
                text=stored.text,
                vector=vector,
                embedding_provider=stored.embedding_provider,
                embedding_model=stored.embedding_model,
                embedding_dim=stored.embedding_dim or len(vector),
                schema_version=stored.schema_version,
                content_hash=stored.content_hash,
                created_at=stored.created_at,
            )
            chunk_ids.append(stored.chunk_id)
            chunk_rows.append(_chunk_jsonl_row(stored))

        chunks_path = resolved_output_dir / "manga_script_chunks.jsonl"
        report_path = resolved_output_dir / "manga_script_ingest_report.json"
        policy_path = resolved_output_dir / "respectful_reuse_policy.json"
        reuse_audit_path = resolved_output_dir / "respectful_reuse_audit.json"
        similarity_audit_path = resolved_output_dir / "script_similarity_audit.json"

        _write_jsonl(chunks_path, chunk_rows)
        policy = respectful_reuse_policy()
        policy_path.write_text(json.dumps(policy, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        similarity_audit = script_similarity_audit(
            chunk_rows=chunk_rows,
            raw_scripts=raw_scripts,
            generated_ocr_path=Path(generated_ocr_path) if generated_ocr_path else None,
        )
        similarity_audit_path.write_text(json.dumps(similarity_audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        annotated_panel_manifest_path = ""
        if panel_manifest_path:
            annotated_panel_manifest_path = _annotate_panel_manifest(Path(panel_manifest_path), chunk_rows)
        reuse_audit = respectful_reuse_audit(
            chunk_rows=chunk_rows,
            panel_manifest_path=Path(annotated_panel_manifest_path or panel_manifest_path) if panel_manifest_path else None,
            raw_text_leaks=raw_text_leaks,
        )
        reuse_audit_path.write_text(json.dumps(reuse_audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        input_counts = Counter(str(item["kind"]) for item in inputs)
        chunk_type_counts = Counter(row["chunk_type"] for row in chunk_rows)
        report = {
            "project_id": project_id,
            "product_id": product_id,
            "domain": DOMAIN,
            "modality": MODALITY,
            "chunk_count": len(chunk_ids),
            "skipped_duplicate_chunk_count": skipped,
            "source_ids": [str(item["source"].source_id) for item in inputs],
            "input_counts": dict(input_counts),
            "chunk_type_counts": dict(chunk_type_counts),
            "embedding_provider": provider.provider_name,
            "embedding_model": provider.model_name,
            "embedding_dim": provider.dimension,
            "raw_text_leak_count": len(raw_text_leaks),
            "policy_file": str(policy_path),
            "reuse_audit_file": str(reuse_audit_path),
            "similarity_audit_file": str(similarity_audit_path),
            "annotated_panel_manifest_file": annotated_panel_manifest_path,
        }
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        return MangaScriptPatternIngestionResult(
            project_id=project_id,
            product_id=product_id,
            source_ids=[str(item["source"].source_id) for item in inputs],
            chunk_ids=chunk_ids,
            chunk_count=len(chunk_ids),
            skipped_duplicate_chunk_count=skipped,
            output_dir=str(resolved_output_dir),
            chunks_path=str(chunks_path),
            report_path=str(report_path),
            policy_path=str(policy_path),
            respectful_reuse_audit_path=str(reuse_audit_path),
            script_similarity_audit_path=str(similarity_audit_path),
            embedding_provider=provider.provider_name,
            embedding_model=provider.model_name,
            embedding_dim=provider.dimension,
            input_counts=dict(input_counts),
            chunk_type_counts=dict(chunk_type_counts),
            raw_text_leak_count=len(raw_text_leaks),
        )
    finally:
        if close_store:
            metadata_store.close()


def respectful_reuse_policy() -> dict[str, Any]:
    return {
        "policy_id": "dpro_manga_structure_only_v1",
        "domain": DOMAIN,
        "allowed": [
            "winning_structure",
            "emotional_arc",
            "role_split",
            "proof_placement",
            "cta_rhythm",
            "objection_sequence",
            "dialogue_temperature_profile",
            "dialogue_rhythm_profile",
            "speech_role_transfer_rule",
        ],
        "forbidden": [
            "competitor_wording",
            "competitor_specific_scene",
            "competitor_offer",
            "competitor_character",
            "competitor_dialogue_quote",
            "competitor_speech_bubble",
            "unsupported_claim",
            "raw_script_embedding",
        ],
        "chunk_taxonomy": list(CHUNK_TYPES),
        "copy_reuse_allowed": False,
        "raw_competitor_text_embedded": False,
        "similarity_block_threshold": {
            "normalized_exact_ngram_chars": SIMILARITY_NGRAM,
            "status": "BLOCKED",
        },
        "instruction": CHUNK_COPY_BOUNDARY,
    }


def script_similarity_audit(
    *,
    chunk_rows: list[dict[str, Any]],
    raw_scripts: list[dict[str, str]],
    generated_ocr_path: Path | None = None,
) -> dict[str, Any]:
    chunk_matches = [
        {"chunk_id": row["chunk_id"], **_raw_similarity(str(row.get("text", "")), raw_scripts)}
        for row in chunk_rows
    ]
    generated_rows: list[dict[str, Any]] = []
    generated_status = "NOT_RUN"
    if generated_ocr_path is not None:
        generated_status = "PASS"
        for row in _load_generated_ocr_rows(generated_ocr_path):
            match = _raw_similarity(row["text"], raw_scripts)
            if match["status"] == "BLOCKED":
                generated_status = "BLOCKED"
            generated_rows.append({"id": row["id"], **match})
    chunk_status = "BLOCKED" if any(row["status"] == "BLOCKED" for row in chunk_matches) else "PASS"
    return {
        "status": "BLOCKED" if chunk_status == "BLOCKED" or generated_status == "BLOCKED" else "PASS",
        "policy": "Detect long normalized overlap against raw DPro scripts. Raw competitor scripts must not appear in embedded chunks or generated OCR.",
        "chunk_text_vs_raw": {"status": chunk_status, "rows": chunk_matches},
        "generated_ocr_vs_raw": {"status": generated_status, "rows": generated_rows},
    }


def respectful_reuse_audit(
    *,
    chunk_rows: list[dict[str, Any]],
    panel_manifest_path: Path | None = None,
    raw_text_leaks: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    chunk_policy_rows = []
    for row in chunk_rows:
        metadata = row.get("metadata") or {}
        ok = (
            row.get("domain") == DOMAIN
            and metadata.get("abstraction_level") == "structure_only"
            and metadata.get("copy_reuse_allowed") is False
            and metadata.get("raw_competitor_text_embedded") is False
        )
        chunk_policy_rows.append({"chunk_id": row.get("chunk_id"), "status": "PASS" if ok else "BLOCKED"})

    panel_rows: list[dict[str, Any]] = []
    panel_status = "NOT_RUN"
    if panel_manifest_path is not None:
        panel_status = "PASS"
        manifest = json.loads(panel_manifest_path.read_text(encoding="utf-8"))
        panels = manifest.get("panels") if isinstance(manifest, dict) else []
        for panel in panels or []:
            supporting = panel.get("supporting_manga_chunk_ids") or []
            status = "PASS" if supporting else "REVIEW"
            if status == "REVIEW" and panel_status != "BLOCKED":
                panel_status = "REVIEW"
            panel_rows.append({"panel_id": panel.get("id"), "supporting_manga_chunk_ids": supporting, "status": status})

    leak_rows = raw_text_leaks or []
    chunk_status = "BLOCKED" if any(row["status"] == "BLOCKED" for row in chunk_policy_rows) or leak_rows else "PASS"
    final_status = "BLOCKED" if chunk_status == "BLOCKED" else panel_status if panel_status == "REVIEW" else "PASS"
    return {
        "status": final_status,
        "chunk_policy": {"status": chunk_status, "rows": chunk_policy_rows},
        "panel_trace": {"status": panel_status, "rows": panel_rows},
        "raw_text_leaks": leak_rows,
    }


def _annotate_panel_manifest(panel_manifest_path: Path, chunk_rows: list[dict[str, Any]]) -> str:
    if not panel_manifest_path.exists():
        raise FileNotFoundError(f"panel_manifest not found: {panel_manifest_path}")
    manifest = json.loads(panel_manifest_path.read_text(encoding="utf-8"))
    if not isinstance(manifest, dict):
        raise ValueError("panel_manifest must be a JSON object")
    panels = manifest.get("panels")
    if not isinstance(panels, list):
        raise ValueError("panel_manifest must contain a panels array")

    chunks_by_type: dict[str, list[dict[str, Any]]] = {}
    for row in chunk_rows:
        chunks_by_type.setdefault(str(row.get("chunk_type") or ""), []).append(row)
    for rows in chunks_by_type.values():
        rows.sort(key=lambda row: str(row.get("chunk_id") or ""))

    for panel in panels:
        if not isinstance(panel, dict):
            continue
        desired_types = _panel_chunk_types(panel)
        selected = _select_panel_chunks(desired_types, chunks_by_type)
        panel["supporting_manga_chunk_ids"] = [str(row["chunk_id"]) for row in selected]
        panel["source_pattern_roles"] = [
            {
                "chunk_id": row["chunk_id"],
                "chunk_type": row["chunk_type"],
                "pattern_axis": (row.get("metadata") or {}).get("pattern_axis", ""),
                "source_dpro_id": (row.get("metadata") or {}).get("source_dpro_id", ""),
                "abstraction_level": (row.get("metadata") or {}).get("abstraction_level", "structure_only"),
                "speech_role": (row.get("metadata") or {}).get("speech_role", ""),
                "dialogue_abstraction_level": (row.get("metadata") or {}).get("dialogue_abstraction_level", ""),
            }
            for row in selected
        ]
        panel["reuse_transform"] = (
            "Apply only the structure, emotional role, proof placement, and CTA rhythm from the selected "
            "manga_script_pattern chunks. Rewrite scenes, dialogue, offer framing, and claims for the current product, N1, and evidence."
        )
        panel["anti_copy_constraints"] = [
            "Do not copy competitor wording.",
            "Do not copy competitor-specific scenes, offers, characters, numerical claims, or CTA labels.",
            "Use raw DPro scripts only as evidence references; never place raw text into Image2 prompts or generated copy.",
            "Treat DPro cost/play deltas as acquisition proxies only.",
        ]

    manifest["manga_script_pattern_rag"] = {
        "domain": DOMAIN,
        "modality": MODALITY,
        "trace_policy": "structure_only_no_competitor_copy",
        "copy_reuse_allowed": False,
        "raw_competitor_text_embedded": False,
        "chunk_count": len(chunk_rows),
    }
    panel_manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return str(panel_manifest_path)


def _panel_chunk_types(panel: dict[str, Any]) -> list[str]:
    chunk_types: list[str] = []
    for axis in _as_list(panel.get("pattern_axes")):
        mapped = PANEL_AXIS_TO_CHUNK_TYPE.get(str(axis))
        if mapped:
            chunk_types.append(mapped)
    role_text = str(panel.get("role") or panel.get("id") or "").lower()
    for keyword, chunk_type in PANEL_ROLE_TO_CHUNK_TYPE.items():
        if keyword in role_text:
            chunk_types.append(chunk_type)
    chunk_types.append(DIALOGUE_MICRO_CHUNK_TYPE)
    if not chunk_types:
        chunk_types.append("proof_scene")
    return list(dict.fromkeys(chunk_types))


def _select_panel_chunks(
    desired_types: list[str],
    chunks_by_type: dict[str, list[dict[str, Any]]],
    *,
    limit: int = 4,
) -> list[dict[str, Any]]:
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for chunk_type in desired_types:
        for row in chunks_by_type.get(chunk_type, []):
            chunk_id = str(row.get("chunk_id") or "")
            if not chunk_id or chunk_id in seen:
                continue
            selected.append(row)
            seen.add(chunk_id)
            break
        if len(selected) >= limit:
            return selected
    if selected:
        return selected
    for chunk_type in CHUNK_TYPES:
        for row in chunks_by_type.get(chunk_type, []):
            chunk_id = str(row.get("chunk_id") or "")
            if not chunk_id or chunk_id in seen:
                continue
            selected.append(row)
            seen.add(chunk_id)
            if len(selected) >= limit:
                return selected
    return selected


def _load_inputs(
    *,
    project_id: str,
    product_id: str,
    youtube_analysis_path: Path | None,
    manga_article_rag_path: Path | None,
    config: RuntimeConfig,
    store: SQLiteMetadataStore,
) -> list[dict[str, Any]]:
    inputs: list[dict[str, Any]] = []
    if youtube_analysis_path is not None:
        inputs.append(
            _load_input(
                project_id=project_id,
                product_id=product_id,
                path=youtube_analysis_path,
                kind="youtube_analysis",
                source_type=SOURCE_TYPE_YOUTUBE,
                config=config,
                store=store,
            )
        )
    if manga_article_rag_path is not None:
        inputs.append(
            _load_input(
                project_id=project_id,
                product_id=product_id,
                path=manga_article_rag_path,
                kind="manga_article_rag",
                source_type=SOURCE_TYPE_ARTICLE,
                config=config,
                store=store,
            )
        )
    return inputs


def _load_input(
    *,
    project_id: str,
    product_id: str,
    path: Path,
    kind: str,
    source_type: str,
    config: RuntimeConfig,
    store: SQLiteMetadataStore,
) -> dict[str, Any]:
    if not path.exists() or not path.is_file():
        raise FileNotFoundError(f"DPro manga script input not found: {path}")
    payload = json.loads(path.read_text(encoding="utf-8"))
    source_hash = file_content_hash(path)
    raw_path = _copy_raw_file(config, project_id, product_id, source_hash, path)
    source_id = stable_id("src", source_type, project_id, product_id, source_hash)
    source = store.sources.get(source_id)
    if source is None:
        source = store.sources.create(
            Source(
                source_id=source_id,
                project_id=project_id,
                product_id=product_id,
                source_type=source_type,
                ownership="competitor",
                locator=str(path),
                raw_path=str(raw_path),
                content_hash=source_hash,
            )
        )
    return {"kind": kind, "path": path, "payload": payload, "source": source, "raw_path": str(raw_path)}


def _patterns_from_youtube_analysis(item: dict[str, Any]) -> tuple[list[PatternRecord], list[dict[str, str]]]:
    payload = item["payload"]
    source = item["source"]
    run_id = str(payload.get("run_id") or "")
    dominant = payload.get("abstracted_patterns", {}).get("dominant_translation", [])
    records: list[PatternRecord] = []
    raw_scripts: list[dict[str, str]] = []
    for index, row in enumerate(payload.get("adopted_scripts") or [], start=1):
        source_dpro_id = str(row.get("id") or row.get("item_id") or f"youtube-{index}")
        raw_scripts.append({"id": source_dpro_id, "text": _raw_script_text(row)})
        axis_matches = row.get("axis_matches") or {}
        emitted: set[str] = set()
        emitted_chunk_types: set[str] = set()
        for axis, chunk_type in V1_AXIS_TO_CHUNK_TYPE.items():
            if not axis_matches.get(axis):
                continue
            key = f"{axis}:{chunk_type}"
            if key in emitted:
                continue
            emitted.add(key)
            emitted_chunk_types.add(chunk_type)
            records.append(
                _pattern_record(
                    source_kind="youtube_analysis",
                    source=source,
                    run_id=run_id,
                    source_file=str(item["path"]),
                    raw_path=str(item["raw_path"]),
                    source_dpro_id=source_dpro_id,
                    row=row,
                    chunk_type=chunk_type,
                    pattern_axis=axis,
                    text=_render_v1_pattern_text(row=row, axis=axis, chunk_type=chunk_type, dominant=dominant),
                )
            )
        if axis_matches.get("conflict") and "objection_turn" not in emitted_chunk_types:
            records.append(
                _pattern_record(
                    source_kind="youtube_analysis",
                    source=source,
                    run_id=run_id,
                    source_file=str(item["path"]),
                    raw_path=str(item["raw_path"]),
                    source_dpro_id=source_dpro_id,
                    row=row,
                    chunk_type="objection_turn",
                    pattern_axis="derived_objection_turn",
                    text=_render_v1_pattern_text(row=row, axis="derived_objection_turn", chunk_type="objection_turn", dominant=dominant),
                )
            )
        dialogue_record = _dialogue_micro_pattern_record(
            source_kind="youtube_analysis",
            source=source,
            run_id=run_id,
            source_file=str(item["path"]),
            raw_path=str(item["raw_path"]),
            source_dpro_id=source_dpro_id,
            row=row,
        )
        if dialogue_record is not None:
            records.append(dialogue_record)
    return records, raw_scripts


def _patterns_from_manga_article_rag(item: dict[str, Any]) -> tuple[list[PatternRecord], list[dict[str, str]]]:
    payload = item["payload"]
    source = item["source"]
    run_id = str(payload.get("run_id") or "")
    records: list[PatternRecord] = []
    raw_scripts: list[dict[str, str]] = []
    for index, row in enumerate(payload.get("adopted_sources") or [], start=1):
        source_dpro_id = str(row.get("row_id") or row.get("id") or f"manga-article-{index}")
        raw_scripts.append({"id": source_dpro_id, "text": _raw_script_text(row)})
        chunk_types: dict[str, str] = {}
        for tag in _as_list(row.get("pattern_tags")):
            chunk_type = V2_TAG_TO_CHUNK_TYPE.get(str(tag))
            if chunk_type:
                chunk_types[chunk_type] = str(tag)
        for lesson in _as_list(row.get("abstracted_story_lesson")):
            chunk_type = _chunk_type_from_lesson(str(lesson))
            chunk_types.setdefault(chunk_type, f"lesson:{chunk_type}")
        for chunk_type, axis in chunk_types.items():
            records.append(
                _pattern_record(
                    source_kind="manga_article_rag",
                    source=source,
                    run_id=run_id,
                    source_file=str(item["path"]),
                    raw_path=str(item["raw_path"]),
                    source_dpro_id=source_dpro_id,
                    row=row,
                    chunk_type=chunk_type,
                    pattern_axis=axis,
                    text=_render_v2_pattern_text(row=row, chunk_type=chunk_type),
                )
            )
        dialogue_record = _dialogue_micro_pattern_record(
            source_kind="manga_article_rag",
            source=source,
            run_id=run_id,
            source_file=str(item["path"]),
            raw_path=str(item["raw_path"]),
            source_dpro_id=source_dpro_id,
            row=row,
        )
        if dialogue_record is not None:
            records.append(dialogue_record)
    return records, raw_scripts


def _pattern_record(
    *,
    source_kind: str,
    source: Source,
    run_id: str,
    source_file: str,
    raw_path: str,
    source_dpro_id: str,
    row: dict[str, Any],
    chunk_type: str,
    pattern_axis: str,
    text: str,
    extra_metadata: dict[str, Any] | None = None,
    evidence_field: str = "abstracted_structure",
    basis_type: str = "structure_only_abstraction",
) -> PatternRecord:
    evidence_refs = {
        "source_id": source.source_id,
        "source_dpro_id": source_dpro_id,
        "source_run_id": run_id,
        "source_file": source_file,
        "raw_path": raw_path,
        "score_policy": "DPro cost_difference/play_count_difference are acquisition proxies only, not CVR, revenue, sales, or profitability proof.",
        "reuse_permission": "reference_structure_only",
        "copy_reuse_allowed": False,
        "field_refs": [
            {
                "source_type": "dpro_script",
                "source_dpro_id": source_dpro_id,
                "field": evidence_field,
                "basis_type": basis_type,
                "confidence": 0.8,
            }
        ],
    }
    metadata = {
        "source_kind": source_kind,
        "source_product_name": str(row.get("product_name") or ""),
        "source_genre_name": str(row.get("genre_name") or ""),
        "source_query_id": str(row.get("source_query_id") or ""),
        "axis_score": row.get("axis_score"),
        "hook_type": str(row.get("inferred_hook_type") or ""),
        "structural_score": row.get("structural_score"),
        "pattern_tags": row.get("pattern_tags") or [],
        "lp_text_status": row.get("lp_text_status") or "",
    }
    if extra_metadata:
        metadata.update(extra_metadata)
    return PatternRecord(
        source_kind=source_kind,
        source_id=source.source_id,
        source_run_id=run_id,
        source_file=source_file,
        raw_path=raw_path,
        source_dpro_id=source_dpro_id,
        transition_type=str(row.get("transition_type") or ""),
        cost_difference=str(row.get("cost_difference") or ""),
        play_count_difference=str(row.get("play_count_difference") or ""),
        chunk_type=chunk_type,
        pattern_axis=pattern_axis,
        text=text,
        evidence_refs=evidence_refs,
        metadata=metadata,
    )


def _dialogue_micro_pattern_record(
    *,
    source_kind: str,
    source: Source,
    run_id: str,
    source_file: str,
    raw_path: str,
    source_dpro_id: str,
    row: dict[str, Any],
) -> PatternRecord | None:
    raw_text = _raw_script_text(row)
    if len(_normalize_for_similarity(raw_text)) < 18:
        return None
    profile = _dialogue_profile(row, raw_text)
    speech_role = _dialogue_speech_role(row, profile)
    return _pattern_record(
        source_kind=source_kind,
        source=source,
        run_id=run_id,
        source_file=source_file,
        raw_path=raw_path,
        source_dpro_id=source_dpro_id,
        row=row,
        chunk_type=DIALOGUE_MICRO_CHUNK_TYPE,
        pattern_axis=f"dialogue_micro:{speech_role}",
        text=_render_dialogue_micro_pattern_text(speech_role=speech_role, profile=profile),
        extra_metadata={
            "speech_role": speech_role,
            "dialogue_abstraction_level": "micro_style_only",
            "dialogue_feature_schema_version": "1",
            "dialogue_profile": profile,
            "raw_dialogue_embedded": False,
            "raw_phrase_examples_embedded": False,
        },
        evidence_field="dialogue_micro_profile",
        basis_type="nonquoted_dialogue_micro_abstraction",
    )


def _render_v1_pattern_text(*, row: dict[str, Any], axis: str, chunk_type: str, dominant: list[str]) -> str:
    template = TYPE_TEMPLATES[chunk_type]
    hook_type = str(row.get("inferred_hook_type") or "unknown")
    axis_score = row.get("axis_score", "")
    lessons = " / ".join(str(item) for item in dominant[:3])
    return _normalize_text(
        f"漫画台本構造chunk: {chunk_type}。"
        f"観察軸: {axis}。"
        f"観察された構造: {template['observed']}"
        f"売れている理由の仮説: {template['why']}"
        f"転用ルール: {template['transfer']}"
        f"補助観察: hook_type={hook_type}, axis_score={axis_score}。"
        f"共通構造メモ: {lessons}。"
        f"コピー禁止ルール: {CHUNK_COPY_BOUNDARY}"
    )


def _render_dialogue_micro_pattern_text(*, speech_role: str, profile: dict[str, Any]) -> str:
    template = DIALOGUE_ROLE_TEMPLATES[speech_role]
    rhythm = profile["rhythm"]
    temperature = profile["emotional_temperature"]
    return _normalize_text(
        f"漫画台本セリフ微細chunk: {DIALOGUE_MICRO_CHUNK_TYPE}。"
        f"発話役割: {speech_role}。"
        f"観察された会話作法: {template['observed']}"
        f"売れている理由の仮説: {template['why']}"
        f"感情温度: anxiety={temperature['anxiety']}, doubt={temperature['doubt']}, reassurance={temperature['reassurance']}, delight={temperature['delight']}, urgency={temperature['urgency']}。"
        f"リズム特性: sentence_count={rhythm['sentence_count']}, avg_sentence_length_bucket={rhythm['avg_sentence_length_bucket']}, question_density={rhythm['question_density']}, exclamation_density={rhythm['exclamation_density']}, pause_density={rhythm['pause_density']}, hesitation_present={rhythm['hesitation_present']}, softener_present={rhythm['softener_present']}。"
        f"転用ルール: {template['transfer']}"
        f"コピー禁止ルール: {DIALOGUE_COPY_BOUNDARY}{CHUNK_COPY_BOUNDARY}"
    )


def _render_v2_pattern_text(*, row: dict[str, Any], chunk_type: str) -> str:
    template = TYPE_TEMPLATES[chunk_type]
    matching_lessons = [
        str(item)
        for item in _as_list(row.get("abstracted_story_lesson"))
        if _chunk_type_from_lesson(str(item)) == chunk_type
    ]
    lessons = " / ".join(matching_lessons[:2]) or template["transfer"]
    tags = ", ".join(str(tag) for tag in _as_list(row.get("pattern_tags")))
    return _normalize_text(
        f"漫画記事LP構造chunk: {chunk_type}。"
        f"観察された構造: {template['observed']}"
        f"売れている理由の仮説: {template['why']}"
        f"転用ルール: {lessons}。"
        f"タグ観察: {tags or 'none'}。"
        f"コピー禁止ルール: {CHUNK_COPY_BOUNDARY}"
    )


def _chunk_type_from_lesson(lesson: str) -> str:
    for keywords, chunk_type in LESSON_KEYWORDS_TO_CHUNK_TYPE:
        if any(keyword in lesson for keyword in keywords):
            return chunk_type
    return "proof_scene"


def _dialogue_profile(row: dict[str, Any], raw_text: str) -> dict[str, Any]:
    normalized = raw_text.strip()
    sentences = [item for item in re.split(r"[。！？!?]\s*", normalized) if item.strip()]
    sentence_lengths = [len(_normalize_for_similarity(sentence)) for sentence in sentences if sentence.strip()]
    question_count = len(re.findall(r"[？?]", normalized))
    exclamation_count = len(re.findall(r"[！!]", normalized))
    pause_count = normalized.count("…") + normalized.count("...") + normalized.count("・・") + normalized.count("、、")
    rhythm = {
        "sentence_count": len(sentence_lengths),
        "avg_sentence_length_bucket": _length_bucket(sum(sentence_lengths) / max(len(sentence_lengths), 1)),
        "question_density": _density_bucket(question_count, len(sentence_lengths)),
        "exclamation_density": _density_bucket(exclamation_count, len(sentence_lengths)),
        "pause_density": _density_bucket(pause_count, len(sentence_lengths)),
        "hesitation_present": _contains_any(normalized, ("でも", "いや", "うーん", "え", "あれ", "本当に", "どうしよう", "迷", "不安")),
        "softener_present": _contains_any(normalized, ("かな", "かも", "ですね", "ですよ", "まず", "一度", "だけ", "安心", "大丈夫")),
        "dialogue_turn_count_bucket": _turn_count_bucket(normalized),
    }
    emotional_temperature = {
        "anxiety": _temperature_bucket(_keyword_count(normalized, ("不安", "心配", "怖", "失敗", "迷", "困", "後悔", "大丈夫"))),
        "doubt": _temperature_bucket(_keyword_count(normalized, ("でも", "本当", "なぜ", "どう", "高", "手抜き", "怪しい", "違う")) + question_count),
        "reassurance": _temperature_bucket(_keyword_count(normalized, ("安心", "大丈夫", "選べ", "確認", "わかる", "でき", "まず"))),
        "delight": _temperature_bucket(_keyword_count(normalized, ("嬉", "ありがとう", "よかった", "美味", "最高", "喜", "笑")) + exclamation_count),
        "urgency": _temperature_bucket(_keyword_count(normalized, ("今", "早", "限定", "すぐ", "今日", "期限", "締切"))),
    }
    axis_matches = row.get("axis_matches") or {}
    return {
        "rhythm": rhythm,
        "emotional_temperature": emotional_temperature,
        "dominant_emotion": _dominant_emotion(emotional_temperature),
        "source_axis_hints": sorted(str(key) for key, value in axis_matches.items() if value),
        "source_pattern_tag_hints": [str(tag) for tag in _as_list(row.get("pattern_tags"))],
        "raw_char_count_bucket": _raw_char_count_bucket(len(_normalize_for_similarity(raw_text))),
    }


def _dialogue_speech_role(row: dict[str, Any], profile: dict[str, Any]) -> str:
    axis_matches = row.get("axis_matches") or {}
    tags = {str(tag) for tag in _as_list(row.get("pattern_tags"))}
    rhythm = profile["rhythm"]
    dominant_emotion = profile["dominant_emotion"]
    if axis_matches.get("cta_repetition") or axis_matches.get("scarcity_or_timing") or "urgency_or_timing" in tags:
        return "cta_nudge"
    if axis_matches.get("final_reminder") or "before_after_emotion" in tags or dominant_emotion == "delight":
        return "emotional_payoff"
    if axis_matches.get("demo_or_proof") or "authority_proof" in tags:
        return "proof_assurance"
    if axis_matches.get("value_price_inversion") or "choice_architecture" in tags:
        return "guide_reframe"
    if axis_matches.get("conflict") or rhythm["question_density"] in {"single", "repeated"} or dominant_emotion in {"anxiety", "doubt"}:
        return "skeptic_objection"
    return "hook_self_projection"


def _raw_script_text(row: dict[str, Any]) -> str:
    return "\n".join(
        str(row.get(key) or "")
        for key in ("ad_start_sentence", "ad_all_sentence", "ad_all_sentence_excerpt", "lp_text_excerpt")
        if str(row.get(key) or "").strip()
    )


def _as_list(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    if isinstance(value, tuple):
        return list(value)
    return [value]


def _pattern_proxy_score(pattern: PatternRecord) -> float:
    cost = _number(pattern.cost_difference)
    play = _number(pattern.play_count_difference)
    if cost <= 0 and play <= 0:
        return 0.0
    return round(min(1.0, ((cost ** 0.5) + (play ** 0.5)) / 10000), 4)


def _chunk_jsonl_row(chunk: Chunk) -> dict[str, Any]:
    return {
        "chunk_id": chunk.chunk_id,
        "source_id": chunk.source_id,
        "project_id": chunk.project_id,
        "product_id": chunk.product_id,
        "domain": chunk.domain,
        "modality": chunk.modality,
        "chunk_type": chunk.chunk_type,
        "text": chunk.text,
        "score": chunk.score,
        "metadata": chunk.metadata,
        "evidence_refs": chunk.evidence_refs,
        "embedding_provider": chunk.embedding_provider,
        "embedding_model": chunk.embedding_model,
        "embedding_dim": chunk.embedding_dim,
        "schema_version": chunk.schema_version,
    }


def _load_generated_ocr_rows(path: Path) -> list[dict[str, str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload if isinstance(payload, list) else payload.get("rows", [])
    result: list[dict[str, str]] = []
    for index, row in enumerate(rows or [], start=1):
        if not isinstance(row, dict):
            continue
        text = str(row.get("ocr_text") or row.get("text") or row.get("image_text") or "")
        result.append({"id": str(row.get("id") or row.get("panel_id") or index), "text": text})
    return result


def _raw_similarity(text: str, raw_scripts: list[dict[str, str]]) -> dict[str, Any]:
    normalized = _normalize_for_similarity(text)
    if len(normalized) < SIMILARITY_NGRAM:
        return {"status": "PASS", "matches": []}
    grams = {normalized[index : index + SIMILARITY_NGRAM] for index in range(0, len(normalized) - SIMILARITY_NGRAM + 1)}
    matches = []
    for raw in raw_scripts:
        raw_text = _normalize_for_similarity(raw.get("text", ""))
        if len(raw_text) < SIMILARITY_NGRAM:
            continue
        hit = next((gram for gram in grams if gram in raw_text), "")
        if hit:
            matches.append({"source_dpro_id": raw.get("id", ""), "overlap": hit, "overlap_chars": len(hit)})
    return {"status": "BLOCKED" if matches else "PASS", "matches": matches}


def _normalize_for_similarity(text: str) -> str:
    return re.sub(r"[\s、。,.!?！？「」『』（）()\[\]【】:：;；・…/\\|ー\-]+", "", text)


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _number(value: object) -> float:
    try:
        return float(re.sub(r"[^\d.\-]", "", str(value)))
    except ValueError:
        return 0.0


def _contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    return any(keyword in text for keyword in keywords)


def _keyword_count(text: str, keywords: tuple[str, ...]) -> int:
    return sum(text.count(keyword) for keyword in keywords)


def _length_bucket(value: float) -> str:
    if value <= 8:
        return "very_short"
    if value <= 18:
        return "short"
    if value <= 35:
        return "medium"
    return "long"


def _density_bucket(count: int, sentence_count: int) -> str:
    if count <= 0:
        return "none"
    if count == 1 or sentence_count <= 2:
        return "single"
    return "repeated"


def _turn_count_bucket(text: str) -> str:
    turn_like_count = len(re.findall(r"[「」『』\n]", text))
    if turn_like_count <= 2:
        return "single_voice_or_summary"
    if turn_like_count <= 8:
        return "two_to_three_turns"
    return "multi_turn_dialogue"


def _temperature_bucket(score: int) -> str:
    if score <= 0:
        return "none"
    if score <= 2:
        return "low"
    if score <= 5:
        return "medium"
    return "high"


def _dominant_emotion(temperature: dict[str, str]) -> str:
    weights = {"none": 0, "low": 1, "medium": 2, "high": 3}
    ranked = sorted(temperature.items(), key=lambda item: (-weights.get(item[1], 0), item[0]))
    return ranked[0][0] if ranked and weights.get(ranked[0][1], 0) > 0 else "neutral"


def _raw_char_count_bucket(length: int) -> str:
    if length < 80:
        return "short"
    if length < 240:
        return "medium"
    return "long"


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def _copy_raw_file(config: RuntimeConfig, project_id: str, product_id: str, source_hash: str, path: Path) -> Path:
    raw_dir = config.raw_dir / _safe_path_part(project_id) / _safe_path_part(product_id) / "dpro_manga_scripts" / source_hash[:16]
    raw_dir.mkdir(parents=True, exist_ok=True)
    destination = raw_dir / path.name
    if path.resolve() != destination.resolve():
        shutil.copy2(path, destination)
    return destination


def _safe_path_part(value: str) -> str:
    return "".join(character if character.isalnum() or character in {"-", "_"} else "_" for character in value)


def _default_output_dir(youtube_analysis_path: str | Path | None, manga_article_rag_path: str | Path | None) -> Path:
    for candidate in (manga_article_rag_path, youtube_analysis_path):
        if candidate:
            return Path(candidate).parent
    return Path(".")


def _embedding_provider_from_config(config: RuntimeConfig) -> EmbeddingProvider:
    if config.embedding_provider == "fake":
        return FakeEmbeddingProvider(dimension=config.embedding_dim)
    if config.embedding_provider == "gemini":
        return GeminiEmbeddingProvider(model_name=config.embedding_model, dimension=config.embedding_dim)
    raise ValueError(f"Unsupported embedding provider: {config.embedding_provider}")


def _is_canonical(provider: EmbeddingProvider) -> bool:
    return (
        provider.provider_name == "gemini"
        and provider.model_name == "gemini-embedding-2"
        and provider.dimension == 3072
        and provider.schema_version == "1"
    )
