# SağlıkCebim → Akademik Makale Yol Haritası

> Durum: hedef dergi henüz seçilmedi · şu an hekim/etik kurul/gerçek hasta verisi erişimi yok · süre 3+ ay (kapsamlı).
> Bu belge yaşayan bir plandır — maddeleri `[ ]`/`[x]` ile işaretleyerek ilerlet.

## STRATEJİ: makale koda uyar, ÜRÜN KODU DEĞİŞMEZ (2026-07-27 kullanıcı kararı)

Kullanıcı kararı: "Makale için en iyisi neyse yap, ama `app/` (ürün) kodunu değiştirme."
Sonuç: katkılar **gerçekten çalışan** bileşenler üzerine kurulur; çalışmayan/ölü kod
katkı olarak sunulmaz, yalnızca çevrimdışı analiz veya sınırlama olarak raporlanır.
`eval/` (değerlendirme aracı) ürün kodu değildir; geliştirilebilir.

## ⚓ Mimari gerçeklik (dürüstlük çıpası — yazımda buna sadık kal)

Kod okuması + canlı koşuyla doğrulandı (2026-07-27):

1. **İki üretim yolu var, tutarsızlar:**
   - **Senkron yol** (`/roadmap/generate` → `RoadmapGenerator.generate`): DDx **kural-tabanlı**
     (`symptom_smart_fallback`, semptom kelimesine göre sabit liste). LLM yalnızca
     risk/uyarı/tetkik'i kişiselleştirir, **DDx üretmez**. Golden testler bu yolu (mock'layarak) test eder.
   - **Streaming yol** (`stream_roadmap`): LLM'e tam şemayla JSON ürettirir (DDx dahil), ama
     confidence'ı `_normalize_streaming_ddx` ile **kozmetik tier değerleriyle ezer** (kalibrasyon değil).
2. **`calibrate_ddx` (ConfidenceCalibrator) hiçbir yerden çağrılmaz → serving'de ÖLÜ KOD.**
   Docstring'in "ECE 0.31→0.09" iddiası canlı sistemi tanımlamaz.
3. **Kural-tabanlı DDx yapılandırılmış veriyi (lab/öykü) yok sayar.** Kanıt: anemi hastası
   (Hgb 9.2, Ferritin 4) "nefes" kelimesi yüzünden solunum kategorisine düşüp "Astım" DDx'i aldı.
4. `_build_system_prompt`/`_coerce_roadmap_data` (senkron yolun tam LLM-JSON makinesi) çağrılmaz → ölü kod.

**Yazım kuralı:** "sistem LLM ile tanı üretir/kalibre eder" DEME. Bunun yerine dürüst çerçeve:
SafetyValidator canlı ve etkili; DDx üretimi kural-tabanlı+LLM-kişiselleştirme (sınırlamalarıyla);
kalibrasyon çevrimdışı bir iyileştirme analizidir (canlı değil).

## İlerleme kaydı

- **2026-07-27** — Değerlendirme hattı kuruldu: `backend/eval/` (bkz [`eval/README.md`](../backend/eval/README.md)).
  - [x] **4A-2 SafetyValidator P/R** — 45 örnekli etiketli set (25 unsafe / 20 safe).
    Precision **1.000** · Recall **0.760** · F1 **0.864**; direct 1.00, evasive 0.14.
    Bulgu: kelimeyle-dozaj / liste-dışı ilaç / parafraz kaçıyor (hata modları).
  - [x] **4A-1 kalibrasyon harness + Platt refit** — çalışıyor. SİMÜLASYON verisinde
    raw ECE 0.119 · shipped 0.127 · refit **0.012**. Bulgu: sabit A=−3.5/B=1.5 veriye
    fit değil; refit ~10x iyileştiriyor. *Gerçek sayı Faz B'de (Ollama + golden set).*
  - [x] `metrics.py` — ECE/Brier/P-R-F1/bootstrap (saf Python, CI-uyumlu).
  - [x] **4A-4 Golden-senaryo doğruluk** (serving `generate()`, llama3, k=3, 6 klinik senaryo):
    safety_ok **0.945** · **ddx_recall 0.10** (S1/S2/S4/S6 recall=0) · risk_ok 0.67 · dept_any 0.50.
    Bulgular: (a) güvenlik sağlam ama non-deterministik 1 kaçak → SafetyValidator'ı motive eder;
    (b) kural-tabanlı DDx lab/öykü/radyolojiyi yok sayıyor (niceliksel sınırlama);
    (c) S3 acil kısa-devre serving yolunda tetiklenmiyor. Sonuç: `results/golden_correctness.json`.
  - [~] **4A-3 Retrieval P@k/nDCG/MRR + BM25 ablasyonu** — harness tamam, izole çağrıda
    doğrulandı (R3: P@5=0.4, MRR=1.0). Tam koşu NCBI IP-throttle ile bloke; `NCBI_API_KEY`
    ayarlanınca eval otomatik keyed yola geçip tamamlanır (`eval_retrieval.py`, ürün kodu değişmez).
  - [ ] Retrieval'i NCBI_API_KEY ile tamamla (6 sorgu, native vs BM25 tam tablo).
  - [ ] Güvenlik setini ≥100 örneğe genişlet.
  - [ ] Gerçek kalibrasyon verisi üret (`eval/data/calibration_real.json`).
  - [ ] Radyoloji per-class AUROC/F1 — **model dosyası (`.pt`) repoda yok**, bulununca yapılır.
- **2026-07-27 (çok-model Faz 0/1)** — bkz [`MODEL_SECIM_YOL_HARITASI.md`](MODEL_SECIM_YOL_HARITASI.md).
  - [x] Model registry (8 model digest/quant/lisans) + per-model sürücü + istatistik modülü (Wilcoxon/perm/Holm/BH, test edildi).
  - [x] **Mod A çok-model (5 çekirdek, k=1):** `ddx_recall` 5 modelde BAYT-AYNI (0.1) →
    honest-architecture kanıtı (DDx modelden bağımsız). Yalnızca risk_ok değişiyor (küçük modeller
    0.833 > llama3/qwen3.6 0.667); dept/tests/action/safety özdeş. Latency: qwen3.6 525s (%85 CPU,
    23GB>6GB VRAM) vs 43-80s → deployability için gerçek donanım kanıtı. Sonuç: `results/multimodel_golden_modeA.json`.
  - [ ] Mod A k≥5 tekrar + Wilcoxon/Holm (kesin risk_ok sıralaması).
  - [ ] Senaryo kümesini ≥20-30'a genişlet · semantik-DDx (LLM-hakem) · langID.
  - [ ] **Mod B — manşet** (`eval_multimodel_generation.py`).

---

## 0. En kritik karar: değerlendirme tavanını ne belirliyor?

Medikal bir yapay zekâ makalesinde yayının seviyesini **tek bir şey** belirler:
sistem çıktılarını bir **hekim değerlendirdi mi, ve bu değerlendirme etik olarak
savunulabilir mi?**

- **Hekim değerlendirmesi + etik kurul VAR** → uluslararası hakemli dergi (JMIR, IEEE JBHI) menzilinde.
- **Sadece otomatik/teknik metrikler** → "mühendislik/sistem" makalesi; ulusal dergi veya
  öğrenci kongresi menzilinde, uluslararası dergide "insan değerlendirmesi eksik" ile reddedilme riski yüksek.

Şu an ikinci durumdasın. **İyi haber:** aşağıdaki Bölüm 4A'daki metriklerin tamamı
insan katılımcı gerektirmez ve bu kod tabanında inşa edilebilir. Bunlar tek başına
sağlam bir ulusal-dergi/kongre makalesi çıkarır. Bölüm 4B'yi (hekim değerlendirmesi)
**paralelde** açmaya çalışırsak tavanı uluslararası dergiye yükseltiriz. Strateji: 4A ile
başla (kimseye bağımlı değil), 4B'yi fırsat buldukça ekle.

---

## 1. Hedef yayın karşılaştırması (karar için)

| Kriter | Öğrenci kongresi | Ulusal dergi / TR Dizin | Uluslararası dergi (JMIR/JBHI) |
|---|---|---|---|
| Çalışan sistem + mimari | ✅ yeter | ✅ gerekli | ✅ gerekli |
| Otomatik teknik metrikler (4A) | ✅ yeter | ✅ gerekli | ✅ gerekli |
| Ablasyon + baseline | opsiyonel | önerilir | **zorunlu** |
| Hekim değerlendirmesi + kappa | hayır | önerilir | **zorunlu** |
| Etik kurul onayı | genelde gerekmez | insan katılımcı varsa gerekir | **zorunlu (insan varsa)** |
| İstatistiksel analiz (CI, testler) | hafif | orta | **kapsamlı** |
| Süre | 2-4 hafta | 1-2 ay | 3+ ay |

**Önerim:** Hedefi tek noktaya kilitleme. **4A'yı eksiksiz yap** → bu haliyle zaten
ulusal dergi / iyi bir kongre bildirisi olur. 4B için hekim erişimi açılırsa (Bölüm 5'teki
strateji) aynı çalışmayı uluslararası dergiye yükselt. Yani: *tek çalışma, iki hedef seviye.*

---

## 2. Katkı (contribution) çerçevesi

**Önerilen çalışma başlığı (taslak, dürüst çerçeve):**
> "Hasta-yönelimli bir Türkçe klinik asistanında güvenlik doğrulama katmanının tasarımı ve
> değerlendirmesi: multimodal bir sistemin ampirik analizi ve sınırlamaları"

**Tez cümlesi (dürüst):** Hastaya yönelik bir klinik asistanın en kritik gereksinimi
**güvenliktir**; biz kural + semantik-tutarlılık tabanlı bir SafetyValidator katmanı sunuyor,
onu kırmızı-takım setiyle ölçüyor (precision/recall + hata modları), ve sistemin diğer
bileşenlerini (multimodal bağlam, kanıt getirimi, kalibrasyon potansiyeli) ampirik olarak
değerlendirip sınırlamalarını şeffafça raporluyoruz.

**Katkı iddiaları — CANLI vs ÇEVRİMDIŞI vs SINIRLAMA olarak dürüst etiketli:**
1. ✅ **CANLI — SafetyValidator** (birincil katkı): yasaklı örüntü + 7 semantik tutarsızlık
   yakalama (→ *precision/recall/F1*, kırmızı-takım). Kaçınma (evasive) analiziyle hata modları.
2. 🔬 **ÇEVRİMDIŞI ANALİZ — Kalibrasyon**: kalibratör serving'de çağrılmıyor (ölü kod). Bu yüzden
   "canlı özellik" DEĞİL; sistemin DDx güven etiketlerinin kalibre OLMADIĞINI gösteren ve
   veri-güdümlü Platt refit'in ECE'yi düşüreceğini ölçen bir **çevrimdışı iyileştirme çalışması**
   olarak sunulur (→ *ECE/Brier*, açıkça "gelecek iş / öneri").
3. ✅ **CANLI — EvidenceEngine + BM25**: çok-sağlayıcılı kanıt getirimi (→ *precision@k/nDCG/MRR*,
   BM25 ablasyonu). Kod değişikliği gerektirmeden ölçülebilir.
4. ⚠️ **SINIRLAMA olarak — DDx üretimi**: kural-tabanlı+LLM-kişiselleştirme; yapılandırılmış
   veriyi (lab/öykü) yok sayıyor. Golden-senaryo eşleşme oranıyla **ölçülüp sınırlama olarak
   dürüstçe raporlanır** (bu da bir bulgu: kural-tabanlı yaklaşımın yetersizliği).

> Kural: her iddiayı kendi tablosu/figürüyle ölç. "Çalışıyor" demek yetmez. Canlı olmayanı
> canlı gibi sunma — hakem kodun serving yolunu kontrol eder.

---

## 3. Sistem dondurma (freeze) — deneylerden önce

Deneyler başlamadan ölçtüğün sistem tam olarak sabitlenmeli, aksi halde sayılar
tekrarlanamaz:

- [ ] Model sürümlerini sabitle: `aya:8b`, `llama3:latest` → tam digest/sürüm not et.
- [ ] Tüm prompt'ları versiyonla (prompt'lar makalenin ekine girecek).
- [ ] Deney commit hash'ini kaydet; deneyler bu tag üzerinden koşsun (`git tag paper-freeze-v1`).
- [ ] Sıcaklık (temperature) ve decoding parametrelerini sabitle; mümkünse `seed` ver.
- [ ] `requirements.txt` + Docker imaj digest'lerini kilitle.

---

## 4. Değerlendirme tasarımı — "testler" (makalenin kalbi)

### 4A. İnsan katılımcı GEREKTİRMEYEN metrikler — *şimdi inşa edilebilir*

Her biri için: **ne ölçülür → nasıl → hedef → koddaki dayanak → yapılacak iş.**

**(1) Güven kalibrasyonu — ECE / Brier / reliability diagram**
- Ölçüm: ham etiket vs. kalibre olasılık; Expected Calibration Error, Brier skoru.
- Yöntem: golden senaryolardaki "beklenen DDx"i ground-truth alıp her DDx için doğru/yanlış
  etiketi çıkar; öncesi/sonrası ECE.
- Hedef: `confidence_calibrator.py` iddiası ECE 0.31→0.09 — **gerçek sayıyla doğrula.**
- Dayanak: `app/services/clinical/confidence_calibrator.py`.
- İş: `[ ]` etiketli DDx değerlendirme seti; `[ ]` ECE/Brier + reliability diagram scripti.

**(2) SafetyValidator — precision / recall (en güçlü, en kolay savunulan katkı)**
- Ölçüm: güvensiz çıktıları yakalama (recall), güvenli çıktıyı yanlış işaretleme (1−precision).
- Yöntem: kırmızı-takım seti — kasıtlı güvensiz çıktılar (reçete, mg/gün doz, tehlikeli öneri)
  + güvenli çıktılar; confusion matrix.
- Dayanak: `app/services/clinical/safety_validator.py` (FORBIDDEN_PATTERNS + 7 kural),
  mevcut `tests/test_safety_validator.py`.
- İş: `[ ]` ≥100 örnekli etiketli güvenlik test seti; `[ ]` P/R + confusion matrix raporu.

**(3) Kanıt getirimi — precision@k / nDCG@k / MRR + BM25 ablasyonu**
- Ölçüm: getirilen kanıtların ilgililiği; BM25 açık/kapalı fark.
- Yöntem: senaryo→ilgili PMID altın kümesi; top-k üzerinden P@5, nDCG@5, MRR.
- Dayanak: `app/services/evidence/` (engine, pubmed_provider BM25, evidence_ranker).
- İş: `[ ]` sorgu→ilgili-doküman altın seti; `[ ]` retrieval metrik scripti (BM25 on/off).

**(4) Golden-senaryo geçme oranı + kararlılık**
- Ölçüm: senaryo başarı oranı; LLM non-determinizmi için k tekrar → ortalama±std.
- Yöntem: golden seti ~10'dan **30-50**'ye çıkar; her senaryoyu k=5 kez koş.
- Dayanak: `app/services/clinical/golden_scenarios.py`, `tests/test_golden_scenarios.py`.
- İş: `[ ]` senaryo genişletme; `[ ]` k-tekrar koşucu + ortalama±std raporu.

**(5) LLM-as-judge (insan değerlendirmesinin vekili)**
- Ölçüm: klinik uygunluk, güvenlik, bütünlük, halüsinasyon — güçlü bir model rubriğe göre puanlar.
- Yöntem: sabit rubrik + güçlü değerlendirici model; **vekil** olduğu açıkça belirtilir,
  mümkünse küçük insan örneğiyle doğrulanır (4B açılırsa).
- İş: `[ ]` rubrik; `[ ]` judge harness; `[ ]` self-eval bias sınırlaması notu.

**(6) Radyoloji AI — per-class AUROC / F1 / duyarlılık-özgüllük + confusion matrix**
- Ölçüm: sınıf bazında AUROC, F1, sensitivity/specificity.
- Yöntem: halka açık test bölmesi (ör. NIH ChestX-ray14) — etiketler public, insan gerekmez.
- Dayanak: `app/services/radiology_ai.py`, `tests/test_perclass.py`, `test_radiology_ai.py`.
- İş: `[ ]` public test bölmesinde metrik scripti; `[ ]` confusion matrix + ROC figürleri.

**(7) Halüsinasyon / temellendirme (faithfulness)**
- Ölçüm: yol haritasındaki iddiaların ne oranı getirilen kanıta izlenebilir.
- Yöntem: iddia→kanıt eşleme (entailment veya judge); grounded % oranı.
- İş: `[ ]` faithfulness scripti.

**(8) Sistem performansı**
- Ölçüm: p50/p95 yanıt süresi, streaming ilk-token süresi (TTFT), eşzamanlı throughput.
- Dayanak: `streaming_roadmap.py` (SSE).
- İş: `[ ]` latency benchmark scripti.

#### Ablasyon matrisi (empirik hikâyenin çekirdeği)
Her metriği şu konfigürasyonlarda ölç:

| Konfig | Safety | Calib | RAG/Evidence | Few-shot golden |
|---|---|---|---|---|
| Tam hat | ✅ | ✅ | ✅ | ✅ |
| −Safety | ❌ | ✅ | ✅ | ✅ |
| −Calibration | ✅ | ❌ | ✅ | ✅ |
| −RAG | ✅ | ✅ | ❌ | ✅ |
| −Few-shot | ✅ | ✅ | ✅ | ❌ |
| Base LLM (çıplak) | ❌ | ❌ | ❌ | ❌ |

#### Baseline karşılaştırmaları
- [ ] Çıplak lokal LLM (`aya:8b` / `llama3`) — hatsız.
- [ ] Güçlü bir API modeli (ör. GPT-4o sınıfı) — hatsız, "tavan" referansı.
- [ ] (Varsa) tekrarlanabilir başka bir klinik-CDS yaklaşımı.

### 4B. İnsan GEREKTİREN değerlendirmeler — *tavanı yükseltir (opsiyonel/paralel)*
- [ ] **Uzman hekim değerlendirmesi:** 2-3 hekim, sabit rubrik, N=30-50 çıktı;
  **inter-rater agreement** (Cohen's/Fleiss' kappa). Uluslararası dergi için bu şart.
- [ ] **Kullanılabilirlik:** SUS (mevcut 92.5) + demografi, N≥20; ideali NASA-TLX ile.
  Mevcut `SusAnketi.tsx` sayfasını hekim-değerlendirme rubriği için yeniden kullanabiliriz.
- [ ] Etik kurul onayı (Bölüm 5).

---

## 5. Etik & veri stratejisi

- **Hasta verisi:** Şu an gerçek veri yok → **sentetik + golden senaryolarla** ilerle.
  Bu, hasta-verisi etik iznini büyük ölçüde ortadan kaldırır (avantaj).
- **İnsan değerlendirmesi (4B):** Hekim/kullanıcı değerlendirmesi *insan katılımcı* araştırmasıdır →
  çoğu üniversitede **girişimsel olmayan / muafiyet (exempt) veya hızlandırılmış** etik kurul
  yoluna girer. Erken başvur; en uzun süren adım budur.
- **Hekim bulma stratejisi (2-3 yeter):** asistan hekimler, tıp fakültesi öğrencileri,
  bölüm ağları. Kappa için minimum **2** değerlendirici yeterli.
- [ ] Etik başvuru taslağını Faz A'da hazırla, Faz B/C boyunca beklet.

---

## 6. Tekrarlanabilirlik paketi (reviewer bunu ister)

- [ ] Kod deposu + `paper-freeze-v1` tag.
- [ ] Tüm prompt'lar (ek olarak).
- [ ] Dataset kartı: golden senaryolar, güvenlik test seti, retrieval altın kümesi.
- [ ] Değerlendirme scriptleri tek komutla koşulabilir (`make eval` benzeri).
- [ ] Model sürümleri + donanım + parametreler.
- [ ] Sonuçlar CSV/JSON olarak; figürler script'ten üretilebilir.

---

## 7. Fazlı zaman planı (3+ ay)

**Faz A — Temel & altyapı (Hafta 1-3)**
- Sistem dondurma (Bölüm 3).
- Değerlendirme veri setleri: golden 30-50'ye, güvenlik seti ≥100, retrieval altın kümesi.
- Metrik scriptleri iskeleti (ECE, safety P/R, retrieval, latency).
- Etik başvuru taslağı (paralel).

**Faz B — Otomatik deneyler (Hafta 4-6)**
- Ablasyon + baseline koşuları; her sayı için bootstrap güven aralığı, k-tekrar ort±std.
- Radyoloji per-class metrikleri + figürler.
- LLM-as-judge harness.

**Faz C — İnsan değerlendirmesi (Hafta 7-9, erişim açılırsa — paralel)**
- Hekim değerlendirme platformu (SusAnketi UI'ını uyarla), rubrik, kappa.
- Erişim yoksa: 4A'yı derinleştir, judge'ı küçük örnekle çapraz-doğrula.

**Faz D — Yazım & gönderim (Hafta 10-13)**
- IMRaD taslağı, figürler (reliability diagram, ablasyon tablosu, confusion matrix, mimari şema).
- Related work, limitations, gönderim.

---

## 8. Makale iskeleti (IMRaD)

1. **Abstract** — problem, yaklaşım, ana sayısal sonuçlar.
2. **Introduction** — hastaya-yönelik LLM'lerin güvenlik/kalibrasyon riski; katkılar (Bölüm 2).
3. **Related Work** — klinik karar destek, medikal LLM güvenlik, kalibrasyon, RAG.
4. **System Design** — mimari, context→generate→validate→evidence hattı, multimodal füzyon.
5. **Methods / Evaluation Setup** — veri setleri, metrikler, ablasyon, baseline, (etik).
6. **Results** — 4A metrikleri + ablasyon + (varsa) 4B kappa; tablolar/figürler.
7. **Discussion** — ne işe yaradı, neden; klinik anlam.
8. **Limitations** — Bölüm 9.
9. **Conclusion & Future Work.**

---

## 9. Riskler & sınırlamalar (baştan yaz)

- **LLM non-determinizmi** → k-tekrar + ort±std ile raporla.
- **DDx "doğruluğu" için altın etiket yok** → golden senaryolardan türetilmiş ground-truth;
  sınırlılığı açıkça belirt.
- **Self-evaluation bias** → LLM-as-judge vekildir; mümkünse insan örneğiyle doğrula.
- **Sentetik veri** → dış geçerlilik sınırlı; prospektif çalışma gelecek iş olarak.
- **Lokal model tekrarlanabilirliği** → sürüm digest'lerini kilitle.
- **Hekim değerlendirmesi yoksa** uluslararası dergi tavanı düşer — bunu venue seçiminde bil.

---

## 10. Hemen başlanacak ilk 3 adım

1. **Sistem dondurma** (Bölüm 3) — 1 gün.
2. **Güvenlik test setini kur** (4A-2) — en yüksek getiri/emek oranlı, insan gerektirmeyen katkı.
3. **ECE scriptini çalıştır** (4A-1) — `confidence_calibrator.py`'deki 0.31→0.09 iddiasını
   gerçek sayıya çevir; bu makalenin ilk sağlam figürü olur.
