"""
Kalibrasyon değerlendirme veri seti — DDx (etiket, doğruluk) çiftleri.

İKİ KAYNAK:
  1. GERÇEK (tercih edilen, Faz B): pipeline golden senaryolar üzerinde Ollama ile
     koşulur; her DDxItem'ın confidence etiketi + beklenen tanıyla eşleşip eşleşmediği
     (doğru/yanlış) kaydedilir. `eval/data/calibration_real.json` olarak yüklenir.

  2. SİMÜLASYON (yer tutucu, Ollama yokken): BELGELENMİŞ bir aşırı-güven modelinden
     üretilir. Sonuçlar "SIMULATED" damgasıyla raporlanır ve makalede GERÇEK sayı
     yerine KULLANILMAZ — yalnızca harness'i doğrular.

Aşırı-güven varsayımı (literatürdeki LLM klinik DDx eğilimini yansıtır — GERÇEK ölçümle
değiştirilecek):
    P(doğru | high)   = 0.60
    P(doğru | medium) = 0.45
    P(doğru | low)    = 0.30
LLM "high" der ama ~%60 haklıdır → miskalibrasyon (overconfidence).

Bkz docs/MAKALE_YOL_HARITASI.md 4A-1.
"""
from __future__ import annotations

import json
import os
import random

# Belgelenmiş aşırı-güven modeli (GERÇEK ölçümle değiştirilecek)
_ASSUMED_ACC: dict[str, float] = {"high": 0.60, "medium": 0.45, "low": 0.30}
# Etiket dağılımı (tipik DDx çıktısı)
_LABEL_MIX: list[tuple[str, float]] = [("high", 0.40), ("medium", 0.40), ("low", 0.20)]

_REAL_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "calibration_real.json")


def load_real() -> list[dict] | None:
    """
    Gerçek pipeline çıktısı varsa yükler. Beklenen format:
      [{"label": "high", "correct": true}, ...]
    Yoksa None döner.
    """
    path = os.path.abspath(_REAL_PATH)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return data if data else None


def make_synthetic(n: int = 500, seed: int = 42) -> list[dict]:
    """
    Belgelenmiş aşırı-güven modelinden deterministik (label, correct) örnekleri üretir.
    seed sabit → tekrarlanabilir (paper freeze uyumlu).
    """
    rng = random.Random(seed)
    labels = [lbl for lbl, _ in _LABEL_MIX]
    weights = [w for _, w in _LABEL_MIX]
    data: list[dict] = []
    for _ in range(n):
        label = rng.choices(labels, weights=weights, k=1)[0]
        correct = rng.random() < _ASSUMED_ACC[label]
        data.append({"label": label, "correct": correct})
    return data


def load_calibration_dataset() -> tuple[list[dict], str]:
    """
    (dataset, source) döndürür. source ∈ {"real", "synthetic"}.
    Gerçek veri varsa onu, yoksa simülasyonu kullanır.
    """
    real = load_real()
    if real is not None:
        return real, "real"
    return make_synthetic(), "synthetic"
