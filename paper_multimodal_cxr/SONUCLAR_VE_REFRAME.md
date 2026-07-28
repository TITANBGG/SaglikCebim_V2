# multimodal_cxr — Dürüst Sonuçlar, Etiket Sızıntısı ve Reframe

> Gerçek proje: `Staj2/multimodal_cxr` (IU X-Ray, FET'26, Firat Üniv., Danışman: Prof. Dr. Mehmet Kaya).
> Bu belge: (1) hesaplanmış sınıflandırma sonuçları, (2) **etiket sızıntısının sayısal kanıtı**,
> (3) danışman gereksinimlerine göre dürüst reframe, (4) eksik parça — **rapor üretimi** — planı.
> Kanıt üreten araç: [`leakage_analysis.py`](leakage_analysis.py) · çıktı: [`results/leakage_report.json`](results/leakage_report.json)

---

## 0. Tek cümle

Text/fusion modellerinin ~0.99 başarısı **tanı değil, etiket sızıntısı artefaktıdır**; dürüst tanı sinyali
**yalnızca image-only (ROC-AUC 0.779)**'dur. Danışmanın istediği çözüm zaten bu: sınıflandırmayı (görüntü→tanı)
ve rapor üretimini (görüntü→rapor, BLEU/ROUGE) **ayrı** kur — rapor **girdi** değil **çıktı** olsun.

---

## 1. Sınıflandırma sonuçları (test, n=493 · 187 normal / 306 anormal)

| Model | Görüntü Enc | Metin Enc | Füzyon | ROC-AUC | PR-AUC | Accuracy | Macro-F1 | Confusion `[[TN,FP],[FN,TP]]` | Eşik |
|---|---|---|---|:--:|:--:|:--:|:--:|:--:|:--:|
| **Image-only** | EfficientNet-B0 | — | — | **0.7793** | 0.8540 | 0.7099 | 0.6555 | `[[77,110],[33,273]]` | 0.15 |
| Text-only | — | ClinicalBERT | — | 0.9948 | 0.9967 | 0.9777 | 0.9763 | `[[181,6],[5,301]]` | 0.45 |
| Late Fusion | EfficientNet-B0 | ClinicalBERT | Concat+MLP | 0.9948 | 0.9972 | 0.9757 | 0.9741 | `[[180,7],[5,301]]` | 0.50 |
| Cross-Attention | ViT-B/16 | ClinicalBERT | Cross-Attn | 0.9927 | 0.9953 | 0.9716 | 0.9698 | `[[180,7],[7,299]]` | 0.10 |

**Kritik gözlem:** Füzyon, text-only'yi **geçmiyor** (üçü de ~0.99). Multimodal katkı olsaydı füzyon > her iki
tekil modaliteyi geçerdi. Geçmiyor çünkü text kanalı zaten etiketi neredeyse mükemmel "okuyor" → doygunluk.

---

## 2. Etiket sızıntısının kanıtı (label leakage)

### 2.1 Tanımsal (kod-düzeyi, tartışılmaz)
[`data/process_indiana.py`](../../masaüstü%20karışık/Staj2/multimodal_cxr/data/process_indiana.py) satır 99–120:

```
label      = 0 if all(mesh_major ∈ NORMAL_TERMS) else 1      # etiket = raporun MeSH özeti
report_text = Findings + Impression                          # girdi = AYNI raporun serbest metni
```

Etiket, girdi metninin **yapısal bir özetidir**. Model metni okuyup etiketi kopyalayabilir — tanı koymaz.

### 2.2 Ampirik (görüntüsüz doğrusal metin probu)
`leakage_analysis.py` — **hiçbir görüntü, ClinicalBERT veya derin öğrenme kullanmadan**, sadece
TF-IDF(1–2gram) + doğrusal lojistik regresyon (saf Python) rapor metninden etiketi tahmin ediyor:

| Metin-only model | ROC-AUC | Accuracy | Macro-F1 |
|---|:--:|:--:|:--:|
| Eğitimsiz leksik kural | — | 0.706 | 0.656 |
| **Doğrusal TF-IDF + LogReg (görüntüsüz)** | **0.9572** | 0.8783 | 0.8725 |
| ClinicalBERT (text-only) | 0.9948 | 0.9777 | 0.9763 |

**Doğrusal, öğrenmesi zayıf bir kelime-torbası modeli bile ROC-AUC 0.957'ye ulaşıyor** — image-only'nin
(0.779) çok üstünde. Probun "normal" yönündeki en ayırıcı kelimeleri: **clear, normal, no, acute
cardiopulmonary, lungs are clear** → model **raporun kendi sonucunu** okuyor.

### 2.3 Redaksiyon ablasyonu (literatürün "zorunlu" dediği deney — **tamamlandı**)
En ayırıcı top-K kelimeyi metinden **silip** doğrusal probu yeniden eğitince test ROC-AUC:

| Silinen top-K kelime | 0 | 10 | 25 | 50 | 100 | 200 |
|---|:--:|:--:|:--:|:--:|:--:|:--:|
| **ROC-AUC** | 0.957 | **0.959** | 0.944 | 0.908 | 0.826 | 0.736 |

**Bulgu: sızıntı DAĞITIK / SEMANTİK.** En ayırıcı **top-10 kelimeyi silmek AUROC'u düşürmüyor** (hatta
0.959); ancak ~200 kelime silinince image-only seviyesine (0.736) iniyor. Yani etiket birkaç anahtar kelimede
değil, **raporun geneline gömülü** — çünkü tüm rapor, MeSH etiketinin türetildiği aynı radyolojik okumayı
yansıtır. Bu, en yakın literatür analoğu **arXiv:2607.13800**'ün *"hedef-terim maskeleme AUROC'u yalnız ~0.005
düşürür → sızıntı semantik"* bulgusuyla **aynı desendedir**. Retorik değil, **kendi verimizde deneyle** kanıt.

### 2.4 Sonuç
- **Gerçek tanı sinyali = image-only: ROC-AUC 0.779 / Accuracy 0.710.**
- Text-only ve fusion 0.99, tanı başarısı **değil**, sızıntı üst-sınırıdır.
- Füzyon-katkı kanıtı: text-only 0.9948 ≈ late-fusion 0.9948 → görüntü, sızmış metnin üzerine ~**sıfır** katkı.
- İkincil not: çalışma-düzeyi train↔test örtüşmesi **0**; ama hasta-düzeyi bölme teyit edilmeli (§6.6).

---

## 3. Danışman gereksinimlerine dürüst eşleme

Danışman: *"Sınıflandırma ayrı, LLM/rapor ayrı test edilsin."* Bu, sızıntısız çerçevenin ta kendisi:

| Eksen | Görev | Girdi → Çıktı | Metrikler | Durum |
|---|---|---|---|---|
| **1 — Sınıflandırma** | Tanı | **görüntü** → normal/anormal | Accuracy, F1, **Confusion**, ROC-AUC (+%95 GA) | ✅ Hesaplı (image-only gerçek sayı) |
| **2 — Rapor üretimi** | Raporlama | **görüntü** → rapor metni | **SacreBLEU, METEOR, ROUGE-L** (+CheXbert-F1) | ❌ **YOK — kurulacak** |

- Eksen 1'de text/fusion satırları ya **çıkarılır** ya da açık **"sızıntı — tanısal iddia değildir"** dipnotuyla
  verilir; birincil tanısal sonuç **image-only**'dir.
- Eksen 2, raporu **çıktı** olarak ürettiği için **sızıntısız** ve danışmanın asıl istediği kısım.

---

## 4. Rapor üretimi ekseni (görüntü→rapor) — **KURULDU, gerçek sayılar**

Danışmanın istediği **sızıntısız** ikinci eksen. Rapor burada **çıktı/referans** (sınıflandırmadaki gibi girdi
değil). Kod: [`report_gen/`](report_gen/) — dondurulmuş DenseNet-121 (ImageNet, CheXNet-omurgası) özellikleri
üzerine iki model, RTX 3060 6GB'da eğitildi. Metrikler: **SacreBLEU 2.6 / nltk-METEOR / rouge_score**.

**Sonuçlar (IU X-Ray test, n=493; hedef=Findings+Impression):**

| Model | BLEU-1 | BLEU-2 | BLEU-3 | BLEU-4 | METEOR | ROUGE-L |
|---|:--:|:--:|:--:|:--:|:--:|:--:|
| En sık rapor (alt-sınır) | 0.217 | 0.120 | 0.066 | 0.044 | 0.153 | 0.226 |
| Rastgele eğitim raporu | 0.334 | 0.197 | 0.126 | 0.086 | 0.203 | 0.230 |
| **1-NN retrieval** (görüntü→rapor) | **0.338** | **0.202** | **0.130** | **0.088** | 0.216 | 0.247 |
| **Eğitilmiş decoder** (bizim, 4.27M) | 0.312 | 0.164 | 0.099 | 0.063 | **0.237** | **0.278** |
| _R2Gen (lit., R2Gen-split\*)_ | _0.470_ | _0.304_ | _0.219_ | _0.165_ | _0.187_ | _0.371_ |

**Dürüst yorumlar:**
- **Eğitilmiş decoder** retrieval'i **METEOR (0.237) ve ROUGE-L (0.278)**'de geçiyor; **BLEU-4**'te geride
  (0.063 vs 0.088) — retrieval gerçek raporu birebir kopyaladığı için n-gram örtüşmesi yüksek. Bilinen RRG deseni.
- **Retrieval ≈ rastgele** (BLEU-4 0.088 vs 0.086) → IU X-Ray raporları **aşırı şablonsal**; yüksek BLEU
  görüntü anlamasından değil, şablon tekrarından. Bu, literatürün "BLEU yanıltıcı" uyarısını **kendi verimizde
  gösteren** dürüst bir bulgu (→ klinik metrik gerekçesi).
- \*Literatür satırı **farklı split** (findings-only, ~590 test, R2Gen); **doğrudan kıyas değil**, ölçek referansı.
  Bizim decoder kaynak-kısıtlı (from-scratch, dondurulmuş ImageNet encoder, beam yok) → düşük ama dürüst taban.

**Geliştirme yolu (opsiyonel):** beam search, CXR-ön-eğitimli encoder (CheXzero/ConVIRT), findings-only+R2Gen
split (kıyas için), CheXbert-F1 klinik metrik. **Türkçe opsiyon:** referansları bir kez Türkçe'ye çevir → Türkçe
hasta-yönelimli üretim (katkının dil ekseni).

Çıktılar: [`report_gen/results/retrieval_baseline.json`](report_gen/results/retrieval_baseline.json),
[`report_gen/results/trained_decoder.json`](report_gen/results/trained_decoder.json); tablo:
[`tables/report_generation_table.tex`](tables/report_generation_table.tex).

---

## 5. Önerilen makale çerçevesi (literatür-güncellemeli, dürüst)

> Tam gerekçe ve atıflar: [`docs/LITERATUR_MULTIMODAL_CXR.md`](../docs/LITERATUR_MULTIMODAL_CXR.md) (7-açı tarama, hakem-revizyonlu).

**Başlık fikri:** *"IU X-Ray'de Multimodal Göğüs Röntgeni: MeSH-Türevi Etiketlerde Sızıntı Kaynaklı
Yanıltıcı Füzyon Kazanımlarının Kendi Verisinde Teşhisi."*

### ⚠️ İki öncelik iddiası KAPANDI (literatür):
- **"İlk Türkçe CXR rapor üretimi" → KAPALI.** **Model-SEY** (Uçan, **Kaya**, Kaya — Diagnostics 2025;
  aynı IU X-Ray + Elazığ Fethi Sekin + Swin+cosmosGPT; BLEU-1 0.6412). Danışmanımız Prof. Kaya bu işin
  ortak yazarı — yani grup bu alanda zaten yayınlı. Öncelik/yenilik iddiası yapılamaz.
- **"Sızıntı-farkında protokolü icat ettik" → KAPALI.** arXiv:2607.13800 (2026) indication-vs-findings
  ayrımı + hedef-terim maskeleme + füzyon tasarımını zaten yayınladı (ReXGradient verisinde;
  full-report AUROC 0.979 vs image 0.69 vs meşru indication+image 0.78 — **bizim 0.995/0.779 ile aynı yönde**).

### Dürüst katkı (icat değil, UYGULAMA + kendi-veri kanıtı):
1. **Bilinen sızıntı mekanizmasının yeni kurulumda gösterimi:** IU X-Ray + MeSH-binary etiket + düşük-kaynaklı
   Türkçe ortamda, **kendi verimizde ablasyonla** ilk kez belgeleme. (En yakın analog JMIR 2025/e77482 bunu
   açık bir tanı olarak ele almamış — IU-özelinde boşluk.)
2. **Füzyon-katkı kanıtı (ekstra eğitim gerekmez):** text-only 0.995 = late-fusion 0.995 → görüntü, sızmış
   metnin üzerine **sıfır** katkı. Bu tek başına güçlü bir sızıntı kanıtı.
3. **Dürüst görüntü-tabanlı tanı** (image-only 0.779) + GradCAM + %95 GA (DeLong).
4. **Sızıntısız görüntü→rapor üretimi** ekseni (SacreBLEU/METEOR/ROUGE + CheXbert-F1) — danışman isteği.
5. *(Opsiyonel)* Türkçe **hasta-yönelimli (lay-language)** rapor — Model-SEY klinik üslupta üretir, bu farklı eksen.

### Venue (literatür revizyonu):
- **Birincil hedef: teyitli-indeksli venue** — **TIPTEKNO** (tıbbi görüntüleme, tematik en isabetli) / **SIU** /
  **UBMK** (hepsi IEEE Xplore+Scopus/WoS teyitli). **FET'26** yalnızca 1 Şubat 2026 son tarihi zorluyorsa ve
  "indeksleme garanti değil" riski kabul ediliyorsa (FET ev sahibi Bahreyn Üniv., indeks yalnız *iddia*).
- **Sonra SCI-E:** dış doğrulama (MIMIC-CXR) + ≥1 RRG baseline + ablasyonlar → **IEEE Access** (öncelik),
  sonra Diagnostics/Bioengineering. **Q1 (TMI/MedIA) bu donanımla hedeflenmez.**

---

## 6. Sıradaki adımlar (literatür "zorunlu ön-koşul"larıyla)

**Tamamlanan:**
1. ✅ Sızıntı kanıtı (`leakage_analysis.py`, doğrusal prob 0.957).
2. ✅ Dürüst sınıflandırma tabloları + LaTeX (`tables/`).
3. ✅ Literatür taraması ([`docs/LITERATUR_MULTIMODAL_CXR.md`](../docs/LITERATUR_MULTIMODAL_CXR.md)).

**Submission öncesi ZORUNLU (hakem C/J — merkez iddiayı retorikten kanıta taşır):**
4. ✅ **MeSH-redaksiyon ablasyonu — TAMAM** (§2.3): dağıtık/semantik sızıntı kanıtlandı (top-10 sil→etkisiz,
   top-200 sil→0.736). Kendi verimizde deneyle gösterildi.
5. ✅ **Füzyon-katkı testi — TAMAM** (§2.4): text-only ≈ late-fusion → görüntü sıfır katkı.
6. ⬜ **Hasta-düzeyi split doğrulaması** (§8.2 lit): çalışma-düzeyi örtüşme 0 (ölçtük); ama IU'da hasta başına
   çok görüntü olabilir — hasta-düzeyi bölme teyit/düzelt. **Etiket türetme kuralını** operasyonel tanımla.

**GPU'da tamamlanan:**
7. ✅ **Rapor-üretimi ekseni — TAMAM** (§4): retrieval + eğitilmiş decoder, gerçek SacreBLEU/METEOR/ROUGE.

**GPU'da tamamlanan (ek):**
8. ✅ **%95 GA + eşleşmiş test — TAMAM** ([`classification_ci/`](classification_ci/)): 4 model örnek-bazlı
   yeniden değerlendirildi (rapor edilen AUROC'lar **birebir doğrulandı**), bootstrap/Wilson %95 GA hesaplandı,
   eşleşmiş test **füzyon=text (Δ=−0.0001, p=0.96 → multimodal katki YOK)** gösterdi.
9. ✅ **Prediction vs Rapor — TAMAM** (`classification_ci/PREDICTION_VS_RAPOR.md`).
10. ✅ **Hoca sunum paketi — TAMAM**: [`HOCA_METRIK_PAKETI.md`](HOCA_METRIK_PAKETI.md) (mailin her maddesine karşılık).

**Kalan (opsiyonel/genişletme):**
11. ⬜ Hasta-düzeyi bölme teyidi + etiket kuralı operasyonel tanımı.
12. ⬜ Indication-only füzyon; RRG geliştirme (beam + CXR-ön-eğitimli encoder + CheXbert-F1); Türkçe üretim.
13. ✅ Tablolar hazır: T1 sınıflandırma (GA'lı) + confusion + sızıntı + ablasyon, T2 rapor üretimi (`tables/`).
