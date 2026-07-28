# makale/ — Multimodal CXR (IU X-Ray) makale klasörü

Makaleyi yazmak ve danışmana sunmak için gereken **her şey** bu klasörde, kendi içinde tam.
Kaynak analiz araçları: [`../paper_multimodal_cxr/`](../paper_multimodal_cxr/) (bu klasör onların çıktısıdır).

## İçindekiler
| Dosya/Klasör | Ne |
|---|---|
| ⭐ [`METRIK_PAKETI.md`](METRIK_PAKETI.md) | **Danışmana sunum** — mailin her maddesine karşılık gelen tüm metrikler/testler. Buradan başla. |
| [`MAKALE_TASLAK.md`](MAKALE_TASLAK.md) | Makale iskeleti (Özet/Giriş/Yöntem/Sonuç), sayılarla dolu — yazıya başlangıç. |
| [`LITERATUR.md`](LITERATUR.md) | Literatür taraması (aynı-veri kıyasları, katkı, venue). |
| [`tablolar/`](tablolar/) | Makaleye hazır **LaTeX tablolar**: sınıflandırma (GA'lı), sızıntı+ablasyon, rapor üretimi. |
| [`sekiller/`](sekiller/) | **Figürler** (PNG): ROC (sızıntı uçurumu), image-only confusion, ablasyon eğrisi, RRG. + `make_figures.py`. |
| [`sonuclar/`](sonuclar/) | Ham sonuç JSON'ları + Prediction vs Rapor tablosu. |

## Üç ana tablo (makalede)
- **T1 — Sınıflandırma:** `tablolar/classification_table.tex` (image-only 0.779 birincil; text/fusion sızıntı; %95 GA + confusion)
- **T2 — Sızıntı:** `tablolar/leakage_table.tex` (görüntüsüz prob 0.957 + redaksiyon ablasyonu)
- **T3 — Rapor üretimi:** `tablolar/report_generation_table.tex` (SacreBLEU/METEOR/ROUGE)

## Dört figür
`fig_roc.png` · `fig_cm_image.png` · `fig_ablation.png` · `fig_rrg.png`

## Ana mesaj (tek cümle)
Text/fusion ~0.99 = **etiket sızıntısı** (füzyon text'i geçmiyor: Δ=−0.0001, p=0.96); gerçek tanı **image-only
0.779**; ayrıca sızıntısız **görüntü→rapor** ekseni kuruldu.

## Kalan (opsiyonel)
Hasta-düzeyi bölme teyidi; taze GradCAM örnekleri; RRG geliştirme (beam + CheXbert-F1); Türkçe rapor üretimi.

## Figürleri yeniden üretmek
```
PY="C:\Users\AliNebiER\AppData\Local\Python\pythoncore-3.14-64\python.exe"
"$PY" makale/sekiller/make_figures.py
```
