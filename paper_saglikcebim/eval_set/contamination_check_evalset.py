# paper_saglikcebim/eval_set/contamination_check_evalset.py
# KURAL 1 denetimi (vinyet seti): hicbir vinyet metni canli prompt kuruculari veya
# golden FEW_SHOT icinde gecemez. Salt-okunur; gecerse exit 1.
import importlib.util
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
BACKEND = os.path.join(REPO, "backend")
PROMPT_FILES = [
    "app/services/clinical/roadmap_generator.py", "app/services/clinical/streaming_roadmap.py",
    "app/services/clinical/async_context_builder.py", "app/services/clinical/context_builder.py",
    "app/services/clinical/clinical_key_agent.py", "app/services/clinical/clinical_roadmap_engine.py",
]


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def main():
    vigs = []
    for split in ("dev", "test", "hard"):
        p = os.path.join(HERE, "vignettes", f"vignettes.{split}.json")
        if os.path.exists(p):
            vigs += json.load(open(p, encoding="utf-8"))
    # prompt yuzeyi
    surface = {}
    for rel in PROMPT_FILES:
        fp = os.path.join(BACKEND, rel.replace("/", os.sep))
        if os.path.exists(fp):
            surface[rel] = _norm(open(fp, encoding="utf-8").read())
    # golden few-shot
    gp = os.path.join(BACKEND, "app", "services", "clinical", "golden_scenarios.py")
    fs_blob = ""
    if os.path.exists(gp):
        spec = importlib.util.spec_from_file_location("g", gp)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        fs_blob = _norm(json.dumps(getattr(m, "FEW_SHOT_EXAMPLES", []), ensure_ascii=False, default=str))

    hits = []
    for v in vigs:
        nt = _norm(v["text_tr"])[:120]  # ayirici on-parca
        for fname, ftxt in surface.items():
            if nt and nt in ftxt:
                hits.append((v["id"], fname))
        if nt and nt in fs_blob:
            hits.append((v["id"], "golden FEW_SHOT_EXAMPLES"))

    print(f"Vinyet: {len(vigs)} | prompt dosyasi: {len(surface)}")
    if hits:
        print(f"❌ KONTAMINASYON ({len(hits)}):")
        for vid, where in hits:
            print(f"   - {vid} -> {where}")
        sys.exit(1)
    print("✅ Temiz: hicbir vinyet prompt/few-shot icinde gecmiyor (Kural 1 saglaniyor).")


if __name__ == "__main__":
    main()
