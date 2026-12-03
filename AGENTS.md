# AGENTS.md — SağlıkCebim için ajan rehberi

Bu dosya, bu repoda çalışacak yapay zekâ ajanları (Claude Code, Codex, Cursor vb.) içindir.
Amaç: projeyi baştan keşfetmeden doğru dosyaya gitmek, bilinen tuzaklara düşmemek.
İnsan okuru için genel tanıtım [README.md](README.md)'de.

## 1. Proje bir bakışta

Türkçe klinik karar destek sistemi (bitirme projesi + akademik makale çalışması). Prototip — tıbbi cihaz değil.

| Katman | Yer | Teknoloji |
|---|---|---|
| Backend API | `backend/app/` | FastAPI, SQLAlchemy 2, SQLite (dev) |
| LLM | `backend/app/services/ollama_*.py` | Yerel Ollama, varsayılan `llama3:latest` |
| Radyoloji | `backend/app/services/radiology_ai.py`, `backend/ml/` | PyTorch, EfficientNet-B4, Grad-CAM |
| Kanıt arama | `backend/app/services/evidence/` | PubMed E-utilities, BM25 |
| Frontend | `frontend/src/` | React 18, Vite, TypeScript, Tailwind, Radix/shadcn |
| Akademik değerlendirme | `backend/eval/`, `paper_*/`, `makale/`, `results/` | saf Python metrik hattı |

## 2. Dizin haritası (nereye bakmalı)

```
backend/app/
  main.py                    # FastAPI app, router kayıtları, rate limiter
  api/v1/*.py                # HTTP uç noktaları (her alan bir dosya)
  core/                      # database.py, security.py (JWT), dependencies.py, logging.py
  models/                    # SQLAlchemy modelleri (user, report, anamnesis, radiology_*, roadmap_session ...)
  schemas/                   # Pydantic yanıt şemaları
  services/
    diagnosis_agent.py       # Sohbet orkestratörü (çok-ajanlı hattın girişi)
    clinical/                # roadmap engine, safety_validator, pharmacology_agent, confidence_calibrator
    evidence/                # pubmed/uptodate/clinicalkey sağlayıcıları, BM25 ranker
    pdf_parser.py            # Türkçe lab PDF ayrıştırma (pdfplumber + regex)
    report_interpreter.py    # Lab değerlerini referans aralığa göre yorumlama
    radiology_ai.py          # X-ray çıkarımı
backend/tests/               # pytest; conftest.py bellek-içi SQLite kurar
backend/eval/                # Makale metrikleri (bkz. backend/eval/README.md)
backend/ml/                  # X-ray eğitim/değerlendirme betikleri
frontend/src/app/pages/      # Sayfalar: Dashboard, NeyimVar (sohbet), PDFAnaliz, Radyoloji, Anamnez, Trendler, Makaleler, SusAnketi
frontend/src/api/client.ts   # Axios istemcisi; VITE_API_URL || http://127.0.0.1:8000
paper_saglikcebim/           # Makale bütünlük araçları (salt-okunur analiz)
paper_multimodal_cxr/        # Multimodal CXR makale analizleri
makale/                      # Makale taslağı, tablolar, figürler
results/blockers.md          # Değerlendirme bütünlüğü denetimi (B1–B5) — makale işine başlamadan oku
docs/                        # Güncel planlar/yol haritaları (MAKALE_YOL_HARITASI.md, MODEL_SECIM_YOL_HARITASI.md ...)
docs/turkish_notes/          # Eski raporlar ve notlar (tarihsel; bazıları docs/ ile aynı içerik)
```

`frontend/src/app/components/ui/` hazır shadcn bileşenleridir — gerekmedikçe okuma/düzenleme.
`frontend/new-src/` ve `frontend/dev-dist/` kullanılmayan artıklardır.

## 3. Çalıştırma

Ön koşul: Python 3.11 (3.12 de çalışır), Node 22, Ollama + `ollama pull llama3`.

```bash
# Backend (backend/ içinden)
python -m venv .venv && .venv\Scripts\activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                               # en az SECRET_KEY doldurulmalı
uvicorn app.main:app --reload --port 8000            # http://127.0.0.1:8000/docs

# Frontend (frontend/ içinden)
npm install
npm run dev                                          # http://127.0.0.1:5173

# Docker
docker compose up --build                            # dev
docker compose -f docker-compose.prod.yml up --build # prod (Postgres + Nginx)
```

`SECRET_KEY` yoksa uygulama import anında `RuntimeError` verir (`core/security.py`).

## 4. Test ve doğrulama

```bash
cd backend
SECRET_KEY=test pytest tests/test_safety_validator.py tests/test_auth.py tests/test_parser.py   # hızlı, ağsız
SECRET_KEY=test pytest tests/                                                                   # tümü
python -m eval.eval_safety_validator     # ağ/Ollama gerektirmez, deterministik
python -m eval.eval_calibration
py paper_saglikcebim/contamination_check.py   # repo kökünden; exit!=0 = eval verisi prompt'a sızmış
```

- Ollama gerektiren testler/eval'ler (`eval_golden_correctness`, golden/roadmap testleri) Ollama kapalıyken başarısız olur — bu kod hatası değildir.
- CI (`.github/workflows/ci.yml`) yalnız backend'i çalıştırır; pytest adımı `continue-on-error: true`, yani yeşil CI testlerin geçtiği anlamına gelmez.
- Frontend'de test yok; doğrulama için `npm run build` kullan.

## 5. Bilinen tuzaklar (önce bunları oku)

1. **Eski yol adları.** `scripts/*.ps1`, `start-*.cmd`, `QUICKSTART.md` ve bazı dokümanlar `backend (1)/` ve `(1).runtime/` yollarını kullanır. Gerçek klasör `backend/`. Bu betikler düzeltilmeden çalışmaz; QUICKSTART'taki `START.bat` kökte değil, `backend/START.bat`'tır.
2. **Veritabanı sabit kodlu.** `core/database.py` `sqlite:///./dev.db` kullanır ve `DATABASE_URL`'i okumaz. `.env.example` ve `docker-compose.prod.yml` Postgres varsayar ama uygulama ona bağlanmaz.
3. **Model ağırlıkları repoda yok.** `radiology_ai.py` sırasıyla `RADIOLOGY_MODEL_PATH`, `backend/models/chestxray_efficientnet_b4_best.pt`, `chestxray_densenet121_best.pt` ve eski `chestxray_v2_best.pt` dosyalarını arar; mimariyi checkpoint config'inden, eşikleri `<ad>_youden_thresholds.json`'dan okur. Hiçbiri yoksa radyoloji uç noktası hata verir. Ağırlıkları uydurma veya indirmeye çalışma — kullanıcıya sor. `ml/train_v2.py` kullanımdan kaldırıldı (hasta sızıntısı + test setinde eşik); eğitim yalnız `ml/train.py` ile yapılır.
4. **Bozuk eski testler.** `test_comprehensive.py`, `test_detection_report.py`, `test_inference.py`, `test_perclass.py`, `test_threshold.py` var olmayan `app.services.radiology.*` paketini import eder. Toplu pytest'te bunlar collection hatası verir; `--ignore` ile hariç tut.
5. **Router önekleri tutarsız.** Bazıları `/api/v1/...` (anamnesis, chatbot, roadmap, evidence, survey), bazıları kökte (`/auth`, `/reports`, `/articles`, `/radiology`, `/notifications`, `/patient`). Yeni uç nokta eklerken `main.py`'deki mevcut deseni koru, frontend çağrısını buna göre yaz.
6. **README ile kod farkı.** README "28 test modülü", "Postgres hedefi" gibi ifadeler içerir; tek doğruluk kaynağı koddur.
7. **Windows ortamı.** Geliştirici Windows kullanıyor; betikler PowerShell/CMD. Yol örneklerinde ters eğik çizgi ve `.venv\Scripts\` geçerli.

## 6. Kurallar

- **Güvenlik katmanı.** `services/clinical/safety_validator.py` ve `pharmacology_agent.py` ilaç adı/dozaj ve "doktora gerek yok" türü çıktıları engeller, acil durumlarda 112 yönlendirmesi yapar. Bu kuralları gevşeten bir değişiklik yapma; değiştirirsen `tests/test_safety_validator.py` ve `eval.eval_safety_validator` ile ölç ve sonucu raporla.
- **Değerlendirme bütünlüğü (makale).** Eval senaryoları (golden, `tests/test_cases.json`, `paper_saglikcebim/eval_set/`) hiçbir prompt'a veya few-shot örneğine girmemeli. Prompt değiştirdikten sonra `contamination_check.py` çalıştır. `paper_*` klasörleri proje koduna dokunmaz, yalnız okur — bu ayrımı koru.
- **Metrik uydurma.** `backend/eval/results/*.json` ve `makale/sonuclar/` dosyaları gerçek koşum çıktısıdır. Elle düzenleme; yeniden üretmek için ilgili betiği çalıştır. Önceki raporlanmış sayıların (ör. ECE) yeniden üretilemediği `results/blockers.md`'de belgelenmiştir.
- **Sırlar.** `.env` commit'lenmez (gitignore'da). Hasta verisi, gerçek PDF/X-ray ve `uploads/` repoya girmez.
- **Dil.** Kullanıcıya dönük metinler ve doküman Türkçe; kod tanımlayıcıları İngilizce.
- **Git.** Varsayılan dal `main`, remote `TITANBGG/SaglikCebim_V2`. Kullanıcı istemedikçe commit/push yapma. Commit mesajları kısa, `tip: açıklama` biçiminde (ör. `docs: ...`, `fix: ...`).

## 7. Sık görevler için başlangıç noktaları

| Görev | Başla |
|---|---|
| Sohbet yanıtı / klinik akış | `services/diagnosis_agent.py` → `services/clinical/clinical_roadmap_engine.py` |
| Yasaklı çıktı / acil yönlendirme | `services/clinical/safety_validator.py` |
| Lab PDF'i yanlış ayrıştırılıyor | `services/pdf_parser.py`, test: `tests/test_parser.py` |
| Lab değeri yorumu | `services/report_interpreter.py`, `services/medical_knowledge.py` |
| Yeni DB alanı | `app/models/` + `backend/alembic/versions/` (migration) |
| Yeni sayfa | `frontend/src/app/pages/` + `App.tsx` switch'i + `components/AppSidebar.tsx` |
| LLM modeli/zaman aşımı | env: `OLLAMA_MODEL`, `OLLAMA_BASE_URL`, `OLLAMA_TIMEOUT` (`services/ollama_client.py`) |
| Makale metriği | `backend/eval/README.md`, `makale/README.md`, `paper_saglikcebim/README.md` |
