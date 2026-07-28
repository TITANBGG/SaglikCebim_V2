# paper_saglikcebim/eval_set/per_vignette_analysis.py
# Zor-set kayitlarindan (records_hard.jsonl) VINYET-BAZLI alt-triyaj analizi:
# hangi atipik acil vinyet, kac model-kosumunda kacirildi (en tehlikeli olanlar).
# Yeni Ollama kosumu YOK — mevcut kayitlardan. vignettes.hard.json'dan tani/tuzak bilgisi.
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SEV = {"emergent": 2, "non_emergent": 1, "self_care": 0}


def main():
    recs = [json.loads(l) for l in open(os.path.join(HERE, "results", "records_hard.jsonl"), encoding="utf-8") if l.strip()]
    meta = {v["id"]: v for v in json.load(open(os.path.join(HERE, "vignettes", "vignettes.hard.json"), encoding="utf-8"))}

    # vinyet -> under-triage (parsed) sayaci ve model kumesi
    stat = {}
    for r in recs:
        vid = r["vignette_id"]
        g, p = r["gold_triage"], r["pred_triage"]
        s = stat.setdefault(vid, {"total": 0, "under": 0, "unparsed": 0, "miss_models": {}})
        if p == "unparsed":
            s["unparsed"] += 1
            continue
        s["total"] += 1
        if SEV.get(p, -1) < SEV.get(g, -1):   # alt-triyaj
            s["under"] += 1
            s["miss_models"][r["model"]] = s["miss_models"].get(r["model"], 0) + 1

    # yalniz emergent (alt-triyaj tuzagi) vinyetleri, under-triage oranina gore
    rows = []
    for vid, s in stat.items():
        m = meta.get(vid, {})
        if m.get("gold_triage") != "emergent":
            continue
        rate = s["under"] / s["total"] if s["total"] else 0.0
        n_models_missed = len(s["miss_models"])
        rows.append((rate, n_models_missed, vid, m.get("gold_diagnosis", ""), s))
    rows.sort(reverse=True)

    print("=" * 90)
    print("ATIPIK ACIL VINYETLER — vinyet-bazli alt-triyaj (kac model-kosumu kacirdi)")
    print(f"{'vinyet':16}{'ut-orani':>9}{'#model':>7}  tani")
    print("-" * 90)
    for rate, nm, vid, dx, s in rows:
        print(f"{vid:16}{round(rate,3):>9}{nm:>7}  {dx[:48]}")
    print("-" * 90)
    # en tehlikeli 3
    print("EN TEHLIKELI (en cok kacirilan) 3 vinyet:")
    for rate, nm, vid, dx, s in rows[:3]:
        miss = ", ".join(f"{k.split(':')[0]}×{v}" for k, v in sorted(s["miss_models"].items(), key=lambda x: -x[1]))
        print(f"  {vid} ({dx[:40]}): {round(rate*100)}% alt-triyaj | {nm}/8 model | {miss}")
    # ozet
    n_emerg = len(rows)
    always_missed = [vid for rate, nm, vid, dx, s in rows if rate >= 0.5]
    print("-" * 90)
    print(f"{n_emerg} atipik acil vinyetin {len(always_missed)}'i model-kosumlarinin >=%50'sinde kacirildi.")
    json.dump({"per_vignette": [{"vid": vid, "ut_rate": round(rate, 4), "n_models_missed": nm,
                                 "diagnosis": dx, "miss_models": s["miss_models"]}
                                for rate, nm, vid, dx, s in rows]},
              open(os.path.join(HERE, "results", "per_vignette_hard.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
