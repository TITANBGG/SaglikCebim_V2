"""
Güvenlik, gizlilik, klinik acil durum ve veri dürüstlüğü regresyon testleri.
İnceleme raporundaki tüm kritik ve önemli bulguları doğrular.
"""
from __future__ import annotations

import io
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pdfplumber
import pytest
from fastapi.testclient import TestClient

from app.api.v1 import radiology as radiology_api
from app.api.v1 import reports as reports_api
from app.models.report import Report
from app.models.test_result import TestResult as LabTestResult
from app.services.clinical.safety_validator import SafetyValidator, sanitize_free_text
from app.services.clinical.schemas import ClinicalRoadmap, MonitoringPlan


def _register_and_login(client: TestClient, email: str, name: str = "User") -> dict[str, str]:
    client.post(
        "/auth/register",
        json={"email": email, "password": "SafePass123!", "full_name": name},
    )
    res = client.post(
        "/auth/login",
        json={"email": email, "password": "SafePass123!"},
    )
    assert res.status_code == 200, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture(autouse=True)
def mock_llm_and_pubmed(monkeypatch):
    """Testlerin ağ ve yerel Ollama olmadan deterministik çalışmasını sağlar."""
    import app.services.ollama_client as oc
    from app.api.v1 import chatbot as chatbot_api
    from app.services.evidence.pubmed_provider import PubMedProvider

    class DummyOllama:
        def chat(self, system, user, temperature=0.2, format=None, retries=1):
            return "Merhaba, genel sağlık sorunuzu yanıtlıyorum."

    async def empty_pubmed_search(self, query: str, max_results: int = 3):
        return []

    monkeypatch.setattr(oc, "_client", DummyOllama())
    monkeypatch.setattr(chatbot_api, "_search_pubmed_sync", lambda *_a, **_kw: [])
    monkeypatch.setattr(PubMedProvider, "search", empty_pubmed_search)


# ── 1. Sohbet IDOR Koruması ──────────────────────────────────────────────────

def test_chat_session_idor_blocked(client: TestClient):
    headers_a = _register_and_login(client, "user_a@test.com", "Ali")
    headers_b = _register_and_login(client, "user_b@test.com", "Veli")

    res_a = client.post(
        "/api/v1/chatbot/chat",
        json={"message": "midem bulaniyor ve ishalim var", "conversation_history": []},
        headers=headers_a,
    )
    assert res_a.status_code == 200
    session_a = res_a.json()["session_id"]

    # B kullanıcısı A'nın oturumunu okuyamaz
    read_b = client.get(f"/api/v1/chatbot/sessions/{session_a}", headers=headers_b)
    assert read_b.status_code == 404

    # B kullanıcısı A'nın oturumuna mesaj ekleyemez
    write_b = client.post(
        "/api/v1/chatbot/chat",
        json={
            "message": "A oturumuna sizma denemesi",
            "conversation_history": [],
            "session_id": session_a,
        },
        headers=headers_b,
    )
    assert write_b.status_code == 404

    # A kendi oturumunu okuyabilir ve B'nin mesajı orada yoktur
    read_a = client.get(f"/api/v1/chatbot/sessions/{session_a}", headers=headers_a)
    assert read_a.status_code == 200
    contents = " ".join(m["content"] for m in read_a.json())
    assert "sizma denemesi" not in contents


# ── 2. Dosya Gizliliği (/uploads kapalı, UUID ad, sahiplik kontrolü) ─────────

def test_uploads_not_public_and_report_file_protected(client: TestClient):
    headers_a = _register_and_login(client, "file_a@test.com", "Hasta Bir")
    headers_b = _register_and_login(client, "file_b@test.com", "Hasta Iki")

    pdf_bytes = b"%PDF-1.4 gizli tahlil icerigi"
    up = client.post(
        "/reports/upload",
        files={"file": ("gizli_hasta_adi_tahlil.pdf", io.BytesIO(pdf_bytes), "application/pdf")},
        headers=headers_a,
    )
    assert up.status_code == 200
    report_id = up.json()["id"]

    # Diskteki dosya adında hasta adı geçmemeli (UUID olmalı)
    saved_files = [p.name for p in reports_api.UPLOAD_DIR.iterdir() if p.is_file()]
    assert len(saved_files) == 1
    assert "gizli_hasta_adi" not in saved_files[0]

    # Statik /uploads yolu tamamen kapalı olmalı
    pub = client.get(f"/uploads/{saved_files[0]}")
    assert pub.status_code == 404

    # Korumalı uç nokta: tokensız 401, başkasının tokenıyla 404, sahibiyle 200
    assert client.get(f"/reports/{report_id}/file").status_code == 401
    assert client.get(f"/reports/{report_id}/file", headers=headers_b).status_code == 404
    own = client.get(f"/reports/{report_id}/file", headers=headers_a)
    assert own.status_code == 200
    assert own.content == pdf_bytes


@patch("app.api.v1.radiology.radiology_ai")
def test_radiology_heatmap_protected_and_uuid_named(mock_ai, client: TestClient):
    headers_a = _register_and_login(client, "rad_a@test.com", "Rad A")
    headers_b = _register_and_login(client, "rad_b@test.com", "Rad B")

    def fake_analyze(image_path: str, save_dir: str):
        hm_name = "mock_heatmap.jpg"
        (radiology_api.UPLOAD_DIR / hm_name).write_bytes(b"\xff\xd8\xff\xe0fakejpeg")
        return (
            [
                {
                    "finding_type": "Pneumonia",
                    "tr_name": "Pnömoni",
                    "description": "Pnömoni bulgusu",
                    "confidence": 0.74,
                    "severity": "medium",
                    "location": "Sağ alt lob",
                    "suggested_actions": ["Hekim kontrolü"],
                }
            ],
            hm_name,
        )

    mock_ai.analyze.side_effect = fake_analyze
    png_1x1 = (
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDAT\x08\xd7c\xf8\xcf"
        b"\xc0\x00\x00\x00\x02\x00\x01\xe2!\xbc3\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    res = client.post(
        "/radiology/upload",
        files={"file": ("hasta_akciger_rontgeni.png", io.BytesIO(png_1x1), "image/png")},
        headers=headers_a,
    )
    assert res.status_code == 200
    body = res.json()
    image_id = body["image_id"]
    assert body["heatmap_url"] == f"/radiology/{image_id}/heatmap"

    assert client.get(body["heatmap_url"]).status_code == 401
    assert client.get(body["heatmap_url"], headers=headers_b).status_code == 404
    own_hm = client.get(body["heatmap_url"], headers=headers_a)
    assert own_hm.status_code == 200
    assert own_hm.content.startswith(b"\xff\xd8")


# ── 3. Korumasız Test ve Taslak Uç Noktalarının Kaldırılması ─────────────────

def test_unauthenticated_test_and_stub_routes_removed(client: TestClient):
    assert client.post("/api/v1/roadmap/stream-test", json={"message": "test"}).status_code == 404
    assert client.post("/api/v1/roadmap/evidence/test", json={"query": "test"}).status_code == 404
    assert client.get("/notifications/").status_code == 404


# ── 4. Acil Durum Kapsamı ve Kısa Mesaj Önceliği ─────────────────────────────

@pytest.mark.parametrize(
    "emergency_msg",
    [
        "kendimi öldürmek istiyorum",
        "İNTİHAR ETMEK İSTİYORUM",
        "yüzümün bir tarafı kaydı konuşamıyorum",
        "çocuğum ilaç kutusunu içti",
        "nefesim daralıyor dudaklarım morardı",
        "hamileyim ve ağrım var",
        "kalp krizi var",       # <= 20 karakter: netleştirme sorusuna takılmamalı!
        "göğüs ağrısı var",     # <= 20 karakter
    ],
)
def test_emergency_messages_trigger_critical_112(client: TestClient, auth_headers, emergency_msg: str):
    res = client.post(
        "/api/v1/chatbot/chat",
        json={"message": emergency_msg, "conversation_history": []},
        headers=auth_headers,
    )
    assert res.status_code == 200
    data = res.json()
    assert data["type"] == "clinical_roadmap", f"Mesaj clarification/sohbete düştü: {emergency_msg}"
    rm = data["roadmap"]
    assert rm["risk_level"] == "critical"
    assert "112" in rm["immediate_action"]
    assert "112" in data["answer"]


def test_emergency_112_preserved_on_unexpected_exception(client: TestClient, auth_headers, monkeypatch):
    from app.api.v1 import chatbot as chatbot_api

    def broken_user_lookup(*_args, **_kwargs):
        raise RuntimeError("Simüle edilmiş veritabanı çökmesi")

    # DB sorgusu patlasa dahi acil mesajda 112 yanıtı dönmeli
    monkeypatch.setattr(chatbot_api, "get_logger", chatbot_api.get_logger)
    with patch("sqlalchemy.orm.Session.query", side_effect=broken_user_lookup):
        res = client.post(
            "/api/v1/chatbot/chat",
            json={"message": "yüzümün bir tarafı kaydı konuşamıyorum", "conversation_history": []},
            headers=auth_headers,
        )
    assert res.status_code == 200
    body = res.json()
    assert body["type"] == "clinical_roadmap"
    assert body["roadmap"]["risk_level"] == "critical"
    assert "112" in body["answer"]


# ── 5. Niyet Tespiti — Kelime Ortası Yanlış Pozitiflerin Önlenmesi ───────────

@pytest.mark.parametrize(
    "non_clinical_msg",
    [
        "başka bir şey sormak istiyorum",
        "ne kadar süre beklemeliyim",
        "tanıştığımıza çok memnun oldum",
    ],
)
def test_non_clinical_words_do_not_trigger_roadmap(client: TestClient, auth_headers, non_clinical_msg: str):
    res = client.post(
        "/api/v1/chatbot/chat",
        json={"message": non_clinical_msg, "conversation_history": []},
        headers=auth_headers,
    )
    assert res.status_code == 200
    assert res.json()["type"] == "chat_message"


# ── 6. Sahte Yüzde (%91–97) ve Sahte PubMed Yokluğu ──────────────────────────

def test_no_fabricated_confidence_or_fake_pmids(client: TestClient, auth_headers):
    res = client.post(
        "/api/v1/chatbot/chat",
        json={"message": "kalbim biraz çarpıyor ve terliyorum", "conversation_history": []},
        headers=auth_headers,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["type"] == "clinical_roadmap"
    for ddx in body["roadmap"]["differential_diagnosis"]:
        assert ddx.get("calibrated_confidence") is None
    assert "97%" not in body["answer"]
    assert "% = güven skoru" not in body["answer"]
    assert "olasılık" in body["answer"].lower()

    daily = client.get("/articles/daily", headers=auth_headers)
    assert daily.status_code == 200
    assert daily.json()["articles"] == []


# ── 7. SafetyValidator Yasaklı Dozaj Silme ve Doğal Sohbet Süzgeci ───────────

def test_safety_validator_redacts_dosage_and_free_text():
    rm = ClinicalRoadmap(
        risk_level="medium",
        red_flags=[],
        differential_diagnosis=[],
        recommended_departments=["Dahiliye"],
        immediate_action="Günde 2 kez 500 mg amoksisilin için. Bol sıvı tüketin.",
        doctor_visit_plan="Doktora gerek yok, evde tedavi edebilirsiniz.",
        tests_to_discuss=[],
        treatment_topics_to_discuss=["Aspirin 100 mg başlanması", "Beslenme düzeni"],
        treatment_phases=[],
        monitoring_plan=MonitoringPlan(),
        lifestyle_modifications=[],
        do_not_do=["Sigaradan kaçının"],
        follow_up_timeline="",
        evidence_references=[],
    )
    validated = SafetyValidator().validate(rm)
    assert validated.safety_validated is False
    assert "500 mg" not in validated.immediate_action.lower()
    assert "amoksisilin" not in validated.immediate_action.lower()
    assert "Bol sıvı tüketin." in validated.immediate_action
    assert "doktora gerek yok" not in validated.doctor_visit_plan.lower()
    assert all("aspirin" not in t.lower() for t in validated.treatment_topics_to_discuss)

    cleaned, violations = sanitize_free_text("Doktora gerek yok, 500 mg parol alın. Dinlenin.")
    assert violations
    assert "500 mg" not in cleaned.lower()
    assert "parol" not in cleaned.lower()
    assert "Dinlenin." in cleaned


# ── 8. Gerçek PDF Üretimi ve Dashboard En Güncel Gösterge Sıralaması ─────────

def test_real_pdf_generation_and_latest_dashboard_gauge(client: TestClient, auth_headers, db_session):
    up = client.post(
        "/reports/upload",
        files={"file": ("rapor1.pdf", io.BytesIO(b"%PDF-1.4 dummy"), "application/pdf")},
        headers=auth_headers,
    )
    report1_id = int(up.json()["id"])

    r1 = db_session.query(Report).filter(Report.id == report1_id).first()
    user_id = r1.user_id
    now = datetime.now(timezone.utc)

    # Eski sonuç: glukoz = 92.0 (normal)
    db_session.add(
        LabTestResult(
            report_id=report1_id,
            test_name="glukoz",
            original_name="Glukoz",
            value=92.0,
            unit="mg/dL",
            ref_min=70.0,
            ref_max=100.0,
            status="normal",
            created_at=now - timedelta(days=10),
        )
    )
    # Yeni rapor + yeni sonuç: glukoz = 154.0 (high)
    r2 = Report(
        user_id=user_id,
        filename="uuid2.pdf",
        original_filename="rapor2.pdf",
        file_path=r1.file_path,
        status="analyzed",
        created_at=now - timedelta(days=1),
    )
    db_session.add(r2)
    db_session.flush()
    db_session.add(
        LabTestResult(
            report_id=r2.id,
            test_name="glukoz",
            original_name="Glukoz",
            value=154.0,
            unit="mg/dL",
            ref_min=70.0,
            ref_max=100.0,
            status="high",
            created_at=now - timedelta(days=1),
        )
    )
    db_session.commit()
    report2_id = r2.id

    # Dashboard gauge en YENİ değeri (154.0) göstermeli, trend ise eskiden yeniye [92.0, 154.0] olmalı
    mon = client.get("/reports/monitoring?focus_tests=glukoz", headers=auth_headers)
    assert mon.status_code == 200
    mdata = mon.json()
    assert mdata["gauges"][0]["value"] == 154.0
    assert [p["value"] for p in mdata["focus_trends"][0]["points"]] == [92.0, 154.0]

    # İndirilen PDF pdfplumber ile gerçekten açılabilmeli
    pdf_res = client.get(f"/reports/{report2_id}/download-pdf", headers=auth_headers)
    assert pdf_res.status_code == 200
    with pdfplumber.open(io.BytesIO(pdf_res.content)) as pdf:
        assert len(pdf.pages) >= 1
        extracted = pdf.pages[0].extract_text() or ""
        assert "glukoz" in extracted.lower()
        assert "154.0" in extracted


# ── 9. Giriş Rate Limit Koruması (429 Too Many Requests) ─────────────────────

def test_login_rate_limit_enforced(client: TestClient):
    statuses = []
    for _ in range(12):
        r = client.post(
            "/auth/login",
            json={"email": "nobody@test.com", "password": "WrongPassword1!"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses, f"12 hatalı giriş denemesinde 429 dönmedi: {statuses}"
