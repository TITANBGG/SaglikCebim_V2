"""
Model registry — çok-model değerlendirmesi için tek kaynak (reproducibility eki).

Her model: exact Ollama digest (koşu anında yakalandı), quant, boyut, aile, lisans, tier,
ön-hipotezler (Türkçe/medikal — bunlar İDDİA değil, eval'de doğrulanacak beklentiler).

Digest'ler makalede raporlanır (nicemleme kayması riskine karşı). Harici benchmark
skorları BURAYA konmaz — yalnızca kendi ölçtüğümüz metrikler raporlanır.

Bkz docs/MODEL_SECIM_YOL_HARITASI.md
"""
from __future__ import annotations

# digest/quant/size 2026-07-27'de yerel Ollama /api/tags'ten yakalandı
MODEL_REGISTRY: list[dict] = [
    {
        "model": "llama3:latest", "family": "Meta Llama 3", "params": "8.0B",
        "quant": "Q4_0", "size_gb": 4.7, "digest": "365c0bd3c000",
        "license": "Llama 3 Community + AUP (OSI-open DEĞİL)",
        "tier": "baseline",
        "turkish_prior": "weak", "medical_prior": False,
        "notes": "Streaming'in hardcoded modeli → ECE probu yalnızca burada. Zayıf-Türkçe ankoru.",
    },
    {
        "model": "medgemma:4b", "family": "Gemma 3 (medikal fine-tune)", "params": "4.3B",
        "quant": "Q4_K_M", "size_gb": 3.3, "digest": "9fe4e9a6c9bd",
        "license": "HAI-DEF (Gemma türevi, OSI-open DEĞİL)",
        "tier": "core",
        "turkish_prior": "moderate", "medical_prior": True,
        "notes": "Tek medikal fine-tune. Dil-kayması riski langID ile ölçülür.",
    },
    {
        "model": "gemma2:9b", "family": "Google Gemma 2", "params": "9.2B",
        "quant": "Q4_0", "size_gb": 5.4, "digest": "ff02c3702f32",
        "license": "Gemma custom terms (OSI-open DEĞİL)",
        "tier": "core",
        "turkish_prior": "strong", "medical_prior": False,
        "notes": "Türkçe üst-sınır adayı. MedGemma tabanı DEĞİL (o Gemma 3).",
    },
    {
        "model": "qwen2.5:7b", "family": "Alibaba Qwen2.5", "params": "7.6B",
        "quant": "Q4_K_M", "size_gb": 4.7, "digest": "845dbda0ea48",
        "license": "Apache-2.0",
        "tier": "core",
        "turkish_prior": "moderate", "medical_prior": False,
        "notes": "Apache lisans + güçlü JSON/şema uyumu (Mod B fallback confound'unu azaltır).",
    },
    {
        "model": "qwen3.6:latest", "family": "Alibaba Qwen (MoE)", "params": "36.0B",
        "quant": "Q4_K_M", "size_gb": 23.9, "digest": "07d35212591f",
        "license": "Apache-2.0",
        "tier": "core",
        "turkish_prior": "strong", "medical_prior": False,
        "notes": "Yetenek tavanı. ~24GB → sunucu-tarafı, on-device DEĞİL. Thinking-mode KAPALI şart.",
    },
    {
        "model": "mistral:7b", "family": "Mistral", "params": "7.2B",
        "quant": "Q4_K_M", "size_gb": 4.4, "digest": "6577803aa9a0",
        "license": "Apache-2.0",
        "tier": "comparison",
        "turkish_prior": "weak", "medical_prior": False,
        "notes": "İngilizce-merkezli negatif kutup.",
    },
    {
        "model": "phi3:mini", "family": "Microsoft Phi-3", "params": "3.8B",
        "quant": "Q4_0", "size_gb": 2.2, "digest": "4f2222927938",
        "license": "MIT",
        "tier": "comparison",
        "turkish_prior": "weak", "medical_prior": False,
        "notes": "Deployability alt-sınırı. 4K bağlam → Mod B full-JSON kesilme riski.",
    },
    {
        "model": "aya:8b", "family": "Cohere Aya 23", "params": "8.0B",
        "quant": "F16", "size_gb": 4.8, "digest": "7ef8c4942023",
        "license": "CC-BY-NC 4.0 (ticari deploy YASAK — araştırma-only)",
        "tier": "comparison",
        "turkish_prior": "strong", "medical_prior": False,
        "notes": "Dil-uzmanı ankoru. Deploy önerisi OLARAK sunulamaz (lisans).",
    },
]

CORE_MODELS = [m["model"] for m in MODEL_REGISTRY if m["tier"] in ("core", "baseline")]
CONTROL_MODELS = [m["model"] for m in MODEL_REGISTRY if m["tier"] == "comparison"]
ALL_MODELS = [m["model"] for m in MODEL_REGISTRY]


def get(model: str) -> dict | None:
    return next((m for m in MODEL_REGISTRY if m["model"] == model), None)
