<div align="center">
  <img src="frontend/public/logo.svg" alt="SağlıkCebim Logo" width="110"/>

  <h1>SağlıkCebim</h1>
  <p><strong>Türkçe Klinik Karar Destek Prototipi ve Yerel Yapay Zekâ Sağlık Asistanı</strong></p>
  <p>Tahlil PDF ayrıştırma, akciğer röntgeni analizi, güvenlik doğrulayıcılı klinik yol haritası ve PubMed kanıt erişimi.</p>

  <p>
    <img src="https://img.shields.io/badge/Python-3.11-3776AB?logo=python&logoColor=white" alt="Python 3.11"/>
    <img src="https://img.shields.io/badge/FastAPI-005571?logo=fastapi&logoColor=white" alt="FastAPI"/>
    <img src="https://img.shields.io/badge/React-18.3-20232A?logo=react&logoColor=61DAFB" alt="React 18.3"/>
    <img src="https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white" alt="TypeScript"/>
    <img src="https://img.shields.io/badge/PyTorch-2.1+-EE4C2C?logo=pytorch&logoColor=white" alt="PyTorch"/>
    <img src="https://img.shields.io/badge/PostgreSQL-15-316192?logo=postgresql&logoColor=white" alt="PostgreSQL 15"/>
    <img src="https://img.shields.io/badge/Docker-2CA5E0?logo=docker&logoColor=white" alt="Docker"/>
    <img src="https://img.shields.io/badge/Llama_3-via_Ollama-blueviolet" alt="Llama 3"/>
    <img src="https://img.shields.io/badge/License-MIT-yellow" alt="MIT License"/>
  </p>
</div>

---

> [!CAUTION]
> **Tıbbi Uyarı.** Bu proje akademik araştırma ve bitirme projesi gösterimi amacıyla geliştirilmiş bir prototiptir. Tıbbi cihaz değildir; hekim muayenesi, tanı veya tedavisinin yerine kullanılamaz. Acil durumlarda derhal **112** aranmalıdır.

## Genel Bakış

SağlıkCebim; kan tahlili PDF raporlarını, akciğer röntgenlerini, hasta anamnezini ve serbest metin şikâyetlerini tek bir gizlilik-öncelikli arayüzde birleştiren Türkçe klinik karar destek prototipidir:

- **Yerel LLM (Gizlilik-Öncelikli):** Dil modeli [Ollama](https://ollama.com) (`llama3`) üzerinden yerelde çalışır; hasta metinleri dış bulut servislerine gönderilmez.
- **Deterministik Acil Kestirmesi:** İnme (FAST), akut koroner sendrom, solunum yetmezliği/siyanoz, zehirlenme ve intihar/kriz ifadeleri LLM'e gitmeden doğrudan **112 Acil Servis** yönlendirmesi üretir.
- **Zorunlu Güvenlik Katmanı (`SafetyValidator`):** Üretilen tüm klinik yol haritaları ve sohbet yanıtları kullanıcıya ulaşmadan önce yasaklı ilaç/dozaj/reçete kalıplarından temizlenir ve risk-eylem tutarlılığı denetlenir.

## Mimari ve Gerçek İstek Akışı

```mermaid
flowchart TD
    subgraph Client["İstemci"]
        UI["React 18 + Vite + TypeScript"]
    end

    subgraph API["FastAPI Backend"]
        AUTH["JWT + Ortak SlowAPI Rate Limiter"]
        CHAT["/api/v1/chatbot ve /api/v1/roadmap"]
        REP["/reports ve /radiology (Korumalı Dosya Erişimi)"]
    end

    subgraph Clinical["Klinik Servis Katmanı"]
        EMG["Acil Durum Triyaj Kestirmesi (ASCII-Normalize)"]
        CRE["ClinicalRoadmapEngine + RoadmapGenerator"]
        ODA["OllamaDiagnosisAgent (Doğal Sohbet)"]
        PH["PharmacologyAgent (Anamnez İlaç Etkileşimi)"]
        SV["SafetyValidator (Yasaklı İçerik Silme ve Tutarlılık)"]
    end

    subgraph External["Yerel Model ve Kanıt"]
        OL["Ollama (Llama 3)"]
        PM["NCBI PubMed E-utilities + BM25"]
        RAD["RadiologyAI (EfficientNet-B4 + Grad-CAM)"]
    end

    UI -->|Bearer JWT| AUTH --> CHAT & REP
    CHAT --> EMG
    EMG -->|Normal / Klinik| CRE & ODA
    CRE --> OL & PM
    ODA --> OL
    CRE --> SV
    ODA --> SV
    REP --> RAD & PM
```

### Klinik Sohbet Boru Hattı

1. **`is_emergency_message` (`clinical_roadmap_engine.py`):** Mesajı Türkçe-ASCII normalize ederek hayati tehlike kalıplarını tarar; eşleşmede gecikmesiz `critical` risk ve 112 yönlendirmesi döndürür.
2. **`ClinicalRoadmapEngine` & `RoadmapGenerator`:** Semptom grubuna göre yapılandırılmış temel yol haritası oluşturur; hastanın kayıtlı anamnez, anormal kan tahlili veya analiz edilmiş radyoloji bulgusu varsa yerel Llama 3 modeliyle kişiselleştirir. Yanıltıcı sayısal yüzde üretmez; yalnızca nitel olasılık düzeyi (*Düşük / Orta / Yüksek*) gösterir.
3. **`OllamaDiagnosisAgent`:** Klinik şikâyet içermeyen genel sağlık sorularını hasta bağlamıyla Türkçe yanıtlar.
4. **`PharmacologyAgent`:** Anamnez ekranında hastanın mevcut ilaçlarıyla yeni eklenen etken maddeler arasındaki etkileşimleri kontrol eder.
5. **`SafetyValidator`:** İlaç dozu, reçete ifadesi veya *"doktora gerek yok"* türevi yasaklı kalıpları tespit edip metinden temizler; kritik riskte 112 yönlendirmesini zorunlu kılar.

## Temel Modüller

- **Türkçe Tahlil PDF Ayrıştırıcı (`services/pdf_parser.py`, `services/report_interpreter.py`):** `pdfplumber` ve Türkçe laboratuvar formatlarına uyarlanmış regex kurallarıyla tahlil sonuçlarını çıkarır, referans aralıklarına göre yorumlar ve `reportlab` ile indirilebilir özet PDF üretir.
- **Radyoloji Analizi (`services/radiology_ai.py`, `ml/`):** NIH ChestX-ray14 sınıfları için `EfficientNet-B4` çıkarımı ve Grad-CAM ısı haritası üretir. Model ağırlıkları (`backend/models/chestxray_v2_best.pt`) mevcut değilse sahte "normal" sonucu üretmez; durumu açıkça `failed` olarak raporlar.
- **Kanıt Arama (`services/evidence/`):** NCBI PubMed E-utilities üzerinden gerçek literatür araması yapar ve sonuçları BM25 ile sıralar.
- **Veri Gizliliği:** Yüklenen tüm PDF ve röntgen dosyaları rastgele UUID adlarıyla saklanır ve yalnızca oturum sahibine JWT doğrulamalı uç noktalardan sunulur.

## Kurulum ve Çalıştırma

### Ön Koşullar
- Python 3.11+
- Node.js 20/22+
- Yerel LLM için [Ollama](https://ollama.com): `ollama pull llama3`

### Yerel Çalıştırma

Backend:
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # SECRET_KEY değerini doldurun
uvicorn app.main:app --reload --port 8000
```

Frontend:
```bash
cd frontend
npm install
npm run dev
```

### Test ve Doğrulama

```bash
# Backend birim ve güvenlik testleri
cd backend
SECRET_KEY=test-secret pytest tests/

# Güvenlik doğrulayıcı ve kontaminasyon denetimi
python -m eval.eval_safety_validator
python ../paper_saglikcebim/contamination_check.py

# Frontend tip kontrolü ve derleme
cd ../frontend
npm run typecheck
npm run build
```

## Bilinen Sınırlamalar

- **Klinik kullanım dışı prototip:** Çıktılar tıbbi tanı veya tedavi amacıyla doğrulanmamıştır.
- **Radyoloji ağırlıkları:** Boyut nedeniyle `.pt` model ağırlıkları Git deposunda yer almaz; `backend/models/` altına eklendiğinde aktifleşir.
- **Harici lisanslı kaynaklar:** UpToDate ve ClinicalKey sağlayıcıları kurumsal kimlik bilgisi gerektirir; tanımlanmadığında kanıt araması yalnızca PubMed E-utilities üzerinden çalışır.

## Lisans

[MIT Lisansı](LICENSE) kapsamında sunulmaktadır.
