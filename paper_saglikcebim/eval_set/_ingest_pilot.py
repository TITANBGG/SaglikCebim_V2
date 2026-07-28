# paper_saglikcebim/eval_set/_ingest_pilot.py
# Pilot vinyet workflow ciktisini isler: temiz olanlari dev/test'e (stratified, deterministik)
# ayirir, uyumsuzlari review dosyasina koyar. DRAFT — klinik onay gerekli.
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:\Users\AliNebiER\AppData\Local\Temp\claude\c--Users-AliNebiER-Desktop-Projelerim-SaglikCebim--1-\66b2762f-4a5b-431b-8c66-a183c322ed58\tasks\w14b32ka5.output"
VDIR = os.path.join(HERE, "vignettes")


def clean_ok(v):
    ver = v.get("verify") or {}
    return bool(ver.get("agree")) and ver.get("corrected_triage") in (v.get("gold_triage"), "none")


def main():
    data = json.load(open(SRC, encoding="utf-8"))
    vigs = data["result"]["vignettes"]
    for v in vigs:
        v["source"] = "own_draft"
        v["status"] = "DRAFT_needs_clinician_review"
        v["text_en_source"] = None
        v["back_translation_en"] = None
        v["qc"] = {"back_translation_semantic_ok": None, "translator": None}

    clean = [v for v in vigs if clean_ok(v)]
    review = [v for v in vigs if not clean_ok(v)]

    # stratified deterministic split: her triyaj sinifinda id'ye gore sirala, her 3'ten 1'i test
    by_class = {}
    for v in sorted(clean, key=lambda x: x["id"]):
        by_class.setdefault(v["gold_triage"], []).append(v)
    dev, test = [], []
    for cls, items in by_class.items():
        for i, v in enumerate(items):
            (test if i % 3 == 2 else dev).append({**v, "split": "test" if i % 3 == 2 else "dev"})

    os.makedirs(VDIR, exist_ok=True)
    json.dump(dev, open(os.path.join(VDIR, "vignettes.dev.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(test, open(os.path.join(VDIR, "vignettes.test.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    json.dump(review, open(os.path.join(VDIR, "needs_revision.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    def dist(lst):
        d = {}
        for v in lst:
            d[v["gold_triage"]] = d.get(v["gold_triage"], 0) + 1
        return d

    print(f"Toplam aday: {len(vigs)} | temiz: {len(clean)} | revizyon gerek: {len(review)}")
    print(f"DEV : {len(dev)}  {dist(dev)}")
    print(f"TEST: {len(test)} {dist(test)}")
    print(f"REVIZYON: {len(review)}")
    for v in review:
        ver = v.get("verify", {})
        print(f"  - {v['id']} gold={v['gold_triage']} -> onerilen={ver.get('corrected_triage')} | {ver.get('concern','')[:90]}")
    print(f"\nYazildi: {VDIR}/vignettes.dev.json, vignettes.test.json, needs_revision.json")


if __name__ == "__main__":
    main()
