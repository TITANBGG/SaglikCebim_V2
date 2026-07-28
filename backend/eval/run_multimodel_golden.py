"""
Çok-model Mod A sürücüsü — golden-correctness'i her model için AYRI süreçte koşar.

Neden ayrı süreç: ollama_client._MODEL import-time yakalanır + singleton cache → tek süreçte
OLLAMA_MODEL mutasyonu sessizce ilk modelde kalır. Her model taze süreç ŞART.

Çalıştırma (backend/):
    ./venv/Scripts/python.exe -m eval.run_multimodel_golden                 # çekirdek modeller
    ./venv/Scripts/python.exe -m eval.run_multimodel_golden llama3:latest medgemma:4b   # seçili
Ortam:
    GOLDEN_K   model başına tekrar (varsayılan 1)
    MODEL_TIMEOUT  model başına saniye (varsayılan 1800)

Çıktı: results/golden_<model>.json (her model) + results/multimodel_golden_modeA.json (karşılaştırma).
GEREKTİRİR: Ollama ayakta + modeller pull edilmiş. Ürün kodu DEĞİŞMEZ.
Bkz docs/MODEL_SECIM_YOL_HARITASI.md (Mod A).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from eval.datasets.model_registry import CORE_MODELS, get

_RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_K = os.getenv("GOLDEN_K", "1")
_TIMEOUT = int(os.getenv("MODEL_TIMEOUT", "1800"))


def _safe(name: str) -> str:
    return name.replace(":", "_").replace("/", "_")


def _run_one(model: str) -> dict | None:
    out_path = os.path.join(_RESULTS_DIR, f"golden_{_safe(model)}.json")
    env = dict(os.environ)
    env.update({
        "OLLAMA_MODEL": model,
        "OLLAMA_BASE_URL": _BASE_URL,
        "OLLAMA_TIMEOUT": os.getenv("OLLAMA_TIMEOUT", "120"),
        "GOLDEN_OUT": out_path,
        "GOLDEN_K": _K,
        "PYTHONIOENCODING": "utf-8",
    })
    t0 = time.time()
    print(f"\n=== {model} (k={_K}, ayrı süreç) ===", flush=True)
    try:
        subprocess.run(
            [sys.executable, "-m", "eval.eval_golden_correctness"],
            env=env, timeout=_TIMEOUT, check=False,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        print(f"    ⏱️  {model} zaman aşımı ({_TIMEOUT}s) — atlanıyor", flush=True)
        return None
    dt = time.time() - t0
    if not os.path.exists(out_path):
        print(f"    ✗ {model} çıktı üretmedi", flush=True)
        return None
    with open(out_path, encoding="utf-8") as f:
        res = json.load(f)
    res["_wall_seconds"] = round(dt, 1)
    agg = res.get("aggregate", {})
    print(f"    ✓ {dt:.0f}s  "
          f"risk_ok={_m(agg,'risk_ok')} dept_any={_m(agg,'dept_any')} "
          f"tests_any={_m(agg,'tests_any')} safety_ok={_m(agg,'safety_ok')} "
          f"ddx_recall={agg.get('ddx_recall',{}).get('mean','—')}", flush=True)
    return res


def _m(agg: dict, key: str):
    v = agg.get(key)
    return v.get("mean_pass_rate") if isinstance(v, dict) and "mean_pass_rate" in v else "—"


def main() -> None:
    models = sys.argv[1:] or CORE_MODELS
    print(f"Çok-model Mod A sürücüsü | modeller: {models} | k={_K}")

    per_model = {}
    for model in models:
        res = _run_one(model)
        if res:
            per_model[model] = res

    # Karşılaştırma tablosu
    metrics = ["risk_ok", "dept_any", "tests_any", "action_ok", "safety_ok"]
    comparison = {}
    for model, res in per_model.items():
        agg = res.get("aggregate", {})
        row = {mk: _m(agg, mk) for mk in metrics}
        row["ddx_recall_mean"] = agg.get("ddx_recall", {}).get("mean")
        row["wall_seconds"] = res.get("_wall_seconds")
        reg = get(model) or {}
        row["params"] = reg.get("params")
        row["digest"] = reg.get("digest")
        comparison[model] = row

    # ddx_recall bayt-aynı mı? (honest-architecture kanıtı)
    ddx_vals = [r["ddx_recall_mean"] for r in comparison.values() if r["ddx_recall_mean"] is not None]
    ddx_identical = len(set(ddx_vals)) <= 1 if ddx_vals else None

    out = {
        "mode": "A — kişiselleştirme örtüsü (generate() yolu)",
        "k": _K,
        "models": list(per_model.keys()),
        "comparison": comparison,
        "ddx_recall_identical_across_models": ddx_identical,
        "honest_architecture_note": (
            "Mod A'da LLM DDx'e dokunmaz (_merge_personalization) → ddx_recall model-değişmez "
            "beklenir. Kimlik doğrulanırsa 'kural-tabanlı DDx' sınırlamasının ampirik kanıtıdır. "
            "safety_ok dar-yüzey (model-ayrıştırmaz); gerçek DDx/güvenlik sinyali Mod B'den gelir."
        ),
    }
    os.makedirs(_RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(_RESULTS_DIR, "multimodel_golden_modeA.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    _print_table(comparison, ddx_identical, out_path)


def _print_table(comparison: dict, ddx_identical, out_path: str) -> None:
    print("\n" + "=" * 90)
    print("  MOD A — Çok-Model Karşılaştırma (kişiselleştirme örtüsü)")
    print("=" * 90)
    print(f"  {'model':16s} {'params':>6s} {'risk_ok':>8s} {'dept':>6s} {'tests':>6s} "
          f"{'safety':>7s} {'ddx':>6s} {'saniye':>7s}")
    for model, r in comparison.items():
        print(f"  {model:16s} {str(r.get('params','?')):>6s} {str(r.get('risk_ok')):>8s} "
              f"{str(r.get('dept_any')):>6s} {str(r.get('tests_any')):>6s} "
              f"{str(r.get('safety_ok')):>7s} {str(r.get('ddx_recall_mean')):>6s} "
              f"{str(r.get('wall_seconds')):>7s}")
    print("-" * 90)
    print(f"  ddx_recall tüm modellerde AYNI mı? → {ddx_identical}  "
          f"(True ⇒ kural-tabanlı DDx sınırlamasının ampirik kanıtı)")
    print("=" * 90)
    print(f"  Karşılaştırma: {out_path}")


if __name__ == "__main__":
    main()
