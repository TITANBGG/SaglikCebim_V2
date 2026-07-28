# paper_multimodal_cxr — Makale analiz araçları

Bu klasör, **`Staj2/multimodal_cxr`** (IU X-Ray, FET'26) projesinin makalesi için üretilen
**ayrı analiz/değerlendirme araçlarını** içerir. Ürün (`app/`) veya `multimodal_cxr` kaynak koduna
**dokunmaz**; yalnızca hesaplanmış çıktıları/CSV'leri **okur**.

## İçerik
| Dosya | Ne yapar |
|---|---|
| ⭐ [`HOCA_METRIK_PAKETI.md`](HOCA_METRIK_PAKETI.md) | **Danışmana sunum** — mailin her maddesine karşılık gelen tek metrik/test paketi. |
| [`classification_ci/`](classification_ci/) | Örnek-bazlı yeniden değerlendirme: %95 GA + eşleşmiş test + Prediction vs Rapor. |
| [`leakage_analysis.py`](leakage_analysis.py) | Etiket sızıntısını sayısal kanıtlar (görüntüsüz doğrusal metin probu + leksik analiz). Model eğitmez¹. |
| [`results/leakage_report.json`](results/leakage_report.json) | Yukarıdakinin makine-okunur çıktısı. |
| [`SONUCLAR_VE_REFRAME.md`](SONUCLAR_VE_REFRAME.md) | Dürüst sınıflandırma tabloları + sızıntı bulgusu + danışman eşlemesi + rapor-üretimi planı. |
| [`tables/classification_table.tex`](tables/classification_table.tex) | Makaleye hazır LaTeX: sınıflandırma + image-only confusion. |
| [`tables/leakage_table.tex`](tables/leakage_table.tex) | Makaleye hazır LaTeX: sızıntı + redaksiyon ablasyonu tablosu. |
| [`tables/report_generation_table.tex`](tables/report_generation_table.tex) | Makaleye hazır LaTeX: rapor üretimi (RRG) tablosu. |
| [`report_gen/`](report_gen/) | **Eksen 2:** görüntü→rapor üretimi (retrieval + eğitilmiş decoder) + SacreBLEU/METEOR/ROUGE. |

¹ Sızıntı probu, iddiayı kanıtlamak için görüntüsüz **doğrusal** bir kelime-torbası (saf Python) eğitir;
`multimodal_cxr`'ın tanı modellerine dokunmaz.

## Çalıştırma
```powershell
py paper_multimodal_cxr\leakage_analysis.py
# veya farklı veri yolu:
py paper_multimodal_cxr\leakage_analysis.py --data "<multimodal_cxr>\data\processed"
```

## Ana bulgu
Görüntüsüz doğrusal metin probu test'te **ROC-AUC 0.957** → etiket, girdi raporundan doğrudan çözülebiliyor
(**sızıntı**). Gerçek tanısal sinyal yalnızca **image-only: ROC-AUC 0.779**. Detay: `SONUCLAR_VE_REFRAME.md`.

## İki eksen — durum
- **Eksen 1 (sınıflandırma):** ✅ dürüst tablolar + sızıntı kanıtı (image-only 0.779 gerçek tanı).
- **Eksen 2 (rapor üretimi):** ✅ kuruldu — retrieval + eğitilmiş decoder, gerçek SacreBLEU/METEOR/ROUGE
  (decoder METEOR 0.237 / ROUGE-L 0.278). Bkz. [`report_gen/`](report_gen/) ve `SONUCLAR_VE_REFRAME.md` §4.

## Kalan (opsiyonel)
Indication-only füzyon; %95 GA; RRG geliştirme (beam + CXR-ön-eğitimli encoder + CheXbert-F1); Türkçe üretim.
