#!/usr/bin/env python3
"""lp-image-optimizer: 圧縮結果の監査スクリプト。

サイズ予算（HTML 7MB/ファイル）を超えそうなものを警告し、降格提案を出す。

使い方:
    python3 audit.py \\
      --report <compress_report.json> \\
      --presets <presets.yaml> \\
      --html-patterns 3 \\
      [--out <audit.json>]
"""
import argparse
import json
from pathlib import Path

try:
    import yaml
except ImportError:
    print("ERROR: PyYAML not installed.")
    raise


BASE64_OVERHEAD = 4 / 3  # base64展開後はバイナリの約4/3


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", required=True, help="compress.py の出力レポートJSON")
    ap.add_argument("--presets", required=True, help="presets.yaml")
    ap.add_argument("--html-patterns", type=int, default=3, help="生成するHTMLパターン数（A/B/Cで3）")
    ap.add_argument("--out", help="audit結果のJSON出力先")
    args = ap.parse_args()

    rep = json.load(open(args.report, encoding="utf-8"))
    presets = yaml.safe_load(open(args.presets, encoding="utf-8"))
    items = rep["items"]

    budget = presets.get("budget", {})
    html_max_mb = budget.get("html_max_mb", 7.0)
    target_total_kb = budget.get("target_total_kb_per_html", 5000)
    warn_thresh = budget.get("warning_threshold", 0.85)
    hard_limit = budget.get("hard_limit", 1.0)

    # 1HTML分の容量見積り：FV画像1枚（A/B/Cいずれか）+ 本論共通画像
    # FV画像はパターンごとに変わるが、1HTML当たりは1枚のみ
    # → fv_a/b/c のうち最大KBを採用（最悪ケース）
    fv_items = [i for i in items if i["block_no"] == "002"]
    body_items = [i for i in items if i["block_no"] != "002"]

    fv_max_kb = max((i["new_kb"] for i in fv_items), default=0)
    body_total_kb = sum(i["new_kb"] for i in body_items)
    per_html_kb = fv_max_kb + body_total_kb
    per_html_b64_kb = int(per_html_kb * BASE64_OVERHEAD)

    # 警告
    warnings = []
    over_budget_items = []

    if per_html_b64_kb > html_max_mb * 1024:
        warnings.append(f"❌ 1HTML当たり推定 {per_html_b64_kb}KB > 上限 {int(html_max_mb*1024)}KB")
    elif per_html_b64_kb > html_max_mb * 1024 * warn_thresh:
        warnings.append(f"⚠️  1HTML当たり推定 {per_html_b64_kb}KB > 警告閾値 {int(html_max_mb*1024*warn_thresh)}KB")

    # 個別画像の予算超過
    for i in items:
        if not i["ok"]:
            over_budget_items.append(i)

    # 降格提案
    degrade_order = presets.get("degrade_order", [])
    degrade_suggestions = []
    if per_html_b64_kb > html_max_mb * 1024 * hard_limit:
        excess_kb = per_html_b64_kb - int(html_max_mb * 1024)
        # decoration / icon / main を順番に降格すれば消える容量を見積もる
        for preset_to_degrade in degrade_order:
            candidates = [i for i in items if i["preset"] == preset_to_degrade]
            saving = sum(max(0, i["new_kb"] - 30) for i in candidates)  # 30KB目安まで落とせる
            if saving > 0:
                degrade_suggestions.append({
                    "from_preset": preset_to_degrade,
                    "candidate_count": len(candidates),
                    "estimated_saving_kb": saving,
                })
                excess_kb -= saving
                if excess_kb <= 0:
                    break

    audit = {
        "summary": {
            "html_patterns": args.html_patterns,
            "fv_max_kb": fv_max_kb,
            "body_total_kb": body_total_kb,
            "per_html_compressed_kb": per_html_kb,
            "per_html_after_base64_kb": per_html_b64_kb,
            "html_budget_mb": html_max_mb,
            "budget_used_pct": round(per_html_b64_kb / (html_max_mb * 1024) * 100, 1),
        },
        "warnings": warnings,
        "over_budget_items": over_budget_items,
        "degrade_suggestions": degrade_suggestions,
    }

    print(f"=== HTML容量監査 ===")
    print(f"  FV最大: {fv_max_kb}KB / 本論合計: {body_total_kb}KB")
    print(f"  1HTML圧縮後: {per_html_kb}KB → BASE64展開後: {per_html_b64_kb}KB")
    print(f"  予算: {int(html_max_mb*1024)}KB / 使用率 {audit['summary']['budget_used_pct']}%")
    print()
    if warnings:
        print(f"=== ⚠️ 警告 ({len(warnings)}件) ===")
        for w in warnings:
            print(f"  {w}")
        print()
    if over_budget_items:
        print(f"=== 個別予算超過 ({len(over_budget_items)}件) ===")
        for i in over_budget_items[:5]:
            print(f"  {i['image_id']}: {i['preset']} {i['new_kb']}KB > 目標{i['target_kb']}KB×1.3")
        if len(over_budget_items) > 5:
            print(f"  ... 他 {len(over_budget_items)-5}件")
        print()
    if degrade_suggestions:
        print(f"=== 降格提案 ===")
        for d in degrade_suggestions:
            print(f"  {d['from_preset']} (×{d['candidate_count']}枚) を1段下げると約 {d['estimated_saving_kb']}KB 削減")
        print()
    if not warnings and not over_budget_items:
        print("✅ 予算内・全画像OK")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(audit, f, ensure_ascii=False, indent=2)
        print(f"\nAudit: {args.out}")


if __name__ == "__main__":
    main()
