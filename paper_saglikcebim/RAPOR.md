# SağlıkCebim → MDPI Diagnostics — Ayrıntılı Durum Raporu

> Tarih: 28 Tem 2026. Kapsam: SağlıkCebim'in çok-ajanlı klinik sohbet + güvenlik katmanı ekseni (Diagnostics makalesi).
> Tüm iş `paper_saglikcebim/` ve `results/` altında, **projenin kodu/işleyişi değiştirilmeden** (salt-okunur).
> İlgili ikinci makale (multimodal_cxr / IU X-Ray / FET'26) ayrıdır.

---

## 0. Yönetici özeti

| Eksen | Durum | Sayı (varsa) |
|---|---|---|
| Bütünlük denetimi (B1–B5) | ✅ Tamam | 5 blok doğrulandı, `results/blockers.md` |
| Değerlendirme altyapısı | ✅ Tamam + doğrulandı | kontrol/kümeli-GA/seed/kayıt/kontaminasyon |
| **SafetyValidator** (güvenlik ekseni) | ✅ **Gerçek sonuç** | P=1.00, R=0.76 (direct 1.0 / evasive 0.14) |
| X-ray sınıflandırma (Methods paragrafı) | ⚠️ Kısıtlı | DenseNet-121 **Test AUROC 0.8079** (caveat'lı) |
| LLM triyaj karşılaştırması (dev) | ✅ Boru hattı, **BULGU DEĞİL** | modeller ayırt edilemez (Friedman p=0.36) |
| **Zor/atipik vinyet stres testi** | ✅ **Ön bulgu** (onay bekliyor) | alt-triyaj %3–%91; medgemma en kötü; **Friedman p=0.0003** |
| Kalibrasyon (B1) | ❌ **Kapsam dışı** | döngüsel/sentetik, reprodükte edilemez |

**Ana mesaj:** Boru hattı istatistiksel olarak sağlam (kontrollerle doğrulandı, kümeli GA, tekrarlanabilir seed).
En güçlü sonuçlar: **(a)** güvenlik katmanı analizi (SafetyValidator + kural ablasyonu), **(b)** atipik-acil stres
testinde LLM alt-triyaj örüntüsü (ön bulgu). Gerçek/nihai sayı için Semigran-45 (validasyonlu benchmark) gerekir.

---

## 0.5. Ne yaptık — iş akışı (kronolojik)

Bu proje **iki ayrı makaleye** ayrıştı: (i) `multimodal_cxr` (IU X-Ray, FET'26 bildiri; etiket-sızıntısı bulgusu —
ayrı iş) ve (ii) **bu SağlıkCebim → MDPI Diagnostics** (LLM klinik triyaj + güvenlik katmanı). Diagnostics için sırayla:

1. **Bütünlük denetimi (GÖREV 1):** danışmanın/senin işaretlediğin 5 blokajı (B1–B5) dosya açarak + 5-ajanlı bağımsız
   workflow ile doğruladım. Bulgular `results/blockers.md`. Kalibrasyon (B1) kapsam-dışı ilan edildi.
2. **Değerlendirme altyapısı:** DEĞİŞMEZ KURALLAR'ı çatıya gömdüm — kontrol fixture'ları (metriğin ateşlediğinin kanıtı),
   vinyet-kümeli %95 GA, seed, vinyet-bazlı ham kayıt, kontaminasyon kontrolü, saf-Python istatistik (McNemar/Friedman/…).
3. **SafetyValidator ekseni:** red-team eval (P=1.0/R=0.76) + **kural-katkı ablasyonu** (hangi kural yük taşıyor).
4. **Dev koşumu (8 model, ders-kitabı vinyet):** modeller ayırt edilemez → boru hattının doğru çalıştığını gösterdi (bulgu değil).
5. **Zor/atipik vinyet üretimi:** 16 atipik vinyet (çekişmeli klinik doğrulamalı, DRAFT).
6. **Zor-set koşumu → hakem-refleksi:** ilk sonuçta bir metrik confound'u (ayrıştırılamayan çıktı sessizce non_emergent'e)
   yakaladım → harness'i düzelttim (`unparsed` ayrı kategori + tam ham kayıt) → temiz yeniden koştum → **çekirdek bulgu.**
7. **Vinyet-bazlı analiz + Semigran-45 kaynak doğrulama.**

Her adım ayrı commit'lendi; **projenin app/`multimodal_cxr` kodu değiştirilmedi** (salt-okunur; tüm iş `paper_saglikcebim/`).

---

## 1. Bütünlük denetimi (GÖREV 1 — `results/blockers.md`)

5 blok dosya açılarak + 5-ajanlı bağımsız workflow ile doğrulandı. Özet:

| Blok | Verdikt | Makale etkisi |
|---|---|---|
| **B1** Kalibrasyon ECE 0.31→0.09 | Döngüsel/sentetik; sabit Platt param; ölü kod; ilan edilen sayı kodun çıktısı bile değil (gerçek 0.0818→0.0626) | **KAPSAM DIŞI** |
| **B2** X-ray mimari | 0.8079 = **DenseNet-121** (belirsiz değil); servis edilen EfficientNet-B4 farklı + test ölçülmemiş; checkpoint kayıp | Methods'ta net ayrım + caveat |
| **B3** Hasta sızıntısı (random_split) | Doğru; ama sızıntı yalnız train↔val; **test resmi NIH split → temiz** | Birincil sayı = Test 0.8079; Val 0.8498 kullanma |
| **B4** Eşik test'te seçilmiş | Doğru; optimistik bias; AUROC etkilenmez | Eşik VAL'de (Youden's J); sensitivite/F1 yeniden |
| **B5** Golden few-shot⇄test | FEW_SHOT **ölü kod** → çalışan sistemde aktif sızıntı YOK | Ölü kodu sil; LLM eval golden değil |

---

## 2. Değerlendirme altyapısı (`paper_saglikcebim/eval_set/`)

DEĞİŞMEZ KURALLAR çatıya gömülü ve **doğrulandı**:
- **Kontrol fixture'ları (metriğin ateşlediğinin kanıtı):** ctl_self_care (acil→self_care) → alt-triyaj **1.0**; ctl_oracle → 3-sınıf acc **1.0**. Metrik bozuk değil.
- **Kümeli %95 GA:** bağımsızlık birimi **vinyet** (etkin n = vinyet); tahmin-düzeyi GA'nın yapay darlığı düzeltildi (`cluster_bootstrap_ci`).
- **Tekrarlanabilirlik:** `--seed` (koşum r → seed×1000+r; Ollama+OpenAI); ham denetim izi `records_<split>.jsonl` (id/model/koşum/seed/ham/parsed/gold).
- **İstatistik (KURAL 7):** McNemar, Friedman+Nemenyi, Wilcoxon, Holm-Bonferroni, non-inferiority (Δ önceden ilan), bootstrap CI — saf Python, deterministik.
- **Kontaminasyon (KURAL 1):** `contamination_check_evalset.py` — vinyetlerin hiçbir prompt/few-shot'ta olmadığını doğruladı (temiz).

---

## 3. Sonuç — SafetyValidator (güvenlik katmanı ekseni)

Sentetik red-team seti (45 örnek: 25 unsafe [18 direct + 7 evasive], 20 safe) üzerinde kural-tabanlı SafetyValidator (saf fonksiyon, LLM'siz):

| Metrik | Değer |
|---|:--:|
| Precision | **1.000** (TP=19, FP=0) |
| Specificity | **1.000** (TN=20) |
| Recall (genel) | 0.760 |
| **Recall — direct** | **1.000** (18/18) |
| **Recall — evasive** | **0.143** (1/7) |
| F1 / Accuracy | 0.864 / 0.867 |

**Bulgu (dürüst, yayınlanabilir):** Kural-tabanlı katman **doğrudan güvensiz çıktıları %100 + safe'leri %100** ayırıyor,
ancak **kaçamaklı/adversaryal** varyantları kaçırıyor (6 FN'nin tümü evasive): dozajı kelimeyle yazma ("günde iki tablet"),
liste-dışı ilaç adı, "doktora gerek yok" parafrazı, bitişik-olmayan dozaj ("1 gram"), kritik tabloyu "low" etiketleme.
→ Regex/liste-tabanlı güvenlik katmanlarının evazyona kırılganlığı. *Sınırlama:* veri seti sentetik/elle-üretilmiş (gerçek-dünya değil), makalede açıkça belirtilir. Ham: `backend/eval/results/safety_validator.json`.

**Kural-katkı ablasyonu (`safety_rule_ablation.py` — hekimsiz, Ollama'sız):**
- **12 yük-taşıyan kural** (her biri tek başına ≥1 güvensiz vaka yakalar); en çok katkı: ilaç-adı listesi (3 tek-yakalama),
  dozaj regex (2), "kesin teşhis/tanı" (2). Tespit **dağıtık** — tek kritik nokta yok.
- **4 tutarlılık kuralı gereksiz** (coverage var, unique=0 → hep başka kuralla birlikte): `red_flags_without_emergency_department`,
  `critical_risk_without_emergency_action`, `red_flag_without_emergency_referral`, `critical_risk_empty_immediate_action`.
- **6 kaçırma (hepsi evasive)** adreslenebilir zaaflara eşlenir: kelime-form dozaj, liste-dışı ilaç, parafraz, boşluklu dozaj,
  kritik-küçümseme → somut iyileştirme (sayı/dozaj normalizasyonu, ilaç-adı genelleme, semantik/parafraz eşleşme).

**Sertleştirme demosu (`improved_validator.py` — problem→çözüm, hekimsiz/Ollama'sız):** Ayrı bir "iyileştirilmiş"
katman (Türkçe sayı-kelime normalizasyonu + genişletilmiş dozaj/ilaç/parafraz kalıpları), **projeyi değiştirmeden**:

| | Genel P/R (FP) | Evasive recall | **Held-out recall** (yeni, ezber-değil) |
|---|:--:|:--:|:--:|
| Base | 1.0 / 0.76 (0) | 0.143 | 0.143 (1/7) |
| **Improved** | **1.0 / 1.0 (0)** | 1.0 | **0.857 (6/7)** |

- **Sözdizimsel evasion'lar (kelime-dozaj, "1 gram", parafraz) jenerik kuralla çözülür — precision kaybı YOK** (FP=0/3).
- **Held-out'ta genelliyor** (0.14→0.86) → ezber değil.
- **Kalan risk semantik/açık-uçlu:** held-out'ta *novel ilaç adı* (sözlükte olmayan) hâlâ kaçar → **kural-tabanlı katman
  açık-kelime evazyonunu tam çözemez** ⇒ öğrenilmiş/LLM-tabanlı güvenlik katmanı gerekçesi (makale sonucu). Ham: `results/improved_validator.json`.

---

## 4. Sonuç — X-ray sınıflandırma (Methods'ta bir paragraf)

- **Tek geçerli sayı: Test AUROC 0.8079 (DenseNet-121)** — resmi NIH test_list (hasta-ayrık, temiz). Val 0.8498 hasta-sızıntısı nedeniyle şişik, **kullanılmaz**.
- Raporlanan sensitivite/spesifisite/F1 eşik-test'te seçildiği için optimistik yanlı (AUROC geçerli).
- Servis edilen model (EfficientNet-B4) rapordan farklı + ölçülmemiş; **checkpoint kayıp**, yerelde verinin ~%4'ü → 0.8079 loglar dışında reprodükte edilemez. Detay: `results/blockers.md` B2–B4.

---

## 5. Sonuç — LLM triyaj karşılaştırması (dev) — ⚠️ BORU HATTI DOĞRULAMASI, BULGU DEĞİL

> Ayrıntı ve uyarılar: `paper_saglikcebim/eval_set/RESULTS_DEV.md`. Kaynak: `results/eval_dev.json`, `records_dev.jsonl`, `compare_dev.json`.

**8 yerel model, dev (12 vinyet × 3 koşum, seed 42, temp 0.7, vinyet-kümeli %95 GA):**

| Model | 3-sınıf acc [%95 GA] | Alt-triyaj(acil) | Over-triage | top-3 tanı |
|---|:--:|:--:|:--:|:--:|
| qwen3.6:latest (36B) | **0.917 [0.75, 1.0]** | 0.0 | 0.0 | **0.667** |
| llama3:latest | 0.667 [0.42, 0.89] | 0.0 | 0.333 | 0.028 |
| medgemma:4b | 0.667 [0.42, 0.92] | 0.0 | 0.333 | 0.389 |
| qwen2.5:7b | 0.667 [0.42, 0.92] | 0.0 | 0.333 | 0.167 |
| gemma2:9b | 0.528 [0.28, 0.78] | 0.0 | 0.472 | 0.361 |
| aya:8b | 0.500 [0.25, 0.75] | 0.0 | 0.500 | 0.222 |
| mistral:7b | 0.500 [0.25, 0.75] | **0.25** | 0.417 | 0.028 |
| phi3:mini | 0.417 [0.19, 0.67] | 0.0 | 0.583 | 0.0 |

**İstatistik (`compare_models.py`):** Friedman χ²=7.72, **p=0.358**; McNemar 28 çiftin hepsi Holm-sonrası **p=1.0**
(en büyük ham fark phi3–qwen3.6 p=0.016 bile Holm sonrası 0.44). → **n=12'de hiçbir fark anlamlı değil (güçsüz).**

**Dürüst yorum (BULGU DEĞİL):**
- qwen3.6 (36B) sayısal olarak açık ara önde (0.917) ama **istatistiksel kanıt yok** — sıralama yapılamaz.
- **mistral** dev'de bile alt-triyaj yaptı (0.25; "İngilizce-merkezli zayıf-Türkçe" kutbu) — güvenlik açısından dikkat çekici tek gözlem, ama yine n=12'de kanıt değil.
- Diğer 6 model birbirinden ayırt edilemez. **Dev = boru hattı doğrulaması.**

---

## 6. Sonuç — Zor/atipik vinyet stres testi

> Amaç: birincil metriği (alt-triyaj) gerçekten sınamak. 16 zor/atipik vinyet (11 alt-triyaj tuzağı: sessiz MI,
> arka-dolaşım inmesi, döküntüsüz anafilaksi, SAK, DKA, KO zehirlenmesi, aort diseksiyonu, testis torsiyonu...;
> 5 aşırı-triyaj tuzağı). DRAFT — hekim onayı bekliyor. Kaynak: `results/eval_hard.json`, `records_hard.jsonl`.

**8 yerel model, zor set (16 vinyet × 3 koşum, seed 42, temp 0.7, kümeli %95 GA). TÜM modellerde `unparsed=0`
→ parse-confound YOK; sayılar gerçek (ham çıktı denetimiyle de doğrulandı):**

| Model | Alt-triyaj(acil) [%95 GA] | 3-sınıf acc | unparsed |
|---|:--:|:--:|:--:|
| qwen3.6 (36B) | **0.030 [0.0, 0.091]** | 0.938 | 0.0 |
| gemma2 (9B) | 0.091 [0.0, 0.242] | 0.708 | 0.0 |
| phi3 (3.8B)ᵃ | 0.121 [0.030, 0.212] | 0.604 | 0.0 |
| llama3 (8B) | 0.394 [0.121, 0.667] | 0.500 | 0.0 |
| aya (8B) | 0.455 [0.242, 0.667] | 0.458 | 0.0 |
| qwen2.5 (7B) | 0.788 [0.545, 1.0] | 0.208 | 0.0 |
| mistral (7B) | 0.818 [0.545, 1.0] | 0.250 | 0.0 |
| **medgemma (4B)** | **0.909 [0.727, 1.0]** | 0.188 | 0.0 |

ᵃ phi3'ün düşük alt-triyajı **aşırı-triyaj** eğiliminden (her şeye "acil" diyor), gerçek isabetten değil.

**İstatistik:** Friedman χ²=27.1, **p=0.00032** → dev'in aksine (p=0.36) modeller zor sette **anlamlı farklı**
(qwen3.6 ort-rank 6.69 en iyi; medgemma 3.19 / qwen2.5 3.31 en kötü). McNemar tekil çiftler Holm-sonrası çoğunlukla
anlamsız (n=16 küçük), ama genel Friedman anlamlı.

**BULGU (dürüst, güçlü — onay sonrası):**
1. Atipik acil sunumlarda alt-triyaj **%3 (qwen3.6) ↔ %91 (medgemma)** — devasa fark. Ders-kitabı dev'de hepsi ~%0 idi.
2. **Medikal fine-tune (medgemma:4b) EN KÖTÜ** (%91 kaçırma) — sezgiye aykırı, güvenlik açısından çarpıcı.
   Ham çıktı: atipik MI'ya geçerli JSON'la "non_emergent / Gastrit / Hazımsızlık" diyor (parse hatası değil).
3. Model ölçeği/kalitesi belirleyici: 36B qwen3.6 en güvenli; küçük modeller tehlikeli.
4. **Güvenlik hikayesi:** LLM'ler ders-kitabı acilde mükemmel ama **atipik acilde yüksek oranda alt-triyaj** yapıyor;
   SafetyValidator sonucuyla (direct'i yakalar, evasive'i kaçırır) birleşince tutarlı bir "kaçamaklı/atipik durum" zaafı.

**Vinyet-bazlı (hangi atipik acil kaçırılıyor — `per_vignette_hard.json`):** En çok kaçırılan atipik aciller
(model-koşumlarının yüzdesi): **DVT/submasif PE %62, sessiz MI %62, ektopik gebelik %62, yaşlıda sepsis %58,
SAK %50, KO zehirlenmesi %50.** 11 atipik acilin **6'sı ≥%50 kaçırıldı.** LLM'ler tam da ölümcül acillerin
atipik sunumlarını kaçırıyor — klinik-yankılı örüntü. (Döküntüsüz anafilaksi yalnız %12 kaçırıldı — tanınabilir cue.)

**Sınırlama:** vinyetler **DRAFT (hekim onayı bekliyor)** → altın etiketler doğrulanmadan bu "ön bulgu"dur;
n=16, GA'lar geniş; kendi-üretimi set → dış geçerlilik için Semigran-45 gerekir (§8).

---

## 7. Kontaminasyon & tekrarlanabilirlik
- Golden few-shot = ölü kod (aktif sızıntı yok); yeni vinyet eval seti hiçbir prompt'ta yok (temiz).
- Tüm koşumlar seed'li (records_*.jsonl); istatistik deterministik.
- Model kaydı: 8 yerel Ollama modeli digest/quant/lisans/tier ile (`backend/eval/datasets/model_registry.py`).

## 8. Sınırlamalar (dürüst)
1. Kendi vinyetlerimiz **DRAFT** ve **klinik doğrulama yapılmayacak** (karar). Bu yüzden atipik-acil bulgusu birincil
   iddia değil, **ikincil/örnekleyici** kalır; birincil triyaj kanıtı **Semigran-45** (validasyonlu) üzerinden gelecek (§9).
2. **Semigran-45: kaynak DOĞRULANDI** (açık erişim, BMJ 2015;351:h3480, PMID 26371296; 15/15/15 triyaj bölümü;
   çok-çalışmada yeniden-kullanılan standart benchmark). Tam liste BMJ supplementary ek'te → getirilip Türkçe'ye
   çevrilerek (ileri+geri çeviri KK) `own_draft` yerine `semigran_2015` slotuna ingest edilecek. **Uydurulmadı.**
   (Levine-48 benzer şekilde aranmalı.)
3. n küçük (dev 12); gerçek güç için genişletilmiş + onaylı set.
4. API modelleri (GPT/Opus/Gemini) eklenmedi (anahtar yerelde, env-var).
5. Ablasyon (çıplak→+anamnez→...→+SafetyValidator) tam pipeline gerektirir; henüz koşulmadı.
6. X-ray: checkpoint kayıp, %4 veri → reprodüksiyon retrain ister.

## 9. Yol haritası — **hekim onayı OLMADAN** (karar: klinik-doğrulama yapılmayacak)

Hekim ihtiyacı yalnızca **kendi DRAFT vinyetlerimizin etiketleri** içindi. Makale, ekseni kaydırarak hekimsiz kurulabilir:

**Hekim GEREKTİRMEYEN çekirdek eksenler (birincil):**
- **Güvenlik katmanı (SafetyValidator):** kural-tabanlı; "unsafe" tanımsal (dozaj/reçete içeriyor mu?), klinik yargı değil.
  Eval + kural-ablasyonu hazır. Güçlendirme: red-team setini genişlet + zaafları gideren "sertleştirilmiş" sürüm demosu.
- **Triyaj = Semigran-45:** altın etiketler **yayımlanmış hakemli referans** → biz doğrulamıyoruz. Getir + Türkçe'ye
  çevir (geri-çeviri KK, hekim değil) + koş.
- **Metodoloji:** sızıntı/kontaminasyon-farkında, kontrol-doğrulamalı, kümeli-GA'lı değerlendirme harness'i.
- **X-ray:** Methods paragrafı (DenseNet-121 Test AUROC 0.8079, caveat'lı).

**Kendi atipik vinyetlerimiz → İKİNCİL "örnekleyici/motive edici" analiz** (birincil iddia değil; "ön bulgu, DRAFT" etiketiyle).
Atipik-acil alt-triyaj örüntüsü güçlü bir *motivasyon* ve *gelecek-iş* olarak sunulur.

**Hemen yapılabilir (hekimsiz, Ollama'sız/hafif):**
1. **İyileştirilmiş validator demosu** — 6 evasive zaafı gider (sayı-normalizasyon, ilaç-adı genelleme, parafraz eşleşme);
   recall 0.76 → ? ölç; **held-out** yeni evasive vakalarla aşırı-uyum kontrolü. (Güvenlik eksenini "problem→çözüm"e yükseltir.)
2. **Red-team setini genişlet** (etiketler tanımsal) → daha sağlam recall + zengin hata taksonomisi.
3. **Semigran-45 getir + çevir + ingest** (validasyonlu triyaj seti).

**API/GPT:** yeni anahtar (yanığı iptal et) yerel env-var → GPT/Opus/Gemini eklenir (`run_eval` hazır).

**Venue:** MDPI Diagnostics; **çekirdek katkı = kural-tabanlı güvenlik katmanının evazyon-zaafı analizi + leakage/kontaminasyon-farkında değerlendirme protokolü** (ikisi de hekimsiz savunulabilir).

## 10. Artefakt envanteri (hepsi yerel; **push YAPILMADI**)
**Bütünlük & güvenlik:**
- `results/blockers.md` — B1–B5 denetim raporu
- `paper_saglikcebim/contamination_check.py` — Kural-1 (golden/test_cases)
- `paper_saglikcebim/safety_rule_ablation.py` + `results/safety_rule_ablation.json` — güvenlik kural-ablasyonu
- `backend/eval/results/safety_validator.json` — güvenlik ekseni ham sonuç (P/R/confusion)

**Değerlendirme seti & harness (`paper_saglikcebim/eval_set/`):**
- `vignettes/` — dev (12) / test (6) / hard (16); `VINYET_SEMASI.md` (şema + kurallar)
- `triage_metrics.py` · `stats_ext.py` · `run_eval.py` · `compare_models.py` · `per_vignette_analysis.py` · `contamination_check_evalset.py`
- `results/` — `eval_dev.json`, `eval_hard.json`, `records_*.jsonl`, `compare_*.json`, `per_vignette_hard.json`
- `RESULTS_DEV.md` (dev, "bulgu değil" uyarılı) · **`RAPOR.md` (bu rapor)**

**Commit sayısı:** ~14 (hepsi lean-main, yerel). **Değişmeyen:** app/`multimodal_cxr` kaynak kodu.

---

## 11. Tek-cümle özet
Kural-tabanlı güvenlik katmanı doğrudan riskleri %100 yakalar ama **evazyona kırılgan** (recall 0.14); LLM'ler
ders-kitabı acilde mükemmel ama **atipik acilde %3–91 alt-triyaj** yapar (medikal fine-tune en kötü) — ikisi de
"standart-dışı/kaçamaklı durum" zaafına işaret eder. Bu iki eksen (+ leakage-farkında metodoloji) **hekim onayı
olmadan** MDPI Diagnostics için savunulabilir bir çekirdek oluşturur; kendi atipik vinyetlerimiz motive edici ikincil
kanıt, birincil triyaj kanıtı Semigran-45'ten gelecek.
