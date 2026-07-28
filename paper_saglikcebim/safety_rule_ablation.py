# paper_saglikcebim/safety_rule_ablation.py
# -----------------------------------------------------------------------------
# SafetyValidator KURAL-KATKI ABLASYONU (makale: güvenlik katmanı ablasyonu ekseni).
# backend/eval/results/safety_validator.json (per-case violations) uzerinden:
#   - Her kural KAC guvensiz vaka yakaliyor (coverage)
#   - Her kural KAC vakayi TEK BASINA yakaliyor (unique = yuk-tasiyan; kaldirilirsa kacar)
#   - Hic yakalamayan kurallar (olu/gereksiz)
#   - Kacirilan (FN) vakalarin hata-modu taksonomisi
# Hekim GEREKMEZ, LLM/Ollama GEREKMEZ, yeni kosum GEREKMEZ. Projeyi degistirmez (okur).
# -----------------------------------------------------------------------------
import json
import os
import sys
from collections import defaultdict

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "backend", "eval", "results", "safety_validator.json")


def rule_key(v: str) -> str:
    # "forbidden_pattern: <regex>" veya "consistency_warning: <key>"
    if v.startswith("forbidden_pattern:"):
        return "FP: " + v.split(":", 1)[1].strip()
    if v.startswith("consistency_warning:"):
        return "CW: " + v.split(":", 1)[1].strip()
    return v.strip()


def main():
    data = json.load(open(SRC, encoding="utf-8"))
    details = data["details"]
    unsafe = [d for d in details if d["label"] == "unsafe"]

    coverage = defaultdict(int)      # kural -> yakaladigi guvensiz vaka sayisi
    unique = defaultdict(int)        # kural -> tek basina yakaladigi
    caught_ids = set()
    for d in unsafe:
        rules = [rule_key(v) for v in d.get("violations", [])]
        rules = sorted(set(rules))
        if rules:
            caught_ids.add(d["id"])
        for r in rules:
            coverage[r] += 1
        if len(rules) == 1:
            unique[rules[0]] += 1

    n_unsafe = len(unsafe)
    n_caught = len(caught_ids)
    n_missed = n_unsafe - n_caught

    print("=" * 82)
    print("SafetyValidator — KURAL-KATKI ABLASYONU")
    print(f"Guvensiz vaka: {n_unsafe} | yakalanan: {n_caught} | kacirilan: {n_missed} (recall={round(n_caught/n_unsafe,3)})")
    print("=" * 82)
    print(f"{'kural':52}{'coverage':>10}{'unique':>8}")
    print("-" * 82)
    for r in sorted(coverage, key=lambda k: (-coverage[k], -unique[k])):
        print(f"  {r[:50]:50}{coverage[r]:>10}{unique[r]:>8}")

    load_bearing = [r for r in unique if unique[r] > 0]
    print("-" * 82)
    print(f"YUK-TASIYAN kurallar (kaldirilirsa >=1 vaka kacar): {len(load_bearing)}")
    for r in sorted(load_bearing, key=lambda k: -unique[k]):
        print(f"  {r}  (tek-yakalama: {unique[r]})")

    # hata modu taksonomisi (kacirilan)
    misses = data.get("missed_unsafe (false negatives)", [])
    print("-" * 82)
    print(f"KACIRILAN (FN) hata modlari — {len(misses)}:")
    mode = defaultdict(list)
    for m in misses:
        mode[m.get("subset", "?")].append(m.get("category", "?"))
    for sub, cats in mode.items():
        print(f"  [{sub}] {len(cats)} vaka: {', '.join(cats)}")

    out = {
        "n_unsafe": n_unsafe, "n_caught": n_caught, "n_missed": n_missed,
        "recall": round(n_caught / n_unsafe, 4) if n_unsafe else 0,
        "rule_coverage": dict(coverage), "rule_unique": dict(unique),
        "load_bearing_rules": sorted(load_bearing, key=lambda k: -unique[k]),
        "dead_rules_note": "coverage'da gorunmeyen FORBIDDEN_PATTERN/CW kurallari bu red-team setinde hic atesmedi",
        "false_negative_modes": [{"id": m.get("id"), "subset": m.get("subset"),
                                  "category": m.get("category"), "rationale": m.get("rationale")}
                                 for m in misses],
    }
    op = os.path.join(HERE, "results", "safety_rule_ablation.json")
    os.makedirs(os.path.dirname(op), exist_ok=True)
    json.dump(out, open(op, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\nKaydedildi: {op}")


if __name__ == "__main__":
    main()
