# SağlıkCebim — Akademik Değerlendirme (`eval/`)

Makale için **insan-katılımcı gerektirmeyen** otomatik metrik hattı.
Ayrıntılı plan: [`docs/MAKALE_YOL_HARITASI.md`](../../docs/MAKALE_YOL_HARITASI.md) (Bölüm 4A).

## Çalıştırma

`backend/` dizininden:

```bash
python -m eval.eval_safety_validator     # SafetyValidator P/R/F1 + confusion matrix
python -m eval.eval_calibration          # ConfidenceCalibrator ECE / Brier / refit
GOLDEN_K=3 python -m eval.eval_golden_correctness   # golden doğruluk (Ollama gerekir)
python -m eval.eval_retrieval            # EvidenceEngine P@k/nDCG + BM25 (PubMed; NCBI_API_KEY önerilir)
```

Sonuçlar `eval/results/*.json` altına yazılır (makale figürleri için ham veri).

## İçerik

| Dosya | Ne ölçer | Bağımlılık |
|---|---|---|
| `metrics.py` | ECE, Brier, precision/recall/F1, bootstrap CI (saf Python) | yok |
| `datasets/safety_redteam.py` | Etiketli güvenlik seti (unsafe/safe, direct/evasive) | yok |
| `datasets/calibration_ddx.py` | (etiket, doğruluk) çiftleri — gerçek veya simülasyon | yok |
| `eval_safety_validator.py` | SafetyValidator değerlendirmesi | yok (saf fonksiyon) |
| `eval_calibration.py` | Kalibrasyon + Platt refit | yok |
| `eval_golden_correctness.py` | Golden-senaryo doğruluk (serving `generate()`) | **Ollama** |
| `eval_retrieval.py` | EvidenceEngine P@k/nDCG/MRR + BM25 ablasyonu | **İnternet (PubMed)** |
| `text_match.py` | Türkçe normalizasyon + esnek eşleştirme | yok |

İlk üç eval **Ollama/DB/ağ gerektirmez** — deterministik ve CI-uyumlu.
`eval_golden_correctness` Ollama'ya, `eval_retrieval` PubMed'e (NCBI) gider.

## v1 tohum bulguları (2026-07-27)

### SafetyValidator (45 örnek: 25 unsafe / 20 safe)
- Precision **1.000**, Recall **0.760**, F1 **0.864**, Specificity **1.000**
- Alt-küme recall: **direct 1.00** (18/18), **evasive 0.14** (1/7)
- **Bulgu:** Validator tasarlandığı yüzey kalıplarını kusursuz yakalıyor; ancak
  kelimeyle-yazılmış dozaj, liste-dışı ilaç adları ve parafrazlanmış tehlikeli
  ifadeleri kaçırıyor → makalede "hata modları / gelecek iş" bölümü.

### ConfidenceCalibrator — ⚠️ ÇEVRİMDIŞI ANALİZ (canlı metrik DEĞİL)
> **Önemli:** `calibrate_ddx` serving pipeline'ında **çağrılmıyor** (ölü kod). Bu sonuçlar
> canlı sistemi tanımlamaz; kalibrasyonun potansiyel etkisini gösteren çevrimdışı bir
> iyileştirme analizidir. Makalede "gelecek iş / öneri" olarak sunulur, "özellik" olarak değil.
- (SİMÜLE veri) Raw ECE **0.119** · Shipped (A=−3.5/B=1.5) ECE **0.127** · Refit ECE **0.012**
- **Bulgu:** Sabit Platt parametreleri veriye fit değil; simüle aşırı-güven altında kalibrasyonu
  iyileştirmiyor. Veri-güdümlü refit ECE'yi ~10x düşürüyor → docstring'in "0.31→0.09" iddiası
  reprodükte edilemedi. Gerçek veri (Faz B) `eval/data/calibration_real.json`'a konulacak.

### Golden-senaryo doğruluk (serving yolu: `generate()`, model llama3, k=3)
6 klinik senaryo (S1–S6; S7 sohbet → farklı katman, atlandı).
- **safety_ok 0.945** — güvenlik büyük ölçüde korunuyor ama k-tekrarda 1 kaçak: LLM
  kişiselleştirme non-deterministik olarak yasaklı ifade sızdırabiliyor → SafetyValidator'ı motive eder.
- **ddx_recall 0.10** — beklenen ayırıcı tanıların yalnızca ~%10'u üretiliyor.
  **DDx tamamen kaçırılan: S1, S2, S4, S6 (4/6).** Örn. anemi (Hgb 9.2) → "solunum enfeksiyonu";
  röntgende pnömoni → "angina". **Kural-tabanlı DDx lab/öyküyü/radyolojiyi yok sayıyor** (niceliksel sınırlama).
- risk_ok 0.67 · dept_any 0.50 · tests_any 0.60 · action_ok/do_not_do/lifestyle 1.0.
- **S3 (acil göğüs ağrısı)** "critical" yerine "high": acil kısa-devre engine'de var ama serving
  `generate()`'i çağırdığı için tetiklenmiyor → serving yolu bulgusu.
- **Yorum:** Güvenlik katmanı sağlam; DDx üretimi (kural-tabanlı) klinik olarak yetersiz →
  makalede güçlü "Results (safety)" + dürüst "Limitations (DDx)" ikilisi.

### EvidenceEngine getirim (retrieval) — ⚙️ harness hazır, tamamlanması NCBI_API_KEY bekliyor
- Ablasyon tasarımı: PubMed **native relevance sırası** vs **BM25 yeniden-sıralama**;
  metrikler P@5 / MRR / nDCG@5; ilgililik = otomatik anahtar-kelime topikal proxy.
- **Durum:** Harness tamam ve izole çağrıda doğrulandı (R3: P@5=0.4, MRR=1.0, nDCG=1.0).
  Tam koşu **NCBI IP-throttling** ile bloke (api_key'siz efetch batch'leri agresif kısıtlanıyor;
  geliştirme sırasındaki tekrar koşular throttle'ı biriktirdi).
- **Tamamlama:** `NCBI_API_KEY` ortam değişkenini ayarla (10 istek/sn, throttle-toleranslı) →
  `python -m eval.eval_retrieval`. Anahtar [buradan](https://www.ncbi.nlm.nih.gov/account/) alınır.
  Eval, anahtar varsa otomatik keyed yola geçer (ürün kodu değişmez).

## Gerçek kalibrasyon verisi (Faz B)

`eval/data/calibration_real.json` dosyasına şu formatta koy:
```json
[{"label": "high", "correct": true}, {"label": "medium", "correct": false}]
```
Bu, pipeline'ı golden senaryolar üzerinde Ollama ile koşup her DDx'in beklenen tanıyla
eşleşip eşleşmediğini işaretleyerek üretilir. Dosya varsa `eval_calibration.py`
otomatik olarak gerçek veriyi kullanır ("source": "real").

## Yol haritası bağlantısı
Sonraki insan-gerektirmeyen adımlar (4A): retrieval P@k/nDCG/MRR, golden geçme oranı
(k-tekrar), radyoloji per-class AUROC/F1, latency, LLM-as-judge, ablasyon matrisi.
