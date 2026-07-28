"""
SağlıkCebim — Akademik değerlendirme (paper evaluation) paketi.

Bu paket, makale için insan-katılımcı GEREKTİRMEYEN otomatik metrikleri üretir:
  - eval_safety_validator.py : SafetyValidator precision/recall/F1 + confusion matrix
  - eval_calibration.py      : ConfidenceCalibrator ECE/Brier (öncesi/sonrası)
  - metrics.py               : yeniden kullanılabilir metrik fonksiyonları
  - datasets/                : etiketli değerlendirme veri setleri

Bkz: docs/MAKALE_YOL_HARITASI.md (Bölüm 4A).
"""
