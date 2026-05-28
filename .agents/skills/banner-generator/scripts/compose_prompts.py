#!/usr/bin/env python3
"""compose_prompts.py — フック割当 + プロンプト合成

filled brief を受け取り、N個のフックを次元・連続・id重複の3制約で機械選定し、
gpt-image-2 用プロンプトを合成して prompts.json を出す。
templates.yaml に Python 側の if 分岐ロジックを置かない（ピボット契約3）。

Usage:
  python compose_prompts.py --brief filled.json --templates templates.yaml --out prompts.json
"""

import argparse
import json
import re
from pathlib import Path

import yaml


def load_yaml(p: Path):
    with p.open(encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_json(p: Path):
    with p.open(encoding="utf-8") as f:
        return json.load(f)


def slugify(s: str) -> str:
    s = re.sub(r"[^\w\-]+", "-", s, flags=re.UNICODE)
    return s.strip("-").lower()[:40]


def fallback_benefit_key_visual(value) -> str:
    """旧 key_visual_direction から benefit_key_visual を互換生成する。"""
    if isinstance(value, dict):
        parts = [
            value.get("after"),
            value.get("emotional_core"),
            value.get("change_metaphor"),
            value.get("before"),
        ]
        text = " / ".join(str(part).strip() for part in parts if str(part or "").strip())
    else:
        text = str(value or "").strip()
    return text[:40]


def list_line(values) -> str:
    if not values:
        return "未指定"
    if isinstance(values, list):
        return " ／ ".join(str(v).strip() for v in values if str(v).strip()) or "未指定"
    return str(values).strip() or "未指定"


def copy_selection_meta(brief: dict) -> dict:
    accepted = brief["catch_copy"]
    candidates = brief.get("copy_candidates") or [accepted]
    scores = brief.get("copy_candidate_scores") or [
        {
            "copy": accepted,
            "selected": True,
            "demand_score": None,
            "only1_vector_score": None,
            "copy_memory_score": None,
            "usp_activation_score": None,
            "reason": "brief.catch_copy accepted; no explicit candidate scores supplied",
        }
    ]
    selected = None
    for row in scores:
        if isinstance(row, dict) and (row.get("selected") or row.get("copy") == accepted):
            selected = row
            break
    selected = selected or {}
    return {
        "accepted_copy": accepted,
        "copy_candidates": candidates,
        "copy_candidate_scores": scores,
        "accepted_reason": selected.get("reason", "highest available copy fit"),
        "demand_score": selected.get("demand_score"),
        "only1_vector_score": selected.get("only1_vector_score"),
        "copy_memory_score": selected.get("copy_memory_score"),
        "usp_activation_score": selected.get("usp_activation_score"),
    }


def select_hooks(persona: dict, hook_taxonomy: list[dict], n: int, rules: dict) -> tuple[list[dict], dict]:
    """N個のフックを制約に従って選定。返り値=（選ばれたhook, 診断情報）"""

    # ペルソナの hidden_truth + psychological_lock + current_pain から重要次元を推定
    text = " ".join(filter(None, [
        persona.get("hidden_truth", ""),
        persona.get("psychological_lock", ""),
        persona.get("current_pain", ""),
    ]))

    # 次元ヒント検出（部分文字列マッチ）
    dim_hints = {
        "経済": ["お金", "もったいない", "家賃", "コスト", "損", "支払", "出費"],
        "心理": ["無理", "決めつけ", "立場", "自分には", "禁止", "常識"],
        "時間": ["更新ごと", "いつまで", "今すぐ", "短時間", "30秒", "1分"],
        "関係": ["みんな", "他人", "周り", "同じ年収", "気になる"],
        "知識": ["わからない", "答え", "知りたい", "9問", "白黒"],
    }
    dim_score = {dim: 0 for dim in dim_hints}
    for dim, words in dim_hints.items():
        for w in words:
            if w in text:
                dim_score[dim] += 1

    # スコア降順、同点はカノニカル順
    canonical_order = ["心理", "知識", "時間", "経済", "関係"]
    dim_priority = sorted(
        canonical_order,
        key=lambda d: (-dim_score[d], canonical_order.index(d))
    )

    min_dims = rules.get("min_dimensions_used", 3)
    forbid_consec = rules.get("forbid_same_dimension_consecutive", True)
    forbid_dup_id = rules.get("forbid_duplicate_hook_id", True)

    selected = []
    used_ids = set()
    used_dims = set()
    last_dim = None

    # 選定ループ
    for i in range(n):
        # 候補プール: 制約を全部満たす hooks
        candidates = []
        for hook in hook_taxonomy:
            if forbid_dup_id and hook["id"] in used_ids:
                continue
            if forbid_consec and last_dim is not None and hook["dimension"] == last_dim:
                continue
            candidates.append(hook)

        if not candidates:
            # 連続制約だけ緩める
            for hook in hook_taxonomy:
                if forbid_dup_id and hook["id"] in used_ids:
                    continue
                candidates.append(hook)

        if not candidates:
            break

        # 優先度: (1) 未使用 dimension を優先 (2) dim_priority の上位を優先
        def score(h):
            unseen = 0 if h["dimension"] in used_dims else 1
            prio = -dim_priority.index(h["dimension"]) if h["dimension"] in dim_priority else -99
            return (unseen, prio)

        candidates.sort(key=score, reverse=True)
        pick = candidates[0]

        selected.append(pick)
        used_ids.add(pick["id"])
        used_dims.add(pick["dimension"])
        last_dim = pick["dimension"]

    diagnostics = {
        "dim_score": dim_score,
        "dim_priority": dim_priority,
        "covered_dimensions": sorted(used_dims),
        "covered_dimensions_count": len(used_dims),
        "min_dimensions_required": min_dims,
        "degraded": len(used_dims) < min_dims,
    }
    return selected, diagnostics


def select_visual_archetypes(brief: dict, hooks: list[dict], templates: dict) -> tuple[list[dict], dict]:
    """N案が同じ見た目へ収束しないよう、visual_archetype を機械選定する。"""

    archetypes = templates.get("visual_archetypes", [])
    rules = templates.get("n_pattern_rules", {})
    n = len(hooks)

    forced_ids = brief.get("visual_archetype_assignments")
    if forced_ids:
        if len(forced_ids) != n:
            raise SystemExit(
                f"visual_archetype_assignments length mismatch: expected {n}, got {len(forced_ids)}"
            )
        id_to_arch = {a["id"]: a for a in archetypes}
        selected = [id_to_arch[aid] for aid in forced_ids if aid in id_to_arch]
        if len(selected) != n:
            raise SystemExit(f"visual_archetype_assignments contain unknown ids: {forced_ids}")
        return selected, {
            "source": "brief.visual_archetype_assignments (forced)",
            "visual_archetype_ids": [a["id"] for a in selected],
            "visual_archetype_count": len({a["id"] for a in selected}),
            "degraded": False,
        }

    if not archetypes:
        return [{} for _ in hooks], {
            "source": "none",
            "visual_archetype_ids": [],
            "visual_archetype_count": 0,
            "degraded": True,
            "reason": "templates.yaml has no visual_archetypes",
        }

    forbid_dup = rules.get("forbid_duplicate_visual_archetype_id", True)
    min_used = rules.get("min_visual_archetypes_used", min(3, n))
    text = " ".join([
        str(brief.get("project_name", "")),
        str(brief.get("concept_one_line", "")),
        str(brief.get("catch_copy", "")),
        " ".join(str(s) for s in brief.get("sub_copies", [])),
        str(brief.get("key_visual_direction", "")),
    ])

    selected: list[dict] = []
    used_ids: set[str] = set()
    last_scene = None

    for hook in hooks:
        candidates = []
        for arch in archetypes:
            if forbid_dup and arch["id"] in used_ids:
                continue
            if last_scene is not None and arch.get("scene_metaphor") == last_scene:
                continue
            avoid_words = arch.get("avoid_if_keywords", []) or []
            if any(str(w) and str(w) in text for w in avoid_words):
                continue
            candidates.append(arch)

        if not candidates:
            candidates = [a for a in archetypes if (not forbid_dup or a["id"] not in used_ids)]
        if not candidates:
            candidates = list(archetypes)

        def score(arch: dict) -> tuple[int, int, int]:
            best_hooks = arch.get("best_for_hooks", []) or []
            best_dims = arch.get("best_for_dimensions", []) or []
            hook_match = 1 if hook["id"] in best_hooks else 0
            dim_match = 1 if hook["dimension"] in best_dims else 0
            unseen_scene = 0 if arch.get("scene_metaphor") == last_scene else 1
            return (hook_match, dim_match, unseen_scene)

        candidates.sort(key=score, reverse=True)
        pick = candidates[0]
        selected.append(pick)
        used_ids.add(pick["id"])
        last_scene = pick.get("scene_metaphor")

    used_count = len({a["id"] for a in selected if a})
    return selected, {
        "source": "templates.visual_archetypes (auto)",
        "visual_archetype_ids": [a.get("id") for a in selected],
        "visual_archetype_labels": [a.get("label") for a in selected],
        "visual_archetype_count": used_count,
        "min_visual_archetypes_required": min_used,
        "degraded": used_count < min_used,
    }


def compose_prompt(brief: dict, hook: dict, visual: dict, pattern_no: int, templates: dict) -> str:
    """1パターン分の gpt-image-2 用プロンプト

    設計：Image2 は推論モデルなので具体構図を指示しない。
    オーナーが書いた原ブリーフ format を骨格に、日本語で抽象的に渡す。
    パターン差分は最後の1行（切り口）だけ。
    """

    media = templates["media_formats"][brief["media_format"]]
    p = brief["persona"]
    benefit_key_visual = brief.get("benefit_key_visual") or fallback_benefit_key_visual(
        brief.get("key_visual_direction")
    )
    if not benefit_key_visual:
        raise SystemExit("benefit_key_visual is required")

    ad_concept = brief["concept_one_line"]
    if len(ad_concept) > 15:
        raise SystemExit(f"concept_one_line must be <=15 chars: {ad_concept!r}")

    project_label = brief.get("project_display_name") or brief["project_name"]

    def q(s: str) -> str:
        """既に「」で囲まれていれば二重括弧にしない"""
        s = str(s).strip()
        return s if s.startswith("「") else f"「{s}」"

    persona_line = (
        f"年齢 {p['age_range']} ／ 属性 {p['life_stage']}／{p['occupation']} ／ "
        f"年収 {p['income']} ／ 貯金 {p['savings']} ／ "
        f"現状 {p['current_pain']} ／ "
        f"心理 {q(p['psychological_lock'])} ／ "
        f"本音 {q(p['hidden_truth'])}"
    )

    sub_copies_line = " ／ ".join(q(s) for s in brief["sub_copies"])
    cta_label = q(brief["cta_label"])
    instinct = brief["instinct_trigger"]
    core_refs = list_line(brief.get("core_competence_refs"))
    usp_refs = list_line(brief.get("usp_refs"))
    person_refs = list_line(brief.get("person_reference_assets"))
    must_include = brief.get("must_include_phrases") or []
    must_include_line = " ／ ".join(q(s) for s in must_include) if must_include else "なし"

    lines = [
        f"# pattern-{pattern_no} / hook_id: {hook['id']} / dimension: {hook['dimension']}",
        f"案件・用途：{project_label}（{brief['lp_url']}）の{media['ja_label']}広告。Image2 APIで完成バナーとして1枚で成立させる。",
        "API-only契約：表示コピー、サブコピー、CTA、装飾、ブランド統合はすべてImage2の画像内で描画する。後から文字・CTA・装飾を足さない。",
        "",
        "参考素材：ロゴ・キャラ・商品画像・人物画像は任意参照。全案で固定せず、必要なパターンだけ信頼感や本人性の材料にする。過去生成バナーは明示がない限り参照しない。",
        f"N1：{persona_line}",
        f"刺さる本能：{instinct}",
        f"広告コンセプト15字以下：{ad_concept}",
        f"表示コピー：メイン {q(brief['catch_copy'])} ／ サブ {sub_copies_line} ／ CTA {cta_label}",
        f"画像内に追加で読ませてよい語：{must_include_line}",
        f"ベネフィット起点キービジュアル：{benefit_key_visual}",
        f"コアコンピタンス/USP文脈：core={core_refs} ／ USP={usp_refs}",
        f"任意の人物/参考素材：{person_refs}",
        "",
        "細かい構図を固定せず、この本能・コンセプト・ベネフィット・USPから、N1の記憶に残る完成広告として広げてください。",
        "",
        f"このパターンの切り口：{hook['label']}（{hook['dimension']}）",
    ]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--brief", required=True, type=Path)
    ap.add_argument("--templates", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args()

    templates = load_yaml(args.templates)
    brief = load_json(args.brief)
    if not brief.get("benefit_key_visual") and brief.get("key_visual_direction"):
        fallback = fallback_benefit_key_visual(brief.get("key_visual_direction"))
        if fallback:
            brief["benefit_key_visual"] = fallback
    generation_contract = templates.get("generation_contract")
    if not isinstance(generation_contract, dict) or not generation_contract:
        raise SystemExit("templates.yaml: generation_contract is required for Image2 API-only banner generation")

    n = brief["pattern_count_n"]
    persona = brief["persona"]
    rules = templates.get("n_pattern_rules", {})
    hook_taxonomy = templates["hook_taxonomy"]

    # 既に hook_assignments が brief 内で固定されていればそれを使う
    if brief.get("hook_assignments") and len(brief["hook_assignments"]) == n:
        forced_ids = brief["hook_assignments"]
        id_to_hook = {h["id"]: h for h in hook_taxonomy}
        hooks = [id_to_hook[hid] for hid in forced_ids if hid in id_to_hook]
        diagnostics = {"source": "brief.hook_assignments (forced)"}
        if len(hooks) != n:
            raise SystemExit(f"forced hook_assignments contain unknown ids: {forced_ids}")
    else:
        hooks, diagnostics = select_hooks(persona, hook_taxonomy, n, rules)
        if len(hooks) != n:
            raise SystemExit(f"could not select {n} hooks (got {len(hooks)})")

    visual_archetypes, visual_diagnostics = select_visual_archetypes(brief, hooks, templates)

    media_size = templates["media_formats"][brief["media_format"]]["size"]

    patterns = []
    for i, h in enumerate(hooks, start=1):
        visual = visual_archetypes[i - 1] if i - 1 < len(visual_archetypes) else {}
        prompt_text = compose_prompt(brief, h, visual, i, templates)
        copy_meta = copy_selection_meta(brief)
        patterns.append({
            "pattern_id": i,
            "hook_id": h["id"],
            "hook_label": h["label"],
            "dimension": h["dimension"],
            "visual_archetype_id": visual.get("id"),
            "visual_archetype_label": visual.get("label"),
            "ad_concept_15": brief["concept_one_line"],
            "instinct_trigger": brief["instinct_trigger"],
            "benefit_key_visual": brief["benefit_key_visual"],
            "core_competence_refs": brief.get("core_competence_refs", []),
            "usp_refs": brief.get("usp_refs", []),
            "copy_memory_score": copy_meta.get("copy_memory_score"),
            "only1_vector_score": copy_meta.get("only1_vector_score"),
            "copy_selection": copy_meta,
            "size": media_size,
            "filename": f"pattern-{i}-{slugify(h['id'])}.png",
            "catch_copy": brief["catch_copy"],
            "sub_copies": brief["sub_copies"],
            "cta_label": brief["cta_label"],
            "must_include_phrases": brief.get("must_include_phrases", []),
            "visible_text_policy": generation_contract["visible_information_policy"],
            "prompt": prompt_text,
        })

    diagnostics_out = dict(diagnostics)
    diagnostics_out["visual_archetypes"] = visual_diagnostics

    out = {
        "project": brief["project_name"],
        "lp_url": brief["lp_url"],
        "model": templates["image_model"],
        "media_format": brief["media_format"],
        "size": media_size,
        "pattern_count_n": n,
        "generation_contract": generation_contract,
        "patterns": patterns,
        "copy_refinement_policy": templates.get("copy_refinement_policy", {}),
        "diagnostics": diagnostics_out,
        "degraded_mode": diagnostics.get("degraded", False) or visual_diagnostics.get("degraded", False),
    }

    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {args.out}")
    print(
        f"  patterns: {n}, dimensions covered: {diagnostics.get('covered_dimensions_count', '?')}/5, "
        f"visual archetypes: {visual_diagnostics.get('visual_archetype_count', '?')}, degraded: {out['degraded_mode']}"
    )


if __name__ == "__main__":
    main()
