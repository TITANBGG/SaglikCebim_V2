# paper_saglikcebim/contamination_check.py
# -----------------------------------------------------------------------------
# OTOMATIK KONTAMINASYON KONTROLU (DEGISMEZ KURAL 1)
# "Hicbir degerlendirme senaryosu few-shot ornegi, sistem promptu veya fine-tune
#  verisi icinde bulunamaz."
#
# Bu arac PROJEYI DEGISTIRMEZ; yalnizca OKUR. Degerlendirme-seti metinlerinin
# (golden senaryolar + test_cases.json) prompt-yuzeyinde (canli prompt kuruculari
# + FEW_SHOT_EXAMPLES) gecip gecmedigini denetler. Gecerse HATA verir (exit 1).
#
# Iki tur kontaminasyon:
#   AKTIF : eval metni CANLI prompt kurucu dosyalarinda geciyor (gercek sizinti).
#   LATENT: eval senaryosu FEW_SHOT_EXAMPLES icinde (prompt icin TASARLANMIS mayin);
#           bu degisken su an olu kod olsa bile Kural 1'i ihlal eder.
#
# Kullanim:
#   python paper_saglikcebim/contamination_check.py
#   python paper_saglikcebim/contamination_check.py --backend <yol>
# Cikti: konsol + paper_saglikcebim/results/contamination_report.json ; exit!=0 = kontaminasyon
# -----------------------------------------------------------------------------
import argparse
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
REPO = os.path.abspath(os.path.join(HERE, ".."))
DEFAULT_BACKEND = os.path.join(REPO, "backend")

# Canli prompt-kurucu dosyalar (golden_scenarios.py HARIC — eval kaynagidir).
PROMPT_BUILDER_FILES = [
    "app/services/clinical/roadmap_generator.py",
    "app/services/clinical/streaming_roadmap.py",
    "app/services/clinical/async_context_builder.py",
    "app/services/clinical/context_builder.py",
    "app/services/clinical/clinical_key_agent.py",
    "app/services/clinical/clinical_roadmap_engine.py",
    "app/services/clinical/pharmacology_agent.py",
    "app/services/clinical/safety_validator.py",
]

MIN_LEN = 25  # bu uzunlugun altindaki metinler ayirici degil, atlanir


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def load_golden(backend: str):
    path = os.path.join(backend, "app", "services", "clinical", "golden_scenarios.py")
    spec = importlib.util.spec_from_file_location("golden_scenarios", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # dependency-free dosya; yan etki yok
    return (getattr(mod, "GOLDEN_SCENARIOS", []), getattr(mod, "FEW_SHOT_EXAMPLES", []), path)


def eval_texts_from_golden(scenarios):
    """Her golden senaryodan AYIRT EDICI metinler (id -> [metin...]).
    user_message her zaman ayirici. input_context degerlerinden yalnizca TEK senaryoda
    gecenler alinir; >=2 senaryoda ayni gecen degerler (ör. 'Kayitli radyoloji goruntusu yok.')
    uygulama boilerplate'idir -> otomatik elenir (yanlis pozitif onlenir)."""
    # input_context degerlerinin senaryo-frekansi
    ctx_freq = {}
    for s in scenarios:
        for v in (s.get("input_context") or {}).values():
            if isinstance(v, str) and len(_norm(v)) >= MIN_LEN:
                ctx_freq[_norm(v)] = ctx_freq.get(_norm(v), 0) + 1
    out = {}
    for s in scenarios:
        texts = []
        if s.get("user_message") and len(_norm(s["user_message"])) >= MIN_LEN:
            texts.append(s["user_message"])
        for v in (s.get("input_context") or {}).values():
            if isinstance(v, str) and len(_norm(v)) >= MIN_LEN and ctx_freq.get(_norm(v), 0) == 1:
                texts.append(v)  # yalnizca ozgun (boilerplate degil)
        out[s.get("id", "?")] = texts
    return out


def load_test_cases(backend):
    path = os.path.join(backend, "tests", "test_cases.json")
    if not os.path.exists(path):
        return {}, path
    data = json.load(open(path, encoding="utf-8"))
    out = {}
    for c in data:
        t = c.get("input", "")
        if len(_norm(t)) >= MIN_LEN:
            out[c.get("id", "?")] = [t]
    return out, path


def read_prompt_surface(backend):
    """Canli prompt-kurucu dosyalarin metni (dosya -> icerik)."""
    surface = {}
    for rel in PROMPT_BUILDER_FILES:
        p = os.path.join(backend, rel.replace("/", os.sep))
        if os.path.exists(p):
            surface[rel] = _norm(open(p, encoding="utf-8").read())
    return surface


def few_shot_import_status(backend):
    """FEW_SHOT_EXAMPLES app/ icinde import/kullanim var mi? (olu kod mu)"""
    app_dir = os.path.join(backend, "app")
    uses = []
    for root, _, files in os.walk(app_dir):
        for f in files:
            if f.endswith(".py") and f != "golden_scenarios.py":
                fp = os.path.join(root, f)
                try:
                    txt = open(fp, encoding="utf-8").read()
                except Exception:
                    continue
                if "FEW_SHOT_EXAMPLES" in txt:
                    uses.append(os.path.relpath(fp, backend))
    return uses


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default=DEFAULT_BACKEND)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "contamination_report.json"))
    args = ap.parse_args()
    backend = args.backend

    scenarios, few_shot, golden_path = load_golden(backend)
    golden_eval = eval_texts_from_golden(scenarios)
    tc_eval, tc_path = load_test_cases(backend)
    surface = read_prompt_surface(backend)
    fs_uses = few_shot_import_status(backend)

    report = {"backend": backend, "active": [], "latent": [], "few_shot_import_status": fs_uses,
              "n_golden": len(scenarios), "n_test_cases": len(tc_eval), "n_few_shot": len(few_shot)}

    # ---- AKTIF: eval metni canli prompt kuruculardaki ----
    all_eval = {**{f"golden:{k}": v for k, v in golden_eval.items()},
                **{f"testcase:{k}": v for k, v in tc_eval.items()}}
    for eid, texts in all_eval.items():
        for t in texts:
            nt = _norm(t)
            for fname, ftxt in surface.items():
                if nt and nt in ftxt:
                    report["active"].append({"eval_id": eid, "prompt_file": fname, "text": t[:100]})

    # ---- LATENT: eval senaryosu FEW_SHOT_EXAMPLES icinde ----
    golden_ids = {s.get("id") for s in scenarios}
    fs_blob = _norm(json.dumps(few_shot, ensure_ascii=False, default=str))
    for fx in few_shot:
        sid = fx.get("scenario_id")
        if sid in golden_ids:
            report["latent"].append({"scenario_id": sid, "reason": "FEW_SHOT_EXAMPLES icinde bir eval senaryosu"})
    # metin-duzeyi de kontrol et (scenario_id olmasa bile)
    for eid, texts in golden_eval.items():
        for t in texts:
            nt = _norm(t)
            if nt and nt in fs_blob and not any(l["scenario_id"] == eid for l in report["latent"]):
                report["latent"].append({"scenario_id": eid, "reason": "FEW_SHOT metniyle ortusuyor"})

    # ---- RAPOR ----
    print("=" * 74)
    print("KONTAMINASYON KONTROLU (Kural 1: eval senaryosu prompt/few-shot'ta olamaz)")
    print("=" * 74)
    print(f"Golden senaryo: {len(scenarios)} | test_cases: {len(tc_eval)} | few-shot: {len(few_shot)}")
    print(f"FEW_SHOT_EXAMPLES app icinde kullanim: {fs_uses or 'YOK (olu kod)'}")
    print()
    if report["active"]:
        print(f"❌ AKTIF KONTAMINASYON ({len(report['active'])}): eval metni CANLI prompt'ta!")
        for a in report["active"]:
            print(f"   - {a['eval_id']} -> {a['prompt_file']}")
    else:
        print("✅ Aktif kontaminasyon yok (canli prompt kuruculari temiz).")
    print()
    if report["latent"]:
        print(f"❌ LATENT KONTAMINASYON ({len(report['latent'])}): eval senaryosu FEW_SHOT_EXAMPLES icinde!")
        for l in report["latent"]:
            print(f"   - {l['scenario_id']}: {l['reason']}")
        print("   (FEW_SHOT su an olu kod olsa bile Kural 1'i ihlal eder — ayiklanmali.)")
    else:
        print("✅ Latent kontaminasyon yok (FEW_SHOT eval senaryosu icermiyor).")

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump(report, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\nJSON: {args.out}")

    contaminated = bool(report["active"] or report["latent"])
    if contaminated:
        print("\nSONUC: KONTAMINASYON VAR -> exit 1")
        sys.exit(1)
    print("\nSONUC: temiz -> exit 0")


if __name__ == "__main__":
    main()
