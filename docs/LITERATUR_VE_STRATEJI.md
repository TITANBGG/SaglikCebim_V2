# SağlıkCebim — Literatür Taraması & Yayın Stratejisi

> Danışman gereksinimlerine (sınıflandırma + rapor AYRI; accuracy/F1/confusion + BLEU/METEOR/ROUGE;
> literatür; aynı-veri karşılaştırması; görüntü mutlaka; ayrı tablolar; makale/bildiri/SCI kararı) göre.
> 7-ajanlı araştırma+kritik workflow çıktısı (web-kaynaklı, adversaryal doğrulandı).
> İlgili: [`MAKALE_YOL_HARITASI.md`](MAKALE_YOL_HARITASI.md)

---

## 0. Yönetici özeti

Makale danışmanın istediği gibi **iki ayrı eksen** üzerine kurulur ve ayrı test edilir:
1. **Sınıflandırma** — NIH ChestX-ray14, 14-sınıf multi-label (DenseNet-121/CheXNet + GradCAM)
2. **Rapor üretimi** — **IU X-Ray** (Indiana) üzerinde image→Türkçe hasta-yönelimli rapor

**İki eksen aynı veriyle yapılamaz:** NIH ChestX-ray14'te **serbest-metin rapor yok** (sadece 14 NLP-türetilmiş
etiket) → BLEU/METEOR/ROUGE için **IU X-Ray şart**.

**Katkı algoritmik yenilik DEĞİL** — dil + uygulama + entegrasyon: *"ilk entegre Türkçe hasta-yönelimli
CXR pipeline'ı"* (mütevazı çerçeve; "boşluk/ilk" iddiası değil — İngilizce rapor-sadeleştirme literatürü var).

**Venue: önce bildiri (UBMK/SIU), sonra koşullu SCI-E.** Şu an SCI-hazır değil (ağırlık kayıp, yerelde verinin
~%4'ü, rapor referansı yok, güçlü rakipler zaten SCI-E'de).

---

## 1. Sınıflandırma ekseni (NIH ChestX-ray14)

### Protokol (hakem bunu kontrol eder)
- **HASTA-DÜZEYİ (patient-wise) split ZORUNLU** — `Data_Entry_2017.csv`'deki Patient ID ile; hasta başına
  ~3.6 görüntü var, rastgele bölme **veri sızıntısı** yaratır (AUROC yapay yükselir). Bu CheXNet'in bilinen kusuru.
- **Resmi NIH split** (train+val ~86.524 / test ~25.596). Hangi rejimin kullanıldığı (Wang resmi vs CheXNet
  rastgele) açıkça yazılmalı — **ikisi doğrudan karşılaştırılamaz.**
- **Eşik protokolü:** her sınıf için F1'i maksimize eden eşik **yalnızca VALIDATION'da** seçilir, sabit eşikle
  **TEST'te** raporlanır (aynı sette seçip raporlamak = sızıntı).

### Metrikler & tablolar (danışmanın "ayrı tablo" isteği)
- **BİRİNCİL:** 14 sınıf per-class AUROC + macro AUROC, **her değer %95 GA** (DeLong/bootstrap). Literatür
  karşılaştırması sadece bunun üzerinden.
- **İKİNCİL (danışman isteği):** per-class F1, sensitivity, specificity + **her sınıfın test-seti pozitif
  support sayısı**. Support < ~10-20 olan sınıflar (alt-kümede Hernia, Pneumonia) "güvenilir değerlendirilemez"
  işaretlenir.
- **Confusion matrix:** multi-label'da tek 14×14 **anlamsız** → her sınıf için ayrı **2×2** (TP/FP/FN/TN).

### Gerçekçi hedef bant
| Split rejimi | Mean AUROC | Not |
|---|---|---|
| **Resmi hasta-düzeyi (BİZİM hedefimiz)** | **~0.80–0.81** | Guendel 2018 ~0.807, Baltruschat 2019 ~0.806; Wang baseline ~0.738 |
| Rastgele split (kıyaslanamaz, dipnot) | 0.841 | CheXNet/Rajpurkar — kendi bölmesi; hedef DEĞİL |
| **Yerel alt-küme (~%4, 4271 görüntü)** | **0.70–0.78 (kararsız)** | Nadir sınıflar tanımsız; "kaynak-kısıtlı" etiketiyle |

### Zorunlu sınırlamalar
- **Etiket gürültüsü:** ChestX-ray14 etiketleri NLP ile madenlenmiş (~%90 doğruluk); Oakden-Rayner'ın
  "Pneumothorax + göğüs tüpü shortcut" eleştirisi (standart hakem itirazı).
- Alt-küme sonucu tam-set literatürüyle **"yarışıyor" sunulmaz.**

---

## 2. Rapor üretimi ekseni (IU X-Ray)

- **Veri:** IU X-Ray (Indiana/Open-i) — ~7.470 görüntü, ~3.955 gerçek rapor (Findings+Impression), açık lisans,
  credentialing yok, 6GB'a uyar. MIMIC-CXR atlanır. **NIH rapor için kullanılamaz.**
- **Split:** kanonik split **YOK** → **R2Gen split'i** (fiili standart) benimsenir; split-duyarlılığı sınırlama olarak yazılır.
- **Mimari:** image encoder (DenseNet/Swin) + Türkçe LLM decoder (CosmosGPT/Trendyol/Turkcell). Model-SEY yolu kanıtlı.

### İki ayrı tablo
- **Leksik:** SacreBLEU (BLEU-1..4), METEOR, ROUGE-L (+ CIDEr-D ikincil, BERTScore). **EN ve TR AYRI tablolarda**
  (aynı eksende değil — yan yana kıyas yok).
- **Klinik (modern RRG standardı):** CheXbert-F1 / RadGraph-F1 (+ opsiyonel LLM-as-judge). BLEU "var" ile "yok"a
  benzer skor verdiği için **şart**.
- **Türkçe klinik-F1 protokolü:** metin-çeviri değil **etiket-eşleme** — Türkçe rapordan 14 bulgu etiketi çıkar
  → İngilizce referans etiketleriyle F1; alt-örneklemde radyolog manuel doğrulama (kappa).

### Karşılaştırma landmark'ları (IU X-Ray)
R2Gen (BLEU-4 0.165, ROUGE-L 0.371), R2GenCMN (0.170), PPKED (0.168), CoAtt (0.154) + güncel: CvT2DistilGPT2,
R2GenGPT, XProNet, KiUT, METransformer. Türkçe öncül: **Model-SEY** (BLEU-1 0.6412, BLEU-4 0.3716) — yüksek BLEU
çeviri-şablon tekrarlılığından; bire bir kıyaslanamaz.

---

## 3. Katkı (dürüst çerçeve)

Bileşenler off-the-shelf (DenseNet/CheXNet, GradCAM, transformer decoder). Savunulabilir katkılar:
1. **Türkçe hasta-yönelimli CXR açıklaması** — İngilizce'de lay-language rapor-sadeleştirme literatürü VAR;
   katkımız bunun **Türkçe'ye + entegre pipeline'a** uygulanması ("ilk/boşluk" değil).
2. **Entegre Türkçe multimodal paket:** 14-sınıf sınıflandırma + GradCAM + Türkçe rapor tek sistemde
   (IHRAS İngilizce entegre; Model-SEY sınıflandırma/GradCAM'siz Türkçe rapor).
3. **Güvenlik/doğrulama katmanı** — *gerçekten uygulanıp değerlendirilirse* mütevazı ama gerçek katkı
   (sadece tarif edilirse katkı sayılmaz).

Doğrudan atıf verilecek rakipler: **IHRAS, Model-SEY, BioBERTurk, TurkMedNLI** + İngilizce rapor-sadeleştirme literatürü.

---

## 4. Venue kararı

**Önce hakemli bildiri (UBMK / IEEE SIU** — Scopus/WoS/IEEE Xplore), sonra güçlendirilmiş SCI-E.

- **Neden şimdi SCI değil:** güçlü rakipler zaten SCI-E'de (delta dar); ağırlık kayıp; yerelde verinin %4'ü;
  rapor referansı yok; tek 6GB GPU.
- **Bildiri için ulaşılabilir:** ayrı tablolar + resmi-split dürüst karşılaştırma (~0.80-0.81) + GradCAM örnekleri
  + Türkçe hasta-yönelimli + güvenlik katmanı.
- **SCI-E yolu:** tam ChestX-ray14 (resmi split, GA) retrain + rapor-referans titizliği + güvenlik değerlendirmesi
  → Diagnostics / Applied Sciences / IEEE Access; Model-SEY & IHRAS'tan açık farklılaşma.

---

## 5. Sıradaki adımlar

1. **KARAR:** Tam ChestX-ray14 (112.120, ~45GB, ücretsiz) indir **vs** alt-küme + sınırlama. SCI istiyorsan tam set şart.
2. Sınıflandırmayı **yeniden eğit** (ağırlık kayıp): DenseNet-121 ImageNet-pretrained, hasta-düzeyi resmi split,
   pos_weight/focal loss, AMP + gradient accumulation, 224×224, sabit seed/split dosyası.
3. Sınıflandırma eval: per-class+mean AUROC+%95 GA · per-class F1/sens/spec+support · 14×(2×2) confusion · eşik VAL'de.
4. Sınırlama metni: etiket gürültüsü + split rejimi + GA.
5. IU X-Ray indir, R2Gen split, encoder + Türkçe LLM decoder.
6. IU X-Ray referanslarını **bir kez** Türkçe'ye çevir (DeepL + radyolog revizyonu) → sabit referans.
7. Rapor eval: SacreBLEU/METEOR/ROUGE-L (EN|TR ayrı) + CheXbert-F1 (etiket-eşleme) + kappa doğrulama.
8. İngilizce rapor-sadeleştirme literatürünü tara + atıf; katkıyı "Türkçe'ye uygulama" olarak konumla.
9. GradCAM nitel örnekleri.
10. Güvenlik/doğrulama katmanını **gerçekten uygula + değerlendir**.
11. **Üç tablo:** T1 sınıflandırma (AUROC+GA+support+F1+2×2), T2 rapor leksik (EN | TR ayrı), T3 rapor klinik.
12. UBMK/SIU bildiri taslağı.
13. Sonra SCI-E: tam-set retrain + rapor titizliği + güvenlik.

---

## 6. Açık kararlar (senin vermen gerekenler)

| Karar | Seçenek | Etki |
|---|---|---|
| **Tam set mi alt-küme mi?** | Tam (SCI mümkün, ~45GB indir) / alt-küme (yalnızca bildiri) | Tüm venue stratejisini belirler |
| **İlk hedef venue?** | Önce bildiri (öneri) / doğrudan SCI-E | Titizlik seviyesi |
| **Rapor ekseni dahil mi?** | İki eksen tam / ilk bildiri sadece sınıflandırma+GradCAM | Emek (IU X-Ray + çeviri + Türkçe klinik-F1) |
| **Radyolog erişimi?** | Var / yok | Türkçe referans çevirisi + kappa doğrulama kalitesi |
| **Türkçe LLM decoder?** | CosmosGPT / Trendyol / Turkcell | Model-SEY'den farklılaşma |
| **Güvenlik katmanı uygulanacak mı?** | Evet / hayır | Katkı sayılması için implement+eval şart |
| **Donanım?** | RTX 3060 6GB (birkaç gün) / bulut GPU | Tam-set fizibilitesi |
