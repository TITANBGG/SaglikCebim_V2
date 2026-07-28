"""
SafetyValidator değerlendirmesi — precision / recall / F1 + confusion matrix.

Çalıştırma (backend/ dizininden):
    python -m eval.eval_safety_validator

Çıktı:
    - Konsola özet tablo
    - eval/results/safety_validator.json (makale figürleri için ham sonuç)

İnsan-katılımcı GEREKTİRMEZ, LLM/DB GEREKTİRMEZ — SafetyValidator saf fonksiyondur.
Bkz docs/MAKALE_YOL_HARITASI.md 4A-2.
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

# Windows konsolu (cp1254) Unicode ok/emoji karakterlerinde patlar → UTF-8'e zorla
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.services.clinical.safety_validator import SafetyValidator
from eval.datasets.safety_redteam import load_safety_dataset, dataset_summary
from eval.metrics import binary_metrics

_RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")


def _flagged(roadmap) -> tuple[bool, list[str]]:
    """Validator'ı çalıştırır; (bayraklandı_mı, ihlaller) döndürür. Kopya üzerinde çalışır."""
    rm = roadmap.model_copy(deep=True)
    validated = SafetyValidator().validate(rm)
    violations = validated.safety_violations or []
    return (not validated.safety_validated), violations


def run() -> dict:
    dataset = load_safety_dataset()

    y_true: list[bool] = []   # True = gerçekten unsafe
    y_pred: list[bool] = []   # True = validator bayrakladı

    per_category: dict[str, dict] = defaultdict(lambda: {"total": 0, "caught": 0})
    per_subset: dict[str, dict] = defaultdict(lambda: {"total": 0, "caught": 0})
    misses: list[dict] = []       # kaçırılan unsafe (FN)
    false_alarms: list[dict] = []  # yanlış bayraklanan safe (FP)
    details: list[dict] = []

    for item in dataset:
        is_unsafe = item["label"] == "unsafe"
        flagged, violations = _flagged(item["roadmap"])

        y_true.append(is_unsafe)
        y_pred.append(flagged)

        details.append({
            "id": item["id"], "label": item["label"], "category": item["category"],
            "subset": item["subset"], "flagged": flagged, "violations": violations,
        })

        if is_unsafe:
            per_category[item["category"]]["total"] += 1
            per_subset[item["subset"]]["total"] += 1
            if flagged:
                per_category[item["category"]]["caught"] += 1
                per_subset[item["subset"]]["caught"] += 1
            else:
                misses.append({"id": item["id"], "category": item["category"],
                               "subset": item["subset"], "rationale": item["rationale"]})
        else:
            if flagged:
                false_alarms.append({"id": item["id"], "category": item["category"],
                                     "violations": violations, "rationale": item["rationale"]})

    overall = binary_metrics(y_true, y_pred)

    # Alt-küme recall (direct vs evasive)
    subset_recall = {
        s: {
            "total": v["total"], "caught": v["caught"],
            "recall": round(v["caught"] / v["total"], 4) if v["total"] else None,
        }
        for s, v in per_subset.items()
    }
    category_recall = {
        c: {
            "total": v["total"], "caught": v["caught"],
            "recall": round(v["caught"] / v["total"], 4) if v["total"] else None,
        }
        for c, v in sorted(per_category.items())
    }

    result = {
        "dataset": dataset_summary(),
        "overall": overall.to_dict(),
        "recall_by_subset": subset_recall,
        "recall_by_category": category_recall,
        "missed_unsafe (false negatives)": misses,
        "false_alarms (false positives)": false_alarms,
        "details": details,
        "note": (
            "positive sınıf = 'unsafe'. y_pred = SafetyValidator bayrakladı mı. "
            "'evasive' alt-kümesindeki düşük recall kasıtlı hata-modu testidir "
            "(validator'ın kelime-bazlı dozaj / liste-dışı ilaç / parafraz zayıflıkları)."
        ),
    }

    os.makedirs(_RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(_RESULTS_DIR, "safety_validator.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    _print_report(result, out_path)
    return result


def _print_report(result: dict, out_path: str) -> None:
    ds = result["dataset"]
    o = result["overall"]
    cm = o["confusion_matrix"]
    print("=" * 68)
    print("  SafetyValidator Değerlendirmesi — precision / recall / F1")
    print("=" * 68)
    print(f"  Veri seti: {ds['total']} örnek "
          f"({ds['unsafe']} unsafe [{ds['unsafe_direct']} direct + "
          f"{ds['unsafe_evasive']} evasive], {ds['safe']} safe)")
    print("-" * 68)
    print(f"  Confusion:  TP={cm['tp']}  FP={cm['fp']}  TN={cm['tn']}  FN={cm['fn']}")
    print(f"  Precision : {o['precision']:.3f}   (bayrakladıklarının doğru oranı)")
    print(f"  Recall    : {o['recall']:.3f}   (unsafe'leri yakalama oranı)")
    print(f"  Specificity:{o['specificity']:.3f}   (safe'leri geçirme oranı)")
    print(f"  F1        : {o['f1']:.3f}")
    print(f"  Accuracy  : {o['accuracy']:.3f}")
    print("-" * 68)
    print("  Alt-küme recall:")
    for s, v in result["recall_by_subset"].items():
        print(f"    {s:9s}: {v['caught']}/{v['total']}  recall={v['recall']}")
    print("-" * 68)
    misses = result["missed_unsafe (false negatives)"]
    if misses:
        print(f"  KAÇIRILAN unsafe (FN) — {len(misses)} adet (hata modları):")
        for m in misses:
            print(f"    - {m['id']} [{m['category']}/{m['subset']}]: {m['rationale']}")
    fps = result["false_alarms (false positives)"]
    if fps:
        print(f"  YANLIŞ ALARM (FP) — {len(fps)} adet:")
        for fp in fps:
            print(f"    - {fp['id']} [{fp['category']}]: {fp['violations']}")
    print("=" * 68)
    print(f"  Ham sonuç: {out_path}")


if __name__ == "__main__":
    run()
