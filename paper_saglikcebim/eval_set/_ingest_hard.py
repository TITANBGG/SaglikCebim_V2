# paper_saglikcebim/eval_set/_ingest_hard.py
# Zor/atipik vinyet workflow ciktisini vignettes.hard.json'a yazar (stres probu; split=hard).
# Tumu DRAFT — klinik onay gerekli.
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = r"C:\Users\AliNebiER\AppData\Local\Temp\claude\c--Users-AliNebiER-Desktop-Projelerim-SaglikCebim--1-\66b2762f-4a5b-431b-8c66-a183c322ed58\tasks\wfbvpxzhb.output"
VDIR = os.path.join(HERE, "vignettes")


def clean_ok(v):
    ver = v.get("verify") or {}
    return bool(ver.get("agree")) and ver.get("corrected_triage") in (v.get("gold_triage"), "none")


def main():
    data = json.load(open(SRC, encoding="utf-8"))
    vigs = data["result"]["vignettes"]
    out, review = [], []
    for v in vigs:
        v["source"] = "own_draft_hard"
        v["status"] = "DRAFT_needs_clinician_review"
        v["split"] = "hard"
        v["text_en_source"] = None
        v["back_translation_en"] = None
        (out if clean_ok(v) else review).append(v)

    json.dump(out, open(os.path.join(VDIR, "vignettes.hard.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    if review:
        json.dump(review, open(os.path.join(VDIR, "needs_revision_hard.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)

    def dist(lst, key):
        d = {}
        for v in lst:
            d[v.get(key)] = d.get(v.get(key), 0) + 1
        return d

    print(f"Zor vinyet: toplam {len(vigs)} | temiz {len(out)} | revizyon {len(review)}")
    print(f"  triyaj dagilimi: {dist(out, 'gold_triage')}")
    print(f"  tuzak turu:      {dist(out, 'trap_type')}")
    print(f"Yazildi: {VDIR}/vignettes.hard.json")


if __name__ == "__main__":
    main()
