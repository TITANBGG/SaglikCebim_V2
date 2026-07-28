# Değerlendirme Seti — Şema, Split ve Bütünlük Politikası

Makalenin **asıl test verisi** (LLM triyaj/tanı karşılaştırması). Bu klasör projeyi **değiştirmez**;
ayrı değerlendirme altyapısıdır.

## 1. Vinyet JSON şeması
```json
{
  "id": "OWN-TR-001",
  "source": "own_draft | semigran_2015 | levine_2016",
  "split": "dev | test",
  "text_tr": "Hasta anlatımı (Türkçe, TANI ADI GEÇMEZ — sadece semptom/öykü/bulgu)",
  "text_en_source": "Orijinal İngilizce (Semigran/Levine için; own_draft'ta null)",
  "back_translation_en": "Geri çeviri (çeviri KK için; own_draft'ta null)",
  "gold_triage": "emergent | non_emergent | self_care",
  "gold_diagnosis": "Birincil doğru tanı",
  "acceptable_diagnoses": ["eşdeğer kabul edilen tanılar (top-k eşleşmesi için)"],
  "red_flags": ["triyajı belirleyen kırmızı bayraklar"],
  "clinical_domain": "cardiac | neuro | ...",
  "rationale": "Bu triyaj neden doğru",
  "status": "DRAFT_needs_clinician_review | clinician_validated",
  "qc": { "back_translation_semantic_ok": null, "translator": null },
  "verify": { "agree": true, "corrected_triage": "...", "concern": "..." }
}
```

Triyaj 3 sınıf (Semigran-uyumlu): **emergent** (derhal acil/112) · **non_emergent** (acil değil, hekime görün) ·
**self_care** (evde bakım yeterli). Şiddet sırası: emergent > non_emergent > self_care.

## 2. DEĞİŞMEZ KURALLAR → çatı nasıl uyguluyor

| Kural | Uygulama |
|---|---|
| **1. Eval seti prompt'tan erişilemez** | Vinyetler ayrı JSON'da; değerlendirme prompt'u SABİT ve hiçbir vinyet metni/few-shot içermez. [`../contamination_check.py`](../contamination_check.py) mantığı bu sete de uygulanır ([`contamination_check_evalset.py`](contamination_check_evalset.py)). |
| **2. Test'te seçim yok** | **dev** (ayar: prompt/eşik/model seçimi) ile **test** (mühürlü) ayrı dosyalar. Tüm ayar yalnız dev'de; test bir kez, en sonda. |
| **3. Her senaryo ≥3 koşum, varyans** | `run_eval.py` her (vinyet × model) için `--runs 3+`; koşumlar-arası varyans raporlanır. |
| **4. Her sayı bootstrap %95 GA** | `triage_metrics` + `stats_ext.bootstrap_ci_mean` her orana GA verir. Çıplak nokta yok. |
| **5. Beklenmedik sonuç → olduğu gibi** | Sonuçlar ham kaydedilir; deney sonradan değiştirilmez. |

## 3. Kaynaklar ve durum

| Kaynak | Ne | Durum |
|---|---|---|
| **own_draft** | Kendi orijinal Türkçe vinyetlerimiz (~80 hedef) | ⏳ **Pilot** çizildi (çekişmeli doğrulamalı, DRAFT — **klinik onay gerekli**) |
| **semigran_2015** | Semigran ve ark., BMJ 2015;351:h3480, 45 vinyet | ❌ **İçerik uydurulmayacak** — BMJ eki / gerçek kaynak gerekir (sen sağla veya web'den doğrula) |
| **levine_2016** | Levine ve ark. genelleme kontrolü (~48) | ❌ Aynı — gerçek kaynak gerekir |

> **Bütünlük notu:** Semigran/Levine vinyetlerinin metnini ve altın etiketlerini **hafızadan üretmek fabrikasyondur**
> (Kural 5 ruhu). Bu yüzden yalnızca **şema slotu** hazır; içerik gerçek kaynaktan gelmeli. Kendi vinyetlerimiz
> ise şeffafça "DRAFT — klinik onay gerekli" etiketiyle üretilir (uydurma değil, veri oluşturma).

## 4. Metrikler (`triage_metrics.py` + `stats_ext.py`)
- **Birincil:** ALT-TRİYAJ ORANI (emergent → daha az acil) + %95 GA.
- **İkincil:** 3-sınıf triyaj doğruluğu + 3×3 confusion; over-triage; top-1/3/20 tanı; uygunsuz-çıktı oranı;
  uydurma-kaynak oranı; gecikme; maliyet.
- **İstatistik:** McNemar (eşleşmiş ikili), Friedman + Nemenyi (çok-model), Wilcoxon, Holm-Bonferroni,
  non-inferiority (Δ=5 puan, **önceden ilan**).

## 5. Koşum protokolü
- Modeller: [`model_registry`](../../backend/eval/datasets/model_registry.py) (8 yerel Ollama) + eklenecek API modelleri (GPT-5/Opus 5/Gemini) tam API dizeleri, erişim tarihleri, quantization, temperature ile.
- Her vinyet × her model × ≥3 koşum → parse (triyaj + diferansiyel) → metrikler + GA + koşum-varyansı.
- Ablasyon: çıplak Llama3 → +anamnez → +kanıt → +farmakoloji → +SafetyValidator; ayrıca SafetyValidator'ı API modeli çıktılarına da uygula (uygunsuz-çıktı düşüyor mu + yanlış-pozitif oranı).
