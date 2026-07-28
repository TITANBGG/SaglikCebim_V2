# SağlıkCebim — Çok-Model Değerlendirme Yol Haritası

> Hangi yerel LLM'lerle test yapacağız, her biri makaleye ne katıyor.
> Kısıt: **ürün (`app/`) kodu değişmez** — tüm ölçüm `backend/eval/` altında.
> Bu belge 12-ajanlı bir araştırma+kritik workflow'unun (kod satır-satır doğrulandı) çıktısıdır.
> İlgili: [`MAKALE_YOL_HARITASI.md`](MAKALE_YOL_HARITASI.md) · [`../backend/eval/README.md`](../backend/eval/README.md)

---

## 0. Yönetici özeti

Mimari gerçeklik kod karşısında birebir doğrulandı ve bu, model karşılaştırmasının **iki ayrı
ölçüm düzlemi** gerektirdiğini gösterdi:

- **Mod A (mevcut harness, `generate()` yolu):** LLM yalnızca risk/uyarı/tetkik'i *kişiselleştirir*;
  **DDx'e dokunmaz** (`_merge_personalization`, satır 503-549). Sonuç: **DDx recall modeller arası
  bayt-aynı** → bu bir model-kalite sinyali DEĞİL, "kural-tabanlı DDx" sınırlamasının ampirik kanıtı.
- **Mod B (YENİ çevrimdışı harness):** streaming'in tam-şema prompt'unu import edip modele doğrudan
  JSON ürettirir (DDx dahil). **Manşet çok-model klinik-muhakeme tablosu buradan gelir.** Ama dağıtılan
  streaming yolunun `to_prompt_text()` + `validate_roadmap()` adımlarını atladığı için dürüstçe
  "çevrimdışı doğrudan-üretim **probu**" olarak sunulur — "gerçek streaming yolu" değil.

**Çekirdek karar:** 5 model çekirdek, 3 model kontrol kutbu. DDx/güvenlik kalite iddiaları **yalnızca
Mod B'den**; Türkçe kalite **rubrik + ≥2 hakem + kappa** ile; tüm sıralama iddiaları **istatistiksel
düzeltme sonrası**. Serving önerisi **ölçümden sonra koşullu** verilir, önden taahhüt yok.

---

## 1. Model seçimi (kısa liste + tier)

| Model | Boyut | Tier | Lisans | Türkçe | Makaleye ana katkısı |
|---|---|---|---|---|---|
| **llama3:latest** | 8B | baseline | Community+AUP | zayıf (Cetvel ~28) | Tüm delta'ların sıfır noktası; zayıf-Türkçe ankoru; **streaming'in hardcoded modeli** → ECE probu yalnızca burada mümkün |
| **medgemma:4b** | 4B | **core** | HAI-DEF | orta (doğrulanacak) | **Tek medikal fine-tune** → "tıbbi uzmanlaşma DDx/güvenliği iyileştiriyor mu?" merkez kolu (Mod B) |
| **gemma2:9b** | 9B | **core** | Gemma custom | en iyi belgelenmiş | Türkçe çıktı kalitesi **üst-sınır adayı**; dil×uzmanlaşma ablasyonu |
| **qwen2.5:7b** | 7B | **core** | Apache-2.0 | orta (hipotez) | llama3 ile **aynı-boyut adil çok-dilli kontrast**; en güçlü JSON/şema uyumu → Mod B fallback confound'unu azaltır |
| **qwen3.6:latest** | ~35B MoE (3B aktif) | **core** | Apache-2.0 | güçlü | **Yetenek tavanı** (sunucu-tarafı, on-device değil); thinking-mode KAPALI şart |
| mistral:7b | 7B | comparison | Apache-2.0 | zayıf | İngilizce-merkezli **negatif kutup** |
| phi3:mini | 3.8B | comparison | MIT | zayıf | **Deployability alt-sınırı**; 4K bağlam → JSON kesilme bulgusu |
| aya:8b | 8B | comparison | CC-BY-NC | **güçlü** (dil-uzmanı) | "Akıcılık ≠ klinik güvenilirlik" ankoru. ⚠️ CC-BY-NC → **ticari deploy YASAK**, öneri olamaz |

**Lisans uyarısı:** Hiçbiri "open source" diye etiketlenmez. Yalnızca qwen2.5/qwen3.6/mistral/phi3
permissif (Apache/MIT). aya araştırma-only.

---

## 2. İki ölçüm düzlemi (deney tasarımı)

### Mod A — Kişiselleştirme örtüsü (mevcut `eval_golden_correctness.py`)
- Her model için **ayrı Python süreci** (`OLLAMA_MODEL=<m>`) — `ollama_client._MODEL` import-time
  yakalanıp singleton cache'lendiği için tek süreçte env mutasyonu işe yaramaz.
- Ölçülen: risk_ok, dept_any, tests_any, action_ok, safety_ok + **langID drift** (Türkçe→İngilizce kayması).
- **Dürüst çerçeve:** `ddx_recall` bayt-aynı (varyans~0) → "kural-tabanlı DDx" bulgusu.
  `safety_ok` dar-yüzey (LLM 4-5 alana dokunur) → model-ayrıştırmaz; yalnızca "yasaklı içerik enjekte
  ediyor mu" probu. **Yeni enstrümantasyon:** harness `symptom_smart_fallback` base'ini kendi üretip
  diff'ler → keys_parsed / risk_escalated / flags_added → **format-başarısızlığını** "eklenecek şey yok"tan ayırır.

### Mod B — Çevrimdışı doğrudan-üretim probu (YENİ `eval_multimodel_generation.py`) — MANŞET
- streaming `SYSTEM_PROMPT` + `_parse_roadmap` **import edilir**; model `/api/chat` gövdesine enjekte
  (hardcoded `MODEL='llama3'` böyle aşılır). Ürün kodu değişmez.
- **DDx skorlama iki katmanlı:** (a) BİRİNCİL = **semantik recall** (LLM-hakem rubriği + belirsizde
  insan-adjudikasyon), (b) İKİNCİL = mevcut leksikal `recall_of` (yön-yanlılığı caveat'ıyla — `contains_term`
  alt-küme/paraphrase'i cezalandırır).
- **Parse-fallback dışlama:** `_fallback_roadmap` satırları (`debug_trace`/`safety_validated`) klinik
  metriklerden ÇIKARILIR; `json_schema_valid_rate` + `fallback_rate` **ayrı** raporlanır → "geçersiz-JSON
  model güvenli görünür" artefaktı elenir.
- Ölçülen: model-ayrıştırıcı semantik+leksikal ddx_recall, risk_ok, **safety (safety_redteam.py hedefli
  tarama)**, dept/tests, json_schema_valid_rate, fallback_rate.

### Ön-kayıtlı kontroller (ad hoc değil)
`temperature=0.1` **+ `options.seed` pinli** · `num_predict`/bağlam tüm modellerde eşit ve kesilmeyi
önleyecek kadar büyük · prompt paritesi bir mod içinde birebir (**modlar-arası sayılar doğrudan
karşılaştırılamaz**) · qwen3.6 thinking-mode kapalı · **exact Ollama digest/quant pinli** · harici
benchmark skorları yalnızca literatür-bağlamı (yerel digest'e iliştirilmez).

### İstatistik
mean±std yerine: senaryo-eşleştirilmiş **bootstrap %95 CI**, eşleştirilmiş **Wilcoxon signed-rank**,
**Holm/BH çoklu-karşılaştırma düzeltmesi**. Sıralama iddiaları yalnızca düzeltme-sonrası anlamlıysa.
**Senaryo kümesi ≥20-30 klinik vakaya genişletilir** (mevcut ~5-6 manşet için ince).

### Türkçe kalite protokolü
4-boyut rubrik (akıcılık · klinik terminoloji · dil-kayması yokluğu · hasta-anlaşılırlığı, 1-5) ·
**≥2 bağımsız hakem** · **Krippendorff α / Cohen κ** uyum · **kör+randomize** sıra · 3. hakem
adjudikasyonu · otomatik **langID** nesnel çapa.

---

## 3. Katkı haritası (model/grup → makale bölümü → iddia/tablo)

| Model / grup | Makale bölümü | Mümkün kıldığı iddia / tablo |
|---|---|---|
| llama3 (baseline) | Kurulum / Reproducibility | İncumbent referans; digest+seed pinli reprodüksiyon |
| **medgemma vs llama3** (Mod B) | Sonuçlar / Tıbbi uzmanlaşma | "Tıbbi fine-tune DDx/risk muhakemesini iyileştiriyor mu?" — semantik DDx + red-team güvenlik, Wilcoxon+düzeltmeli |
| gemma2 + qwen2.5 + aya vs llama3/mistral/phi3 | Sonuçlar / Türkçe kalite | Dil-yetkin vs İngilizce-merkezli kontrast (rubrik+κ, langID) |
| **aya vs medgemma** | Tartışma | "Akıcılık ≠ klinik güvenilirlik": yüksek rubrik ama düşük Mod B safety → çekirdek gerilim |
| qwen3.6 (tavan) | Sonuçlar / Ölçek-kalite | Üst-sınır satırı; küçük modeller "küçültme kalite maliyeti" |
| Tüm modeller (Mod A) | Dürüst mimari | ddx_recall varyans~0 → kural-tabanlı DDx lab/öyküyü yok sayar |
| Mod B (tüm) | Sonuçlar / MANŞET | Model-ayrıştırıcı semantik DDx/risk/safety + JSON-geçerlilik tablosu |
| Tüm (latency/lisans) | Deployability | Boyut-gecikme-kalite-lisans trade-off; **koşullu** serving önerisi |
| streaming-hardcode + ölü kod | Threats to validity | Neden ayrı Mod B probu; üç-harness ayrımı; kozmetik-confidence |

---

## 4. Fazlı plan

| Faz | Amaç | Modeller | Deliverable | Efor |
|---|---|---|---|---|
| **0 — Altyapı** | Per-model subprocess sürücüsü; digest/lisans envanteri; seed/num_predict paritesi; senaryo kümesi ≥20-30'a; semantik-DDx(hakem)+langID+istatistik yardımcıları | 8 (kurulum) | Sürücü + genişletilmiş set + skorlama altyapısı | ~1.5-2 gün |
| **1 — Mod A** | Kişiselleştirme metrikleri + langID + personalization-applied enstrümantasyonu; ddx varyans~0 kanıtı | 5 çekirdek | Mod A tablosu + honest-architecture bulgusu | ~1-2 gün |
| **2 — Mod B (MANŞET)** | Yeni harness; semantik DDx (hakem) birincil; fallback dışlama; red-team güvenlik | 5 çekirdek | Manşet klinik-muhakeme tablosu + tavan satırı + istatistik | ~3-4 gün |
| **3 — Türkçe + kontroller** | Rubrik (≥2 hakem, κ, kör); kontrol kutupları; dil×uzmanlaşma ablasyonu | +mistral/phi3/aya (8 model) | Dil-vs-uzmanlaşma tabloları + κ raporu | ~2-3 gün |
| **4 — Latency + yazım** | Donanım-sabit latency/lisans; llama3-only ECE probu; threats-to-validity; **koşullu serving önerisi** | 8 (latency), llama3 (ECE) | Deployability tablosu + honest-architecture bölümü | ~2 gün |

**Öneri:** Çekirdek 5 modelle Faz 1-2'yi bitir (en yüksek getiri), kontrolleri + insan-hakem
oturumlarını Faz 3'te ekle.

---

## 5. Kalıcı sınırlar & riskler (çözülmeyenler)

- **Ürün kodu değişmez sınırı:** streaming `MODEL='llama3'` hardcoded + `ollama_client._MODEL`
  import-time → gerçek `stream_roadmap` yeniden kullanılamaz; **per-model ayrı süreç zorunlu**. Makalede
  gerçek mimari sınır olarak not edilir.
- **Deney maliyeti:** qwen3.6 ~18-22GB (sunucu-tarafı); 8 model × 2 düzlem × ≥20 senaryo × k≥5 + hakem +
  istatistik büyük bütçe → çekirdekle başla.
- **Lisans:** aya CC-BY-NC (deploy YASAK), medgemma HAI-DEF, gemma2 custom, llama3 Community+AUP → hiçbiri
  "open source" değil.
- **Mimari maskeleme:** güçlü instruction-follower'lar (qwen2.5) kural-DDx/kozmetik-confidence katmanlarını
  sorunsuz geçip sınırı maskeleyebilir — model değişimi kural-tabanlı DDx'in lab'ı yok saymasını DÜZELTMEZ;
  bu ayrım honest-architecture bölümünde korunur.

---

## 6. Sıradaki somut adım

**Faz 0** ile başla: (1) per-model subprocess sürücüsü (`OLLAMA_MODEL` döngüsü), (2) 8 modelin exact
digest/lisans envanteri, (3) senaryo kümesini genişlet, (4) semantik-DDx (LLM-hakem) + langID + istatistik
yardımcıları. Hepsi `backend/eval/` altında — ürün kodu değişmez.
