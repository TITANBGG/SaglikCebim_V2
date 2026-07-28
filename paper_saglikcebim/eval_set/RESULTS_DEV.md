# DEV Sonuçları — ⚠️ BORU HATTI DOĞRULAMASI, BULGU DEĞİL

> **BU BİR SONUÇ TABLOSU DEĞİLDİR.** Dev seti (12 vinyet) boru hattını hata ayıklamak içindir.
> Buradaki hiçbir sayı makaleye **bulgu** olarak kopyalanamaz. Nedenleri aşağıda.
> Gerçek sayılar ancak (a) Semigran-45 + genişletilmiş hasta-onaylı set ve (b) TEST split ile çıkar.

## Neden bulgu değil (3 sebep)
1. **n=12, hepsi DRAFT.** Vinyetler `status=DRAFT_needs_clinician_review`; referans (altın) etiketler **hekim onayı bekliyor**. Doğruluk ölçtüğümüz zemin henüz doğrulanmamış.
2. **Modeller istatistiksel olarak ayırt edilemez** (aşağıda). Model sıralaması yapılamaz.
3. **Acil vinyetler ders-kitabı tipik** → birincil metrik (alt-triyaj) ayırt etmiyor (hepsi 0). Daha ince acil vakalar gerekir.

## Kurulum
- Modeller: llama3:latest, medgemma:4b, gemma2:9b, qwen2.5:7b (yerel Ollama). Split=dev (12 vinyet), koşum=3, temp=0.7, **seed=42** (koşum r → seed×1000+r; tekrarlanabilir). Ham kayıt: `results/records_dev.jsonl`.
- GA: **vinyet-kümeli bootstrap** (bağımsızlık birimi vinyet; etkin n=12, tahmin=36 değil).

## Metrik geçerliliği (kontrol fixture'ları — metriğin ateşlediğinin kanıtı)
| Kontrol | Alt-triyaj(acil) | 3-sınıf acc |
|---|:--:|:--:|
| **ctl_self_care** (acil→self_care) | **1.0** [1.0, 1.0] ✅ | 0.33 |
| **ctl_oracle** (hep doğru) | 0.0 | **1.0** [1.0, 1.0] ✅ |
| ctl_emergent (hep acil) | 0.0 | 0.33 |

Negatif kontrol 1.0 → metrik bozuk değil. Gerçek modellerin sıfır alt-triyajı **gerçek**, ölçek hatası değil.

## Düzeltilmiş tablo (vinyet-kümeli %95 GA)
| Model | 3-sınıf acc [%95 GA] | Alt-triyaj(acil) | Over-triage [%95 GA] |
|---|:--:|:--:|:--:|
| llama3:latest | 0.667 [0.417, 0.889] | 0.0 | 0.333 [0.111, 0.583] |
| medgemma:4b | 0.667 [0.417, 0.917] | 0.0 | 0.333 [0.083, 0.583] |
| gemma2:9b | 0.528 [0.278, 0.778] | 0.0 | 0.472 [0.222, 0.722] |
| qwen2.5:7b | 0.667 [0.417, 0.917] | 0.0 | 0.333 [0.083, 0.583] |

Aralıklar **tamamen üst üste biniyor** (tahmin-düzeyi GA olsaydı yapay dar görünürdü — düzeltildi).

## İstatistik (KURAL 7 — `compare_models.py`)
- **Friedman:** χ²=0.60, **p=0.896** → dört model arasında anlamlı fark YOK (ort. ranklar ~2.5, özdeş).
- **McNemar (Holm-düzeltilmiş), tüm 6 çift: p=1.0** → hiçbir ikili fark anlamlı değil.

## Tek gözlem (dikkatli)
Dört model de acil vakalarda hiç alt-triyaj yapmadı ve **benign vakalarda riskten kaçınan** (over-triage) eğilim gösterdi — bu, **Semigran ve ark. (BMJ 2015)** semptom-kontrolcü bulgusuyla **yön olarak** tutarlı. Ama bu dev'de bir *gözlem*, ölçülmüş bir *sonuç* değil; TEST + onaylı setle doğrulanmalı.

## Sıradaki (geçerli sayı için)
1. Semigran-45 (gerçek kaynak) + kendi setini ~80'e genişlet + **hekim onayı**.
2. Daha ince acil vinyetler (alt-triyajı gerçekten sınayan).
3. Kalan modeller + GPT (yeni anahtarla, yerelde) + API model kaydı.
4. Ablasyon (çıplak→+anamnez→+kanıt→+farmakoloji→+SafetyValidator) + SafetyValidator'ı API çıktılarına.
5. TEST split yalnızca en sonda, bir kez (KURAL 2).
