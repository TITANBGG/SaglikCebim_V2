# Multimodal CXR (IU X-Ray) — Metrik & Test Paketi

> **Danışmana sunum için.** Proje: `multimodal_cxr`, IU X-Ray (Indiana OpenI), FET'26.
> Bu belge danışman mailindeki **her maddeye** birebir karşılık verir. Tüm sayılar tekrar-üretilebilir
> araçlarla hesaplandı; mevcut model sonuçları **birebir yeniden üretilerek doğrulandı**.
> Test kümesi: **n=493** (187 normal / 306 anormal). Referans dosyalar bölüm sonlarında.

---

## 0. Danışman mailindeki maddeler ↔ bu belge

| Danışman isteği | Durum | Nerede |
|---|---|---|
| Sınıflandırma ve LLM/rapor **ayrı** test | ✅ | §2 (sınıflandırma) · §4 (rapor) |
| Sınıflandırma: accuracy, F1, **confusion matrix** | ✅ + %95 GA | §2 |
| Rapor: **SacreBLEU, METEOR, ROUGE** | ✅ | §4 |
| **Prediction vs Rapor** | ✅ | §3.3 |
| Önce **literatür**, katkı analizi, daha iyi sistem var mı | ✅ | §5 + `docs/LITERATUR_MULTIMODAL_CXR.md` |
| **Aynı veri kümesi** çalışmalarının analizi | ✅ | §5.2 |
| **Görüntü** kısmı mutlaka | ✅ | image-only birincil model + GradCAM (`xai_gradcam.py`) |
| **Ayrı tablolar** (sınıflandırma / LLM) | ✅ | §2 (T1) · §4 (T2) |
| Makale mi bildiri mi, **SCI** mi | ✅ öneri | §6 |

**Ana bilimsel mesaj:** text/fusion modellerinin ~0.99 başarısı **etiket sızıntısı** artefaktıdır (§3).
Gerçek, savunulabilir tanısal sonuç **image-only: ROC-AUC 0.779**'dur. Rapor üretimi (§4) sızıntısızdır.

---

## 1. Deney kurulumu (özet)

- **Veri:** IU X-Ray, frontal görüntü + rapor. Binary etiket (normal=0 / anormal=1), rapordaki **MeSH major**
  terimlerinden türetilmiş (`data/process_indiana.py`).
- **Bölme:** train 2297 / val 493 / test 493 (stratified). *Uyarı:* mevcut bölme hasta-agnostik; hasta-düzeyi
  bölme submission öncesi teyit edilmeli (§7).
- **Eşik protokolü (bu paket):** karar eşiği **yalnızca VAL'de** (macro-F1 maks) seçilir, **TEST'te** sabit
  uygulanır — test sızıntısını önler. (ROC-AUC/PR-AUC eşikten bağımsızdır.)
- **Güven aralığı:** ROC-AUC/Accuracy/Macro-F1 için **bootstrap %95 GA** (2000 tekrar); Sensitivity/Specificity
  için **Wilson %95 GA**.
- **Doğrulama:** yeniden hesaplanan ROC-AUC değerleri projenin `results/eval_*.json` değerleriyle **birebir**
  eşleşti (image 0.779, text 0.995, late-fusion 0.995, cross-attn 0.993 — hepsi "OK").

---

## 2. Tablo T1 — Sınıflandırma sonuçları (görüntü→tanı)

Test n=493. Confusion düzeni `[[TN, FP],[FN, TP]]` (0=normal, 1=anormal).

| Model | Modalite | ROC-AUC [95% GA] | PR-AUC | Accuracy [95% GA] | Macro-F1 [95% GA] | Sensitivity [95% GA] | Specificity [95% GA] |
|---|---|---|:--:|---|---|---|---|
| **Image-only** (EffNet-B0) | Görüntü | **0.779 [0.737, 0.820]** | 0.854 | 0.696 [0.655, 0.736] | 0.681 [0.638, 0.723] | 0.735 [0.683, 0.782] | 0.631 [0.560, 0.697] |
| Text-only ᵀ (ClinicalBERT) | Metin | 0.995 [0.990, 0.998] | 0.997 | 0.976 [0.962, 0.988] | 0.974 [0.958, 0.987] | 0.984 [0.962, 0.993] | 0.963 [0.925, 0.982] |
| Late Fusion ᵀ | Görüntü+Metin | 0.995 [0.989, 0.999] | 0.997 | 0.974 [0.959, 0.988] | 0.972 [0.956, 0.985] | 0.977 [0.954, 0.989] | 0.968 [0.932, 0.985] |
| Cross-Attention ᵀ (ViT+BERT) | Görüntü+Metin | 0.993 [0.986, 0.998] | 0.995 | 0.972 [0.955, 0.986] | 0.970 [0.954, 0.985] | 0.977 [0.954, 0.989] | 0.963 [0.925, 0.982] |

ᵀ **Metin girdisi = etiketin türetildiği raporun kendisi → bu satırlar tanısal değil, sızıntı üst-sınırıdır (§3).**

### Confusion matrisleri (VAL-eşiği ile, test)
| Model | TN | FP | FN | TP |
|---|:--:|:--:|:--:|:--:|
| **Image-only** | 118 | 69 | 81 | 225 |
| Text-only | 180 | 7 | 5 | 301 |
| Late Fusion | 181 | 6 | 7 | 299 |
| Cross-Attention | 180 | 7 | 7 | 299 |

---

## 3. Etiket sızıntısı — kanıt paketi (makalenin çekirdek katkısı)

### 3.1 Eşleşmiş test: "multimodal füzyon işe yarıyor mu?"
Aynı test örnekleri üzerinde ROC-AUC farkı (bootstrap %95 GA + p):

| Karşılaştırma | ΔROC-AUC [95% GA] | p | Sonuç |
|---|---|:--:|---|
| Late Fusion − Image | +0.215 [+0.176, +0.258] | <0.001 | "Anlamlı" — ama bu **sızıntının büyüklüğü** |
| Cross-Attn − Image | +0.213 [+0.175, +0.255] | <0.001 | aynı |
| **Late Fusion − Text** | **−0.0001 [−0.005, +0.004]** | **0.956** | **FARK YOK → multimodal katkı YOK** |
| Cross-Attn − Text | −0.002 [−0.006, +0.001] | 0.203 | FARK YOK |

**Yorum:** Görüntüyü metne eklemek istatistiksel olarak **hiçbir kazanç sağlamıyor** (füzyon = text). "Multimodal
üstünlük" tamamen metin kanalının sızmış etiketi okumasından geliyor.

### 3.2 Görüntüsüz metin probu + redaksiyon ablasyonu
Hiçbir görüntü/ClinicalBERT/derin öğrenme kullanmadan, **doğrusal** bir kelime-torbası modeli rapordan etiketi:

| Metin-only (görüntüsüz) | ROC-AUC | Accuracy |
|---|:--:|:--:|
| Doğrusal TF-IDF + LogReg | **0.957** | 0.878 |

**Redaksiyon ablasyonu** (en ayırıcı top-K kelime silinince prob AUROC):

| Silinen top-K | 0 | 10 | 25 | 50 | 100 | 200 |
|---|:--:|:--:|:--:|:--:|:--:|:--:|
| ROC-AUC | 0.957 | 0.959 | 0.944 | 0.908 | 0.826 | 0.736 |

Top-10 silmek etkisiz → sızıntı **dağıtık/semantik** (rapora gömülü), birkaç kelimede değil. En yakın literatür
işi (arXiv:2607.13800) ile aynı desen.

### 3.3 Prediction vs Rapor (danışman isteği)
Image-only'nin yanıldığı, text'in raporu okuyup doğru bulduğu örnek test vakaları (0=normal, 1=anormal):

| Görüntü | Gerçek | Image olasılık→tahmin | Text olasılık→tahmin | Rapor (kısaltılmış) |
|---|:--:|:--:|:--:|---|
| CXR1116_IM-0079-1001 | 1 | 0.006→0 ✗ | 0.968→1 ✓ | Cardiac size... within normal limits. No focal consolidation... |
| CXR1604_IM-0392-1001 | 1 | 0.011→0 ✗ | 0.977→1 ✓ | Heart size, mediastinal silhouette... within normal limits... |
| CXR1864_IM-0558-1001 | 1 | 0.015→0 ✗ | 0.998→1 ✓ | Heart size borderline enlarged. No focal alveolar consolidation... |
| CXR3910_IM-1987-1001 | 1 | 0.013→0 ✗ | 0.997→1 ✓ | Heart size... normal. Low lung volumes without focal opacity... |

**Yorum:** Görüntüde belirsiz/normal görünen anormal vakalarda text neredeyse her zaman doğru — çünkü etiketin
kaynağı olan raporu okuyor, tanı koymuyor. (Tam tablo: `classification_ci/PREDICTION_VS_RAPOR.md`.)

---

## 4. Tablo T2 — Rapor üretimi (görüntü→rapor, **sızıntısız**)

Rapor burada **çıktı/referans** (girdi değil). Metrikler: SacreBLEU 2.6 / nltk-METEOR / rouge_score. Test n=493.

| Model | BLEU-1 | BLEU-2 | BLEU-3 | BLEU-4 | METEOR | ROUGE-L |
|---|:--:|:--:|:--:|:--:|:--:|:--:|
| En sık rapor (alt-sınır) | 0.217 | 0.120 | 0.066 | 0.044 | 0.153 | 0.226 |
| Rastgele eğitim raporu | 0.334 | 0.197 | 0.126 | 0.086 | 0.203 | 0.230 |
| 1-NN retrieval (görüntü→rapor) | 0.338 | 0.202 | 0.130 | 0.088 | 0.216 | 0.247 |
| **Eğitilmiş decoder** (bizim, 4.27M) | 0.312 | 0.164 | 0.099 | 0.063 | **0.237** | **0.278** |
| _R2Gen (lit., R2Gen-split\*)_ | _0.470_ | _0.304_ | _0.219_ | _0.165_ | _0.187_ | _0.371_ |

\*Literatür satırı **farklı split** (findings-only, ~590 test) → kıyas değil, ölçek referansı.
**Bulgu:** retrieval ≈ rastgele → IU raporları aşırı şablonsal; yüksek BLEU görüntü anlamasından değil, şablon
tekrarından (klinik metrik ihtiyacının kanıtı).

---

## 5. Literatür & katkı (özet — tam metin `docs/LITERATUR_MULTIMODAL_CXR.md`)

### 5.1 Dürüst katkı çerçevesi
- **İki öncelik iddiası KAPALI:** "İlk Türkçe CXR rapor üretimi" (**Model-SEY**, Diagnostics 2025 — yazarları
  arasında "Kaya" var, **muhtemelen danışman ortak yazar, teyit edilmeli**); "sızıntı-protokolü icadı"
  (arXiv:2607.13800, 2026).
- **Bizim delta:** bilinen sızıntı mekanizmasını **IU X-Ray + MeSH-binary etiket + Türkçe** kurulumunda
  **kendi verimizde ablasyonla** göstermek + dürüst image-only tanı + sızıntısız rapor üretimi.

### 5.2 Aynı veri (IU X-Ray) — kıyas landmark'ları
- **Rapor üretimi:** R2Gen (B4 0.165, RG-L 0.371), R2GenCMN, PPKED, KiUT, CvT2DistilGPT2 (R2Gen-split).
- **Sınıflandırma:** IU'ya özgü sınıflandırma az; en yakın analog JMIR 2025/e77482 (text ~0.98 vs görüntü ~0.84)
  **sızıntıyı açık tanı olarak ele almıyor** → boşluk.

---

## 6. Venue kararı (öneri)

- **Şimdi bildiri:** teyitli-indeksli **TIPTEKNO / SIU / UBMK** (IEEE Xplore + Scopus/WoS). FET'26 indekslemesi
  yalnız *iddia* (ev sahibi Bahreyn Üniv.); sadece 1 Şubat 2026 son tarihi zorluyorsa.
- **Sonra SCI-E:** sızıntı bulgusu + image-only temel + rapor-üretimi + dış doğrulama (MIMIC-CXR) → **IEEE Access**
  (öncelik), sonra Diagnostics/Bioengineering. **Q1 (TMI/MedIA) bu donanımla hedeflenmemeli.**

---

## 7. Submission öncesi kalan (küçük, çoğu tamam)

1. ✅ Sızıntı kanıtı (prob + ablasyon + eşleşmiş test) · ✅ %95 GA · ✅ Prediction vs Rapor · ✅ RRG tablosu.
2. ⬜ **Hasta-düzeyi bölme teyidi** + etiket türetme kuralının operasyonel tanımı.
3. ⬜ (Opsiyonel) Indication-only füzyon; RRG geliştirme (beam + CXR-ön-eğitimli encoder + CheXbert-F1); Türkçe üretim.

---

## Referans dosyalar
- Sınıflandırma + GA + eşleşmiş test: [`classification_ci/`](classification_ci/) →
  `results/classification_ci.json`, `PREDICTION_VS_RAPOR.md`
- Sızıntı probu + ablasyon: [`leakage_analysis.py`](leakage_analysis.py) → `results/leakage_report.json`
- Rapor üretimi: [`report_gen/`](report_gen/) → `results/retrieval_baseline.json`, `results/trained_decoder.json`
- LaTeX tablolar: [`tables/`](tables/)
- Literatür: [`../docs/LITERATUR_MULTIMODAL_CXR.md`](../docs/LITERATUR_MULTIMODAL_CXR.md)
- Detaylı analiz: [`SONUCLAR_VE_REFRAME.md`](SONUCLAR_VE_REFRAME.md)
