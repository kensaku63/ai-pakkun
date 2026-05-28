#!/usr/bin/env python3
"""generate.py — gpt-image-2 でバナーを生成

prompts.json を読み、templates.yaml の image_model を使って
N枚の PNG を出力する。モデル ID はハードコード禁止（ピボット契約2）。

Usage:
  python generate.py --prompts prompts.json --templates templates.yaml --out output/banners/<slug>/<date>/
"""

import argparse
import base64
import hashlib
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path

import yaml

API_ENDPOINT = "images.generate"


def load_yaml(p: Path):
    with p.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(p: Path):
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def assert_model_pin(templates: dict):
    """templates.yaml の image_model と source_of_truth の整合を確認（ピボット契約2）。"""
    model = templates.get("image_model")
    sot_path = templates.get("image_model_source_of_truth")
    if not model:
        raise SystemExit("templates.yaml: image_model が宣言されていない")
    if sot_path and Path(sot_path).exists():
        sot = Path(sot_path).read_text(encoding="utf-8")
        if model not in sot:
            print(
                f"WARNING: image_model={model!r} が source_of_truth ({sot_path}) に見つからない。"
                f"ピボット契約2違反の可能性。HANDOVER に degraded mode を記録してください。",
                file=sys.stderr,
            )
    return model


def assert_generation_contract(templates: dict, prompts: dict) -> dict:
    """templates.yaml と prompts.json の Image2 API-only 契約が一致することを確認する。"""
    template_contract = templates.get("generation_contract")
    prompt_contract = prompts.get("generation_contract")
    if not isinstance(template_contract, dict) or not template_contract:
        raise SystemExit("templates.yaml: generation_contract が宣言されていない")
    if not isinstance(prompt_contract, dict) or not prompt_contract:
        raise SystemExit("prompts.json: generation_contract が宣言されていない")
    if prompt_contract != template_contract:
        raise SystemExit("generation_contract mismatch: prompts.json must be composed from the same templates.yaml")

    required = {
        "final_visual_source": "image2_api_response",
        "visible_information_policy": "all_visible_copy_and_cta_must_be_generated_by_image2",
        "fallback_policy": "block_on_api_missing_or_failed",
    }
    for key, expected in required.items():
        if template_contract.get(key) != expected:
            raise SystemExit(f"generation_contract.{key} must be {expected!r}")
    return template_contract


def contract_default_operations(contract: dict) -> list[str]:
    allowed = contract.get("allowed_post_api_operations", [])
    defaults = ["decode_base64", "write_raw_png", "checksum"]
    return [op for op in defaults if op in allowed]


def default_run_log_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "logs"


def read_jsonl_tail(path: Path, n: int) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows[-n:]


def count_jsonl(path: Path) -> int:
    if not path.exists():
        return 0
    with path.open(encoding="utf-8") as f:
        return sum(1 for line in f if line.strip())


def append_jsonl(path: Path, row: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def prompt_summary(prompts: dict) -> dict:
    patterns = prompts.get("patterns", [])
    first = patterns[0] if patterns else {}
    return {
        "ad_concept_15": first.get("ad_concept_15"),
        "instinct_trigger": first.get("instinct_trigger"),
        "accepted_copy": first.get("catch_copy"),
        "benefit_key_visual": first.get("benefit_key_visual"),
        "core_competence_refs": first.get("core_competence_refs", []),
        "usp_refs": first.get("usp_refs", []),
    }


def append_run_logs(
    *,
    prompts: dict,
    out_dir: Path,
    run_log_dir: Path,
    final_count: int,
    dry_run: bool,
    qa_flags: dict,
) -> dict:
    threshold = 5
    run_log = run_log_dir / "banner_generation_runs.jsonl"
    reflection_log = run_log_dir / "reflection_suggestions.jsonl"
    run_index = count_jsonl(run_log) + 1
    summary = prompt_summary(prompts)
    run_id = prompts.get("run_id") or f"{prompts.get('project', 'banner')}-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    reflection_needed = (run_index % threshold) == 0
    record = {
        "run_index": run_index,
        "run_id": run_id,
        "logged_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "project": prompts.get("project"),
        "output_path": str(out_dir),
        "dry_run": dry_run,
        "planned_count": prompts.get("pattern_count_n"),
        "final_count": final_count,
        "ocr_summary": None,
        "qa_flags": qa_flags,
        "reflection_suggestion_needed": reflection_needed,
        **summary,
    }
    append_jsonl(run_log, record)

    if reflection_needed:
        recent = read_jsonl_tail(run_log, threshold)
        suggestion = {
            "triggered_at": record["logged_at"],
            "run_index": run_index,
            "source_run_log": str(run_log),
            "recent_projects": sorted({str(row.get("project")) for row in recent if row.get("project")}),
            "recent_ad_concepts": [row.get("ad_concept_15") for row in recent if row.get("ad_concept_15")],
            "recent_accepted_copies": [row.get("accepted_copy") for row in recent if row.get("accepted_copy")],
            "recent_benefit_key_visuals": [row.get("benefit_key_visual") for row in recent if row.get("benefit_key_visual")],
            "proposal": [
                "広告コンセプト15字以下が一般語に寄っていないか見直す",
                "刺さる本能とコピーがズレていないか見直す",
                "benefit_key_visualが場面指定ではなくベネフィット直感になっているか見直す",
                "需要度・Only1性・記憶残存性・USP活用度の採点軸を更新する",
            ],
        }
        append_jsonl(reflection_log, suggestion)

    return {
        "run_log_path": str(run_log),
        "reflection_log_path": str(reflection_log),
        "reflection_suggestion_needed": reflection_needed,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompts", required=True, type=Path)
    ap.add_argument("--templates", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--dry-run", action="store_true",
                    help="API を叩かず prompts.json の整合性だけ確認")
    ap.add_argument("--run-log-dir", type=Path, default=None,
                    help="banner_generation_runs.jsonl / reflection_suggestions.jsonl の出力先")
    args = ap.parse_args()

    templates = load_yaml(args.templates)
    model = assert_model_pin(templates)

    prompts = load_json(args.prompts)
    if prompts.get("model") != model:
        raise SystemExit(
            f"model mismatch: prompts.json.model={prompts.get('model')!r} != templates.image_model={model!r}"
        )
    generation_contract = assert_generation_contract(templates, prompts)
    post_api_operations = contract_default_operations(generation_contract)

    args.out.mkdir(parents=True, exist_ok=True)
    log_path = args.out / "generation.log"
    log = open(log_path, "a", encoding="utf-8")

    def logline(msg: str):
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        print(line)
        log.write(line + "\n")
        log.flush()

    logline(f"=== banner-generator generate.py start ===")
    logline(f"model: {model}")
    logline(f"api_endpoint: {API_ENDPOINT}")
    logline("generation_contract: Image2 API response is the final visual source")
    logline(f"project: {prompts['project']}, n: {prompts['pattern_count_n']}, size: {prompts['size']}")
    run_log_dir = args.run_log_dir or default_run_log_dir()

    if args.dry_run:
        logline("dry-run: skipping API calls")
        for p in prompts["patterns"]:
            logline(f"  would generate {p['filename']} (hook={p['hook_id']}, dim={p['dimension']})")
        run_log_info = append_run_logs(
            prompts=prompts,
            out_dir=args.out,
            run_log_dir=run_log_dir,
            final_count=0,
            dry_run=True,
            qa_flags={"dry_run": True, "degraded_mode": prompts.get("degraded_mode", False)},
        )
        logline(f"run_log: {run_log_info['run_log_path']}")
        if run_log_info["reflection_suggestion_needed"]:
            logline(f"reflection_suggestion: {run_log_info['reflection_log_path']}")
        log.close()
        return

    # OpenAI client は遅延 import（dry-run でライブラリがなくても動かしたい）
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        logline("ERROR: OPENAI_API_KEY が未設定。.env を読み込むか環境変数を設定してください")
        log.close()
        sys.exit(2)

    try:
        from openai import OpenAI  # type: ignore
    except ImportError:
        logline("ERROR: openai パッケージが未インストール。pip install openai")
        log.close()
        sys.exit(3)

    client = OpenAI(api_key=api_key)

    results = []
    for p in prompts["patterns"]:
        fn = args.out / p["filename"]
        logline(f"generating {p['filename']} (hook={p['hook_id']}, dim={p['dimension']}) ...")
        t0 = time.time()
        try:
            resp = client.images.generate(
                model=model,
                prompt=p["prompt"],
                size=p["size"],
                n=1,
            )
            b64 = resp.data[0].b64_json
            png_bytes = base64.b64decode(b64)
            raw_sha256 = hashlib.sha256(png_bytes).hexdigest()
            fn.write_bytes(png_bytes)
            elapsed = time.time() - t0
            logline(f"  -> {fn.name} ({len(png_bytes)/1024:.0f} KB, {elapsed:.1f}s)")
            p_out = dict(p)
            p_out["api_endpoint"] = API_ENDPOINT
            p_out["bytes"] = len(png_bytes)
            p_out["raw_image_sha256"] = raw_sha256
            p_out["post_api_operations"] = post_api_operations
            p_out["elapsed_sec"] = round(elapsed, 2)
            results.append(p_out)
        except Exception as e:
            logline(f"  FAILED: {type(e).__name__}: {e}")
            p_out = dict(p)
            p_out["error"] = f"{type(e).__name__}: {e}"
            results.append(p_out)

    metadata = {
        "project": prompts["project"],
        "lp_url": prompts["lp_url"],
        "model": model,
        "api_endpoint": API_ENDPOINT,
        "generation_contract": generation_contract,
        "media_format": prompts["media_format"],
        "size": prompts["size"],
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "patterns": results,
        "post_api_operations": templates.get("post_api_operations_default", post_api_operations),
        "copy_refinement_policy": prompts.get("copy_refinement_policy", templates.get("copy_refinement_policy", {})),
        "diagnostics": prompts.get("diagnostics", {}),
        "degraded_mode": prompts.get("degraded_mode", False),
    }
    metadata_path = args.out / "metadata.json"
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    logline(f"wrote {metadata_path}")

    # prompts.json も成果物として複製
    (args.out / "prompts.json").write_text(json.dumps(prompts, ensure_ascii=False, indent=2), encoding="utf-8")

    success = sum(1 for r in results if "error" not in r)
    run_log_info = append_run_logs(
        prompts=prompts,
        out_dir=args.out,
        run_log_dir=run_log_dir,
        final_count=success,
        dry_run=False,
        qa_flags={
            "degraded_mode": prompts.get("degraded_mode", False),
            "all_patterns_succeeded": success == len(results),
        },
    )
    metadata["run_log_path"] = run_log_info["run_log_path"]
    metadata["reflection_log_path"] = run_log_info["reflection_log_path"]
    metadata["reflection_suggestion_needed"] = run_log_info["reflection_suggestion_needed"]
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    logline(f"run_log: {run_log_info['run_log_path']}")
    if run_log_info["reflection_suggestion_needed"]:
        logline(f"reflection_suggestion: {run_log_info['reflection_log_path']}")
    logline(f"=== done: {success}/{len(results)} succeeded ===")
    log.close()

    if success < len(results):
        sys.exit(4)


if __name__ == "__main__":
    main()
