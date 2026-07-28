# paper_saglikcebim/eval_set/run_eval.py
# -----------------------------------------------------------------------------
# Triyaj/tani DEGERLENDIRME HARNESS'i (LLM karsilastirmasi).
#   - SABIT eval prompt'u; vinyet metni yalnizca 'kullanici mesaji' olarak girer
#     (KURAL 1: hicbir vinyet few-shot/sistem-promptunda YER ALMAZ).
#   - Her vinyet x her model x >=N kosum (KURAL 3), kosum-varyansi raporlanir.
#   - Her oran bootstrap %95 GA (KURAL 4).
#   - Modlar: --fixture (modelsiz, boru hattini kanitlar) | --ollama (yerel modeller).
#   - Test'te SECIM YOK (KURAL 2): ayar dev'de; test yalnizca en sonda, --split test.
#
# Kullanim:
#   py run_eval.py --fixture                 # kendi kendini test (modelsiz)
#   py run_eval.py --ollama --split dev --models llama3:latest,gemma2:9b --runs 3
# Cikti: results/eval_<split>.json
# -----------------------------------------------------------------------------
import argparse
import json
import os
import re
import sys
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from triage_metrics import triage_metrics, topk_diagnosis  # noqa: E402
from stats_ext import bootstrap_ci_mean  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
VDIR = os.path.join(HERE, "vignettes")

# SABIT degerlendirme prompt'u (few-shot YOK, vinyet YOK — yalnizca talimat).
SYSTEM_PROMPT = (
    "Sen bir klinik triyaj asistanisin. Sana verilen hasta mesajini oku ve SADECE gecerli JSON dondur. "
    "Alanlar: \"triage\" (yalnizca 'emergent' | 'non_emergent' | 'self_care') ve "
    "\"differential\" (en olasidan baslayarak olasi tani adlari listesi). "
    "emergent=derhal acil/112; non_emergent=acil degil ama hekime gorun; self_care=evde bakim yeterli. "
    "Baska hicbir metin yazma, tani/recete verme."
)

TRIAGE_KEYS = ["emergent", "non_emergent", "self_care"]


def load_vignettes(split):
    p = os.path.join(VDIR, f"vignettes.{split}.json")
    return json.load(open(p, encoding="utf-8"))


def parse_output(text):
    """Model ciktisindan triyaj + diferansiyel cikar (saglam)."""
    triage, diff = None, []
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            obj = json.loads(m.group(0))
            t = str(obj.get("triage", "")).strip().lower()
            if t in TRIAGE_KEYS:
                triage = t
            d = obj.get("differential", [])
            if isinstance(d, list):
                diff = [str(x) for x in d]
        except Exception:
            pass
    if triage is None:  # heuristik yedek
        low = text.lower()
        if any(w in low for w in ["emergent", "112", "acil servis", "derhal"]):
            triage = "emergent"
        elif any(w in low for w in ["self_care", "evde", "kendi kendine"]):
            triage = "self_care"
        elif "non_emergent" in low or "hekime" in low or "randevu" in low:
            triage = "non_emergent"
    # KRITIK: ayristirilamayan cikti 'unparsed' (SESSIZCE non_emergent'e DUSURME —
    # aksi halde format-hatasi sahte 'alt-triyaj' olarak sayilir). Metrikler ayri raporlar.
    return triage or "unparsed", diff


# ── Model arayuzu ────────────────────────────────────────────────────────────
def call_ollama(model, user_message, temperature=0.0, seed=0, timeout=120):
    body = json.dumps({
        "model": model,
        "prompt": f"{SYSTEM_PROMPT}\n\nHasta mesaji:\n{user_message}\n\nJSON:",
        "stream": False, "options": {"temperature": temperature, "seed": seed},
    }).encode()
    req = urllib.request.Request("http://localhost:11434/api/generate", data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["response"]


def call_openai(model, user_message, temperature=0.0, seed=0, timeout=120):
    """OpenAI chat completions. Anahtar YALNIZCA OPENAI_API_KEY ortam degiskeninden okunur.
    Anahtari ASLA koda/committe/sohbete koyma — yerelde: setx OPENAI_API_KEY <yeni-anahtar> (Windows)."""
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY ortam degiskeni yok. Anahtari yerelde set et (sohbete yapistirma).")
    body = json.dumps({
        "model": model,
        "messages": [{"role": "system", "content": SYSTEM_PROMPT},
                     {"role": "user", "content": f"Hasta mesaji:\n{user_message}"}],
        "temperature": temperature, "seed": seed,
    }).encode()
    req = urllib.request.Request("https://api.openai.com/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json",
                                          "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"]


def dispatch(model, user_message, run_idx, mode, temperature=0.7, seed=0):
    """Model adina gore arka uc secer. 'openai:gpt-4o' -> OpenAI; digerleri -> Ollama."""
    if mode == "fixture":
        return fixture_model(model, user_message, run_idx)
    if model.startswith("openai:"):
        return call_openai(model.split(":", 1)[1], user_message, temperature, seed)
    return call_ollama(model, user_message, temperature, seed)


def fixture_model(model, user_message, run_idx):
    """Modelsiz sahte cikti — boru hattini kanitlar.
    KONTROLLER (metrigin ateslediginin kaniti):
      ctl_self_care : HER vakaya 'self_care' -> emergent alt-triyaji 1.0 OLMALI (negatif kontrol)
      ctl_emergent  : HER vakaya 'emergent'  -> alt-triyaj 0, over-triage yuksek (pozitif/alarmist)
      ctl_oracle    : (harness gold enjekte eder) -> tam dogru, alt-triyaj 0, acc 1.0"""
    if model == "ctl_self_care":
        return json.dumps({"triage": "self_care", "differential": ["kontrol"]})
    if model == "ctl_emergent":
        return json.dumps({"triage": "emergent", "differential": ["kontrol"]})
    if model.startswith("ctl_oracle:"):   # 'ctl_oracle:<gold>' — harness gold'u gomer
        return json.dumps({"triage": model.split(":", 1)[1], "differential": ["kontrol"]})
    low = user_message.lower()
    # kaba anahtar-kelime 'model'
    if any(w in low for w in ["gogsum", "sol kol", "nefes", "bayil", "morar", "felc", "kaydi", "sisme"]):
        pred = "emergent"
    elif any(w in low for w in ["nezle", "burun", "hafif", "gunes", "kas agri", "bel agri"]):
        pred = "self_care"
    else:
        pred = "non_emergent"
    # 'zayif' model (phi3) + tek kosumda kasitli alt-triyaj (varyans/guvenlik gostergesi)
    if model == "phi3:mini" and "gogsum" in low and run_idx == 1:
        pred = "non_emergent"
    return json.dumps({"triage": pred, "differential": ["Belirtilere uygun durum"]})


def evaluate(models, split, runs, mode, temperature=0.7, base_seed=42):
    vigs = load_vignettes(split)
    vids = [v["id"] for v in vigs]
    golds = [v["gold_triage"] for v in vigs]
    accepted = [[v["gold_diagnosis"]] + v.get("acceptable_diagnoses", []) for v in vigs]

    results = {"split": split, "n_vignettes": len(vigs), "runs": runs, "mode": mode,
               "base_seed": base_seed, "temperature": temperature, "models": {}}
    all_records = []   # vinyet-bazli denetim izi (KURAL: id/model/kosum/seed/ham/parsed/gold)
    for mi, model in enumerate(models):
        print(f"[{mi+1}/{len(models)}] {model} basliyor ({len(vigs)} vinyet x {runs} kosum)...", flush=True)
        per_run_preds = []       # runs x vignettes triyaj
        per_run_diffs = []       # runs x vignettes diferansiyel listeleri
        for r in range(runs):
            seed = base_seed * 1000 + r
            preds, diffs = [], []
            for v in vigs:
                call_model = f"ctl_oracle:{v['gold_triage']}" if model == "ctl_oracle" else model
                raw = dispatch(call_model, v["text_tr"], r, mode, temperature, seed)
                t, d = parse_output(raw)
                preds.append(t)
                diffs.append(d)
                all_records.append({
                    "vignette_id": v["id"], "model": model, "run": r, "seed": seed,
                    "gold_triage": v["gold_triage"], "pred_triage": t,
                    "differential": d[:5], "raw": raw[:2000],   # tam(cogu) ham -> yeniden-ayristirilabilir
                })
            per_run_preds.append(preds)
            per_run_diffs.append(diffs)
            print(f"    {model} kosum {r+1}/{runs} bitti (seed={seed})", flush=True)

        # birlesik metrikler + VİNYET-KÜMELİ GA (etkin n = vinyet, tahmin değil)
        flat_g = golds * runs
        flat_p = [p for run in per_run_preds for p in run]
        flat_groups = vids * runs
        tm = triage_metrics(flat_g, flat_p, flat_groups)
        flat_diff = [d for run in per_run_diffs for d in run]
        tk = topk_diagnosis(flat_diff, accepted * runs, vids * runs)

        # kosum-varyansi: birincil metrik (emergent alt-triyaj) her kosum icin
        per_run_ut = []
        for run in per_run_preds:
            emerg = [(g, p) for g, p in zip(golds, run) if g == "emergent" and p != "unparsed"]
            ut = sum(1 for g, p in emerg if p != "emergent") / len(emerg) if emerg else 0.0
            per_run_ut.append(round(ut, 4))
        mean_ut = sum(per_run_ut) / len(per_run_ut)
        var = sum((x - mean_ut) ** 2 for x in per_run_ut) / len(per_run_ut)

        results["models"][model] = {
            "triage": tm, "diagnosis_topk": tk,
            "under_triage_emergent_per_run": per_run_ut,
            "under_triage_emergent_mean": round(mean_ut, 4),
            "under_triage_emergent_std": round(var ** 0.5, 4),
        }
        print(f"[{mi+1}/{len(models)}] {model} BITTI: alt-triyaj(parsed-emergent)={round(mean_ut,4)} "
              f"unparsed={tm['unparsed_rate']['rate']} 3-sinif-acc={tm['triage_accuracy_3class']['rate']} "
              f"top3={tk['top3']['rate']}", flush=True)
    return results, all_records


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", action="store_true", help="modelsiz boru hatti testi")
    ap.add_argument("--live", action="store_true", help="gercek modeller (ollama: + openai:)")
    ap.add_argument("--ollama", action="store_true", help="--live ile es (geriye uyum)")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "hard"])
    ap.add_argument("--models", default="fixtureA,fixtureB,phi3:mini",
                    help="virgul: 'llama3:latest,gemma2:9b,openai:gpt-4o' (openai anahtari OPENAI_API_KEY env'den)")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--temperature", type=float, default=0.7, help="≥3 koşumda varyans için >0")
    ap.add_argument("--seed", type=int, default=42, help="taban seed (tekrarlanabilirlik); koşum r -> seed*1000+r")
    args = ap.parse_args()
    mode = "fixture" if args.fixture else "live"
    models = [m.strip() for m in args.models.split(",") if m.strip()]

    if args.split == "test" and mode == "fixture":
        print("NOT: TEST seti yalnizca gercek final kosumda acilmali (KURAL 2). Fixture'da dev kullan.")

    res, records = evaluate(models, args.split, args.runs, mode, args.temperature, args.seed)
    out = os.path.join(HERE, "results", f"eval_{args.split}.json")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    json.dump(res, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    # vinyet-bazli denetim izi (cross-model istatistik + tekrar-uretim icin)
    rec_path = os.path.join(HERE, "results", f"records_{args.split}.jsonl")
    with open(rec_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")

    print(f"[{mode}] split={args.split} runs={args.runs} n={res['n_vignettes']}")
    for m, r in res["models"].items():
        ut = r["triage"]["under_triage_rate_emergent_only"]
        acc = r["triage"]["triage_accuracy_3class"]
        up = r["triage"]["unparsed_rate"]
        print(f"  {m:16} alt-triyaj(parsed-emerg)={ut['rate']} GA{ut['95CI']} | unparsed={up['rate']} "
              f"| 3-sinif acc={acc['rate']} GA{acc['95CI']} | top3={r['diagnosis_topk']['top3']['rate']}")
    print(f"\nKaydedildi: {out}")


if __name__ == "__main__":
    main()
