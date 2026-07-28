# report_gen — Rapor üretimi ekseni (görüntü→rapor, sızıntısız)

Danışmanın istediği **ikinci eksen**: görüntüden radyoloji raporu **üret**, SacreBLEU/METEOR/ROUGE ile ölç.
Rapor burada **çıktı/referans** (sınıflandırmadaki gibi girdi değil) → **sızıntısız**.
`multimodal_cxr` kodunu değiştirmez; `data/processed/*.csv` + görüntüleri okur.

## Ortam
Torch'lu Python 3.14 (CUDA): `C:\Users\AliNebiER\AppData\Local\Python\pythoncore-3.14-64\python.exe`
(torch 2.11+cu128, torchvision, GPU RTX 3060 6GB). Ek: `sacrebleu`, `rouge-score`, `nltk` (wordnet/punkt).

## Dosyalar
| Dosya | Ne yapar |
|---|---|
| [`metrics_rrg.py`](metrics_rrg.py) | SacreBLEU(BLEU-1..4)+METEOR+ROUGE-L/1/2. Importable + standalone. |
| [`retrieval_baseline.py`](retrieval_baseline.py) | Baseline #1: dondurulmuş DenseNet-121 → 1-NN retrieval (görüntü→en yakın eğitim raporu) + alt-sınırlar. |
| [`train_decoder.py`](train_decoder.py) | Model #2: DenseNet-121(dondurulmuş)→Transformer decoder (3L, d256, 4.27M), eğitilir. |
| `results/*.json` | Sonuç metrikleri + örnek çıktılar. |
| `cache/` | Görüntü özelliği önbelleği (git dışı, yeniden-üretilebilir). |

## Çalıştırma
```bash
PY="C:\Users\AliNebiER\AppData\Local\Python\pythoncore-3.14-64\python.exe"
"$PY" retrieval_baseline.py          # baseline (hızlı)
"$PY" train_decoder.py --epochs 40   # eğitilmiş decoder
```

## Sonuç (IU X-Ray test, n=493)
| Model | BLEU-4 | METEOR | ROUGE-L |
|---|:--:|:--:|:--:|
| 1-NN retrieval | 0.088 | 0.216 | 0.247 |
| Eğitilmiş decoder | 0.063 | **0.237** | **0.278** |

Yorum: retrieval ≈ rastgele → IU raporları şablonsal (BLEU yanıltıcı); decoder METEOR/ROUGE-L'de daha iyi.
Detay: [`../SONUCLAR_VE_REFRAME.md`](../SONUCLAR_VE_REFRAME.md) §4.
