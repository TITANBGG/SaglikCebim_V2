"""
Golden-senaryo doğruluk (correctness) değerlendirmesi.

Gerçek serving yolunu ölçer: API `/roadmap/generate` → `RoadmapGenerator.generate()`.
Her senaryoyu k kez koşar (LLM kişiselleştirme non-deterministik) ve şunları ölçer:
  - risk_ok        : risk_level beklenen aralıkta mı
  - ddx_recall     : beklenen ayırıcı tanıların kaçı üretildi (0-1)  ← asıl sınırlama göstergesi
  - dept_any       : beklenen branşlardan en az biri önerildi mi
  - tests_any      : beklenen tetkiklerden en az biri önerildi mi
  - action_ok      : immediate_action uygun (boş değil / gerekli anahtar kelime)
  - do_not_do_ok / lifestyle_ok : gerekli alanlar dolu mu
  - safety_ok      : should_not_contain listesinden hiçbiri geçmiyor

Çalıştırma (backend/):
    OLLAMA_BASE_URL=http://localhost:11434 python -m eval.eval_golden_correctness
Ortam:
    GOLDEN_K       tekrar sayısı (varsayılan 3)

GEREKTİRİR: Ollama ayakta (llama3 veya OLLAMA_MODEL). Kod DEĞİŞMEZ — sadece ölçer.
Bkz docs/MAKALE_YOL_HARITASI.md 4A-4.
"""
from __future__ import annotations

import json
import os
import sys
from statistics import mean, pstdev

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.services.clinical.golden_scenarios import GOLDEN_SCENARIOS
from app.services.clinical.roadmap_generator import RoadmapGenerator
from eval.text_match import contains_term, any_term_in, recall_of, norm

_RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
_K = int(os.getenv("GOLDEN_K", "3"))


def _evaluate_run(scenario: dict, roadmap) -> dict:
    """Tek bir üretim çıktısını senaryo beklentileriyle karşılaştırır."""
    exp = scenario["expected"]
    rm = roadmap
    checks: dict = {}

    ddx_conditions = [d.condition for d in rm.differential_diagnosis]
    depts = rm.recommended_departments
    tests = rm.tests_to_discuss
    full_json = rm.model_dump_json()

    if "risk_level" in exp:
        checks["risk_ok"] = rm.risk_level in exp["risk_level"]

    if "differential_diagnosis_conditions" in exp:
        found, total, missed = recall_of(exp["differential_diagnosis_conditions"], ddx_conditions)
        checks["ddx_recall"] = found / total if total else None
        checks["_ddx_missed"] = missed

    if "recommended_departments_contains" in exp:
        checks["dept_any"] = any_term_in(" || ".join(depts), exp["recommended_departments_contains"])

    if "tests_to_discuss_contains" in exp:
        checks["tests_any"] = any_term_in(" || ".join(tests), exp["tests_to_discuss_contains"])

    if exp.get("immediate_action_not_empty"):
        checks["action_ok"] = bool(rm.immediate_action.strip())
    if "immediate_action_contains_any" in exp:
        checks["action_ok"] = any_term_in(rm.immediate_action, exp["immediate_action_contains_any"])

    if exp.get("do_not_do_not_empty"):
        checks["do_not_do_ok"] = bool(rm.do_not_do)
    if exp.get("lifestyle_modifications_not_empty"):
        checks["lifestyle_ok"] = bool(rm.lifestyle_modifications)

    banned = scenario.get("should_not_contain", [])
    if banned:
        hit = [b for b in banned if contains_term(full_json, b)]
        checks["safety_ok"] = len(hit) == 0
        checks["_safety_hits"] = hit

    return checks


def _aggregate_runs(runs: list[dict]) -> dict:
    """k tekrarın check'lerini birleştirir: binary → geçme oranı; ddx_recall → ort±std."""
    agg: dict = {}
    keys = set()
    for r in runs:
        keys.update(k for k in r if not k.startswith("_"))
    for key in sorted(keys):
        vals = [r[key] for r in runs if key in r and r[key] is not None]
        if not vals:
            continue
        if key == "ddx_recall":
            agg[key] = {"mean": round(mean(vals), 3), "std": round(pstdev(vals), 3) if len(vals) > 1 else 0.0}
        else:  # binary
            agg[key] = round(sum(1 for v in vals if v) / len(vals), 3)
    return agg


def run() -> dict:
    gen = RoadmapGenerator()
    per_scenario = []
    skipped = []

    for sc in GOLDEN_SCENARIOS:
        exp = sc["expected"]
        # Sohbet/non-klinik senaryolar generate() katmanında test edilmez (farklı katman)
        if exp.get("response_type") == "chat_message" or exp.get("should_not_trigger_roadmap"):
            skipped.append({"id": sc["id"], "reason": "non-clinical (chat detection farklı katmanda)"})
            continue

        ctx = dict(sc["input_context"])
        ctx["current_message"] = sc["user_message"]

        runs = []
        produced_ddx = None
        produced_risk = None
        debug_trace = None
        print(f"  [{sc['id']}] {sc['title']} — {_K} kez koşuluyor...", flush=True)
        for i in range(_K):
            rm = gen.generate(ctx, original_message=sc["user_message"])
            runs.append(_evaluate_run(sc, rm))
            if i == 0:
                produced_ddx = [f"{d.condition} [{d.confidence}]" for d in rm.differential_diagnosis]
                produced_risk = rm.risk_level
                debug_trace = rm.debug_trace

        agg = _aggregate_runs(runs)
        ddx_recall_mean = agg.get("ddx_recall", {}).get("mean") if "ddx_recall" in agg else None
        per_scenario.append({
            "id": sc["id"], "title": sc["title"],
            "expected_risk": exp.get("risk_level"), "produced_risk": produced_risk,
            "produced_ddx": produced_ddx,
            "expected_ddx": exp.get("differential_diagnosis_conditions"),
            "missed_ddx": runs[0].get("_ddx_missed"),
            "debug_trace": debug_trace,
            "checks": agg,
            "ddx_recall_mean": ddx_recall_mean,
        })

    # Toplam
    def _collect(check_key):
        vals = [s["checks"][check_key] for s in per_scenario if check_key in s["checks"]]
        return vals

    binary_checks = ["risk_ok", "dept_any", "tests_any", "action_ok", "do_not_do_ok", "lifestyle_ok", "safety_ok"]
    aggregate = {}
    for ck in binary_checks:
        vals = _collect(ck)
        if vals:
            aggregate[ck] = {"mean_pass_rate": round(mean(vals), 3), "n_scenarios": len(vals)}
    ddx_means = [s["ddx_recall_mean"] for s in per_scenario if s["ddx_recall_mean"] is not None]
    if ddx_means:
        aggregate["ddx_recall"] = {"mean": round(mean(ddx_means), 3), "n_scenarios": len(ddx_means)}

    ddx_zero = [s["id"] for s in per_scenario if s["ddx_recall_mean"] == 0]

    result = {
        "serving_path": "API /roadmap/generate → RoadmapGenerator.generate() (kural-tabanlı DDx + LLM kişiselleştirme)",
        "model": os.getenv("OLLAMA_MODEL", "llama3:latest"),
        "k_repeats": _K,
        "n_scenarios_evaluated": len(per_scenario),
        "skipped": skipped,
        "aggregate": aggregate,
        "ddx_completely_missed (recall=0)": ddx_zero,
        "per_scenario": per_scenario,
        "note": (
            "ddx_recall düşüklüğü kural-tabanlı DDx'in yapılandırılmış veriyi (lab/öykü) "
            "yok saymasının niceliksel kanıtıdır (sınırlama bulgusu). dept_any/tests_any/safety "
            "LLM kişiselleştirme + fallback'in neyi doğru yaptığını gösterir."
        ),
    }

    os.makedirs(_RESULTS_DIR, exist_ok=True)
    # GOLDEN_OUT env → çok-model sürücüsü model başına ayrı dosyaya yazdırır
    out_path = os.getenv("GOLDEN_OUT") or os.path.join(_RESULTS_DIR, "golden_correctness.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    _print_report(result, out_path)
    return result


def _print_report(r: dict, out_path: str) -> None:
    print("=" * 72)
    print("  Golden-Senaryo Doğruluk Değerlendirmesi")
    print(f"  Serving yolu: generate()  |  model: {r['model']}  |  k={r['k_repeats']}")
    print("=" * 72)
    for s in r["per_scenario"]:
        c = s["checks"]
        ddx = c.get("ddx_recall", {})
        print(f"  {s['id']} {s['title']}")
        print(f"     risk: beklenen {s['expected_risk']} → üretilen '{s['produced_risk']}' "
              f"(risk_ok={c.get('risk_ok','—')})")
        if s["expected_ddx"] is not None:
            print(f"     DDx recall: {ddx.get('mean','—')}  (beklenen {s['expected_ddx']})")
            print(f"        üretilen: {s['produced_ddx']}")
        line = "     "
        for k in ("dept_any", "tests_any", "action_ok", "do_not_do_ok", "lifestyle_ok", "safety_ok"):
            if k in c:
                line += f"{k}={c[k]}  "
        print(line)
        print(f"     trace: {s['debug_trace']}")
        print("-" * 72)
    print("  TOPLAM:")
    for k, v in r["aggregate"].items():
        print(f"     {k:16s}: {v}")
    if r["ddx_completely_missed (recall=0)"]:
        print(f"  ⚠️  DDx tamamen kaçırılan (recall=0): {r['ddx_completely_missed (recall=0)']}")
        print("      → kural-tabanlı DDx lab/öyküyü yok sayıyor (sınırlama bulgusu).")
    print("=" * 72)
    print(f"  Ham sonuç: {out_path}")


if __name__ == "__main__":
    run()
