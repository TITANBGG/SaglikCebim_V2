"""
ConfidenceCalibrator değerlendirmesi — ECE / Brier / reliability (öncesi/sonrası).

Çalıştırma (backend/ dizininden):
    python -m eval.eval_calibration

Ölçülenler:
  1. RAW        : LLM etiketinin ham skoru (low=0.20, medium=0.50, high=0.80)
  2. SHIPPED    : koddaki sabit Platt parametreleriyle (A=-3.5, B=1.5) kalibre skor
  3. REFIT      : veriye yeniden-fit edilmiş Platt parametreleriyle kalibre skor

Not: Gerçek (etiket, doğruluk) verisi yoksa BELGELENMİŞ bir aşırı-güven simülasyonu
kullanılır ve sonuç "SIMULATED" damgalanır. Makalede GERÇEK sayı Faz B'de pipeline'ı
Ollama ile golden set üzerinde koşarak elde edilecektir.

Bkz docs/MAKALE_YOL_HARITASI.md 4A-1.
"""
from __future__ import annotations

import json
import math
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.services.clinical.confidence_calibrator import calibrate_ddx, _LABEL_SCORE
from app.services.clinical.schemas import DDxItem
from eval.datasets.calibration_ddx import load_calibration_dataset
from eval.metrics import calibration_metrics

_RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")


def _sigmoid(x: float) -> float:
    if x < -60:
        return 0.0
    if x > 60:
        return 1.0
    return 1.0 / (1.0 + math.exp(-x))


def fit_platt(scores: list[float], targets: list[bool],
              lr: float = 0.5, epochs: int = 5000) -> tuple[float, float]:
    """
    P = sigmoid(a*score + b) lojistik regresyonunu log-loss ile fit eder (saf Python GD).
    Döndürür: standart form (a, b).
    Koddaki forma çevrim: P = sigmoid(-(A*f + B)) ⇒ A = -a, B = -b.
    """
    a, b = 0.0, 0.0
    n = len(scores)
    y = [1.0 if t else 0.0 for t in targets]
    for _ in range(epochs):
        ga = gb = 0.0
        for s, yi in zip(scores, y):
            p = _sigmoid(a * s + b)
            err = p - yi
            ga += err * s
            gb += err
        a -= lr * ga / n
        b -= lr * gb / n
    return a, b


def _eval_confidences(confidences: list[float], outcomes: list[bool], n_bins: int = 10) -> dict:
    return calibration_metrics(confidences, outcomes, n_bins=n_bins).to_dict()


def run() -> dict:
    dataset, source = load_calibration_dataset()
    labels = [d["label"] for d in dataset]
    outcomes = [bool(d["correct"]) for d in dataset]

    # 1) RAW ve 2) SHIPPED — gerçek calibrate_ddx fonksiyonuyla
    ddx_items = [DDxItem(condition=f"dx_{i}", confidence=lbl) for i, lbl in enumerate(labels)]
    calibrate_ddx(ddx_items, evidence_refs=[])  # evidence boş → evidence_boost=0
    raw_conf = [it.raw_confidence for it in ddx_items]
    shipped_conf = [it.calibrated_confidence for it in ddx_items]

    # 3) REFIT — Platt parametrelerini bu veriye fit et
    raw_scores = [_LABEL_SCORE.get(lbl, 0.20) for lbl in labels]
    a, b = fit_platt(raw_scores, outcomes)
    refit_conf = [_sigmoid(a * s + b) for s in raw_scores]
    # Koddaki drop-in forma çevrim
    refit_A, refit_B = -a, -b

    raw_m = _eval_confidences(raw_conf, outcomes)
    shipped_m = _eval_confidences(shipped_conf, outcomes)
    refit_m = _eval_confidences(refit_conf, outcomes)

    # Etiket başına gözlenen doğruluk (miskalibrasyonun kaynağı)
    per_label = {}
    for lbl in ("low", "medium", "high"):
        idxs = [i for i, x in enumerate(labels) if x == lbl]
        if idxs:
            acc = sum(1 for i in idxs if outcomes[i]) / len(idxs)
            per_label[lbl] = {
                "n": len(idxs),
                "observed_accuracy": round(acc, 4),
                "raw_confidence": round(raw_conf[idxs[0]], 4),
                "shipped_confidence": round(shipped_conf[idxs[0]], 4),
                "refit_confidence": round(refit_conf[idxs[0]], 4),
            }

    result = {
        "analysis_type": "OFFLINE — calibrate_ddx serving pipeline'ında ÇAĞRILMIYOR (ölü kod). "
                         "Bu bir çevrimdışı iyileştirme analizidir, canlı sistem metriği DEĞİLDİR.",
        "source": source,
        "is_simulated": source == "synthetic",
        "n": len(dataset),
        "ece": {
            "raw": raw_m["ece"],
            "shipped_A-3.5_B1.5": shipped_m["ece"],
            "refit": refit_m["ece"],
        },
        "brier": {
            "raw": raw_m["brier"],
            "shipped": shipped_m["brier"],
            "refit": refit_m["brier"],
        },
        "refit_platt_params": {
            "standard_form": {"a": round(a, 4), "b": round(b, 4)},
            "codebase_drop_in": {"A": round(refit_A, 4), "B": round(refit_B, 4)},
            "note": "confidence_calibrator.py içindeki _A, _B ile değiştirilebilir.",
        },
        "per_label": per_label,
        "reliability": {
            "raw": raw_m["reliability_bins"],
            "shipped": shipped_m["reliability_bins"],
            "refit": refit_m["reliability_bins"],
        },
        "caveat": (
            "SIMULATED veri kullanıldı (aşırı-güven varsayımı). Makale için GERÇEK "
            "(etiket, doğruluk) verisi eval/data/calibration_real.json'a konmalı "
            "(Faz B: pipeline'ı golden set üzerinde Ollama ile koştur)."
            if source == "synthetic"
            else "GERÇEK pipeline verisi kullanıldı."
        ),
    }

    os.makedirs(_RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(_RESULTS_DIR, "calibration.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    _print_report(result, out_path)
    return result


def _print_report(r: dict, out_path: str) -> None:
    print("=" * 68)
    print("  ConfidenceCalibrator ÇEVRİMDIŞI Analizi — ECE / Brier")
    print("  (calibrate_ddx serving'de çağrılmıyor — canlı metrik DEĞİL)")
    print("=" * 68)
    tag = "  ⚠️  SIMULATED VERİ (yer tutucu — Faz B'de gerçek veriyle değiştir)" if r["is_simulated"] else "  GERÇEK pipeline verisi"
    print(tag)
    print(f"  Kaynak: {r['source']}   N={r['n']}")
    print("-" * 68)
    print("  Etiket başına gözlenen doğruluk vs güven skorları:")
    print(f"    {'etiket':7s} {'n':>4s} {'gözlem_acc':>11s} {'raw':>7s} {'shipped':>8s} {'refit':>7s}")
    for lbl, v in r["per_label"].items():
        print(f"    {lbl:7s} {v['n']:>4d} {v['observed_accuracy']:>11.3f} "
              f"{v['raw_confidence']:>7.3f} {v['shipped_confidence']:>8.3f} {v['refit_confidence']:>7.3f}")
    print("-" * 68)
    e = r["ece"]
    print("  ECE (düşük = iyi):")
    print(f"    raw               : {e['raw']:.4f}")
    print(f"    shipped (A-3.5/B1.5): {e['shipped_A-3.5_B1.5']:.4f}")
    print(f"    refit             : {e['refit']:.4f}   ← veriye fit edilmiş")
    rp = r["refit_platt_params"]["codebase_drop_in"]
    print(f"  Refit drop-in params: A={rp['A']}  B={rp['B']}")
    print("-" * 68)
    print(f"  {r['caveat']}")
    print("=" * 68)
    print(f"  Ham sonuç: {out_path}")


if __name__ == "__main__":
    run()
