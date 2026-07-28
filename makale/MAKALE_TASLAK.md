# Makale Taslağı (İskelet) — Multimodal CXR / IU X-Ray

> Bildiri iskeleti. Sayılar hesaplanmış sonuçlardan doldurulmuştur; **[…]** = senin ekleyeceğin yer.
> Tablolar: [`tablolar/`](tablolar/) · Figürler: [`sekiller/`](sekiller/) · Metrik detay: [`METRIK_PAKETI.md`](METRIK_PAKETI.md).

---

## Başlık (öneri)
**"IU X-Ray Göğüs Röntgeninde Multimodal Sınıflandırmada Etiket Sızıntısı: Yanıltıcı Füzyon
Kazanımlarının Teşhisi ve Sızıntısız Bir Görüntü→Rapor Değerlendirmesi"**

## Özet (taslak)
Göğüs röntgeni (CXR) için görüntü+rapor kullanan multimodal modeller literatürde yüksek başarı raporlar.
Bu çalışmada IU X-Ray üzerinde, etiketin radyoloji raporundan (MeSH terimleri) türetildiği yaygın kurulumda,
metin ve füzyon modellerinin ~0.99 ROC-AUC başarısının bir **etiket sızıntısı** artefaktı olduğunu gösteriyoruz.
Eşleşmiş testte füzyon, metin-only modeli **geçmez** (ΔROC-AUC = −0.0001, p=0.96); görüntüsüz doğrusal bir metin
probu tek başına ROC-AUC 0.957'ye ulaşır. Gerçek tanısal sinyal yalnızca **image-only: ROC-AUC 0.779
[%95 GA 0.737–0.820]**'dur. Ayrıca sızıntısız bir **görüntü→rapor üretimi** ekseni kurup SacreBLEU/METEOR/ROUGE
ile değerlendiriyoruz. Bulgular, rapor-türevli etiketlerle multimodal CXR değerlendirmesinde sızıntı-farkında
protokolün gerekliliğini vurgular.

**Anahtar kelimeler:** göğüs röntgeni, multimodal öğrenme, etiket sızıntısı, radyoloji rapor üretimi, IU X-Ray.

---

## I. Giriş
- Problem: CXR'da multimodal (görüntü+metin) modeller ve raporlanan yüksek başarılar.
- Boşluk: etiket rapordan türetilip aynı rapor girdi verildiğinde **döngüsellik/sızıntı** riski; IU-özelinde
  bu nadiren açık bir tanı olarak ele alınıyor (bkz. §II).
- Katkılarımız:
  1. IU X-Ray + MeSH-binary kurulumunda sızıntıyı **kendi verimizde ablasyon ve eşleşmiş testle** teşhis.
  2. Dürüst, görüntü-tabanlı tanı temeli (image-only 0.779) + %95 GA + confusion.
  3. Sızıntısız **görüntü→rapor üretimi** ekseni (SacreBLEU/METEOR/ROUGE).
- Dürüstlük notu (metne yansıt): sızıntı-protokolü icadı değil, bilinen mekanizmanın yeni kurulumda gösterimi
  (Kapoor & Narayanan 2023; Shahid & Iqbal 2026). "İlk Türkçe CXR" iddiası yok (Model-SEY 2025).

## II. İlgili Çalışmalar
- **Rapor üretimi (RRG):** R2Gen (BLEU-4 0.165, ROUGE-L 0.371), R2GenCMN, PPKED, KiUT, CvT2DistilGPT2 (R2Gen-split).
- **Sızıntı/shortcut:** Geirhos 2020; Kapoor & Narayanan 2023; Zech 2018; DeGrave 2021; Oakden-Rayner 2020.
- **En yakın analog:** JMIR 2025 (e77482) — IU'da text ~0.98 vs görüntü ~0.84, sızıntıyı açık ele almıyor.
- **Meşru multimodal:** indication (istem gerekçesi) girdi olarak meşru; findings/impression değil (Shahid & Iqbal 2026).
- **Türkçe komşu iş:** Model-SEY (Diagnostics 2025), IHRAS, BioBERTurk. *(Tam liste: `LITERATUR.md`.)*

## III. Yöntem
- **Veri:** IU X-Ray (NLMCXR), frontal görüntü + rapor; binary etiket MeSH major'dan (`process_indiana.py`).
  train 2297 / val 493 / test 493. **[hasta-düzeyi bölme teyidi eklenecek — §sınırlamalar]**
- **Modeller (sınıflandırma):** image-only (EfficientNet-B0), text-only (ClinicalBERT), late fusion,
  cross-attention (ViT-B/16 + ClinicalBERT). **[hiperparametreler: lr, epoch, batch — configs/'ten doldur]**
- **Sızıntı analizi:** (a) görüntüsüz doğrusal TF-IDF+LogReg probu; (b) en ayırıcı top-K kelime redaksiyon
  ablasyonu; (c) eşleşmiş bootstrap AUROC testi (füzyon vs text vs image).
- **Rapor üretimi:** dondurulmuş DenseNet-121 → (i) 1-NN retrieval, (ii) Transformer decoder (3 katman, d=256).
- **Metrikler:** ROC-AUC/PR-AUC/Accuracy/Macro-F1 (+%95 GA: bootstrap 2000, Wilson); eşik VAL'de seçildi.
  Rapor: SacreBLEU (BLEU-1..4), METEOR, ROUGE-L.

## IV. Deneysel Sonuçlar
- **Tablo I (sınıflandırma):** `tablolar/classification_table.tex` — image-only 0.779 [0.737–0.820];
  text/fusion ~0.99 (sızıntı). **Şekil 1 (ROC):** `sekiller/fig_roc.png`. **Şekil 2 (confusion):** `fig_cm_image.png`.
- **Sızıntı kanıtı:** eşleşmiş test **füzyon − text = −0.0001 (p=0.96) → multimodal katkı yok**;
  text/fusion − image = +0.215 (p<0.001). Görüntüsüz prob 0.957. **Şekil 3 (ablasyon):** `fig_ablation.png`.
  **Tablo II (sızıntı):** `tablolar/leakage_table.tex`. **Prediction vs Rapor:** `sonuclar/PREDICTION_VS_RAPOR.md`.
- **Tablo III (rapor üretimi):** `tablolar/report_generation_table.tex` — decoder METEOR 0.237 / ROUGE-L 0.278;
  retrieval ≈ rastgele (şablonsallık). **Şekil 4 (RRG):** `fig_rrg.png`.

## V. Tartışma
- Füzyonun text'i geçmemesi = multimodal kazanç yok; "üstünlük" sızıntı kaynaklı.
- Ablasyon: sızıntı dağıtık/semantik (top-10 kelime yetmiyor) — rapor, etiketin türediği okumayı yansıtıyor.
- IU raporlarının şablonsallığı → BLEU yanıltıcı; klinik metrik (CheXbert-F1) gelecekte.
- **Sınırlamalar:** hasta-düzeyi bölme teyidi; küçük/from-scratch decoder; tek 6GB GPU; MeSH etiket gürültüsü;
  indication-only füzyon henüz sınanmadı.

## VI. Sonuç
Rapor-türevli etiketlerle multimodal CXR'da yüksek metin/füzyon skorları tanısal değil sızıntı işaretidir;
dürüst tanı image-only'dir. Sızıntısız değerlendirme (görüntü→tanı + görüntü→rapor) önerilir.

## Kaynaklar (çekirdek — tam liste `LITERATUR.md` §11)
Geirhos 2020; Kapoor & Narayanan 2023; Zech 2018; DeGrave 2021; Oakden-Rayner 2020; Shahid & Iqbal 2026;
Chen (R2Gen) 2020; Rajpurkar (CheXNet) 2017; Smit (CheXbert) 2020; Uçan (Model-SEY) 2025; Post (SacreBLEU) 2018.
