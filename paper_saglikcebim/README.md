# paper_saglikcebim — Makale bütünlük araçları (SağlıkCebim / Diagnostics)

Bu klasör, SağlıkCebim makalesi için **değerlendirme-bütünlüğü** araçlarını içerir. Projenin kodunu/işleyişini
**değiştirmez**; yalnızca **okur**. (Ayrı tutulur, tıpkı `paper_multimodal_cxr/` gibi.)

## İçerik
| Dosya | Ne yapar |
|---|---|
| [`contamination_check.py`](contamination_check.py) | **DEĞİŞMEZ KURAL 1 denetimi**: eval senaryosu (golden + test_cases) prompt/few-shot içinde geçerse **hata verir (exit 1)**. Salt-okunur. |
| [`results/contamination_report.json`](results/contamination_report.json) | Kontrolün makine-okunur çıktısı. |
| [`../results/blockers.md`](../results/blockers.md) | 5-blok denetim raporu (B1-B5), dosya:satır kanıtı + makale etkisi. |
| [`eval_set/`](eval_set/) | **Makalenin asıl test verisi + değerlendirme altyapısı**: DRAFT pilot vinyetler (dev/test), triyaj/tanı metrikleri, istatistik (McNemar/Friedman/non-inferiority), harness (≥3 koşum + GA), Kural-1 kontaminasyon kontrolü. |

## Kontaminasyon kontrolünü çalıştır
```
py paper_saglikcebim/contamination_check.py    # exit!=0 = kontaminasyon
```
Mevcut durum: **aktif kontaminasyon yok** (canlı prompt'lar temiz); **latent** S1/S3 (FEW_SHOT_EXAMPLES ölü kodunda —
Kural 1 ihlali). CI'ya eklenebilir.

## Ana bulgular (özet)
- **B1 kalibrasyon:** kapsam dışı (döngüsel, sabit parametre, ölü kod, ilan edilen sayı reprodükte edilemiyor).
- **B2 X-ray:** 0.8079 = DenseNet-121 (belirsiz değil); servis edilen EfficientNet-B4 farklı + test ölçülmemiş + checkpoint kayıp.
- **B3 split:** train↔val hasta sızıntısı; **test temiz** (resmi NIH split) → birincil sayı Test 0.8079.
- **B4 eşik:** test'te seçilmiş → optimistik bias; AUROC etkilenmez. Kriter: **Youden's J, VAL'de**.
- **B5 few-shot:** ölü kod; çalışan sistemde aktif sızıntı yok (kontaminasyon aracıyla doğrulandı).

Detay: [`../results/blockers.md`](../results/blockers.md).
