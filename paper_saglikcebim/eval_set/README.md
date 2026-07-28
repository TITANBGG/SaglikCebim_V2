# eval_set — Makalenin asıl test verisi + değerlendirme altyapısı

LLM triyaj/tanı karşılaştırması için değerlendirme seti ve harness. Projeyi **değiştirmez** (salt-okunur).
Şema/politika: [`VINYET_SEMASI.md`](VINYET_SEMASI.md). DEĞİŞMEZ KURALLAR bu çatıya gömülü.

## Dosyalar
| Dosya | Ne |
|---|---|
| [`vignettes/vignettes.dev.json`](vignettes/) | **DEV** set — ayar (prompt/eşik/model seçimi) yalnız burada |
| [`vignettes/vignettes.test.json`](vignettes/) | **TEST** set — mühürlü; yalnız en sonda (KURAL 2) |
| `vignettes/needs_revision.json` | Doğrulamada uyuşmayan adaylar (şu an boş) |
| [`triage_metrics.py`](triage_metrics.py) | Alt-triyaj (birincil) + 3-sınıf acc/confusion + top-1/3/20 tanı + bayrak oranları, hepsi %95 GA |
| [`stats_ext.py`](stats_ext.py) | McNemar, Friedman+Nemenyi, non-inferiority (Δ önceden ilan) — `backend/eval/metrics.py`'yi tamamlar |
| [`run_eval.py`](run_eval.py) | Harness: vinyet×model×≥3 koşum + varyans; `--fixture` (modelsiz) / `--ollama` |
| [`contamination_check_evalset.py`](contamination_check_evalset.py) | KURAL 1: vinyet prompt/few-shot'ta geçerse exit 1 |
| `_ingest_pilot.py` | Tek-seferlik: pilot workflow çıktısını dev/test'e böldü |

## Pilot durum (DRAFT)
- **18 orijinal Türkçe vinyet** (kendi setimiz), 3-sınıf dengeli: DEV 12 (4/4/4), TEST 6 (2/2/2).
- Her biri **bağımsız çekişmeli klinik doğrulamadan** geçti (şüpheci acil-hekimi ajanı); 18/18 tutarlı.
- ⚠️ **status = DRAFT_needs_clinician_review** — makalede kullanılmadan önce **gerçek radyolog/hekim onayı şart.**
- Tanı adı vinyet metninde geçmez; kontaminasyon kontrolü temiz.

## Çalıştırma
```
py eval_set/stats_ext.py                    # istatistik testleri (self-test)
py eval_set/triage_metrics.py               # metrik self-test
py eval_set/contamination_check_evalset.py  # Kural-1 denetimi
py eval_set/run_eval.py --fixture --runs 3  # boru hattı (modelsiz)
py eval_set/run_eval.py --ollama --split dev --models llama3:latest,gemma2:9b --runs 3
```

## Eksik / sıradaki (dürüst)
- **Semigran-45 & Levine-48:** içerik **uydurulmayacak** — BMJ eki / gerçek kaynak gerekir (sen sağla veya web-doğrulama). Şema slotu hazır.
- Kendi setini **~80'e** genişlet + hepsine klinik onay.
- Çeviri KK (ileri+geri çeviri) Semigran/Levine geldiğinde.
- API modelleri (GPT-5/Opus 5/Gemini) registry'ye + gerçek çok-model koşum.
- Ablasyon (çıplak→+anamnez→+kanıt→+farmakoloji→+SafetyValidator) + SafetyValidator'ı API çıktılarına uygulama.
