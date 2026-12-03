import json
import asyncio
import os
import re
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.logging import get_logger
from app.services.clinical.async_context_builder import AsyncContextBuilder
from app.services.clinical.clinical_roadmap_engine import (
    is_emergency_message,
    build_emergency_roadmap_dict,
)
from app.services.clinical.schemas import ClinicalRoadmap, MonitoringPlan
from app.services.clinical.safety_validator import SafetyValidator
import httpx

logger = get_logger("streaming_roadmap")

OLLAMA_BASE = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_URL = f"{OLLAMA_BASE}/api/chat"
MODEL = os.getenv("OLLAMA_MODEL", "llama3")

SYSTEM_PROMPT = """Sen bir klinik karar destek asistanısın.
YAPMAZSIN: Kesin tanı, reçete, ilaç dozu, antibiyotik önerisi, doktor bypass etme.
YAPARSIN: Risk düzeyi, departman yönlendirme, doktorla görüşülecek başlıklar, kanıtlı yol haritası.
ACİL BELİRTİ VARSA: immediate_action alanının ilk cümlesi 112 veya acil servis yönlendirmesi olmalı.
ÇIKTI KURALI: Sadece geçerli JSON döndür. Markdown yok, açıklama yok, preamble yok.
JSON ŞEMASI (kesin):
{
  "risk_level": "low|medium|high|critical",
  "red_flags": ["string"],
  "differential_diagnosis": [
    {"condition": "string", "confidence": "low|medium|high",
     "supporting_findings": ["string"], "against_findings": ["string"],
     "missing_information": ["string"]}
  ],
  "recommended_departments": ["string"],
  "immediate_action": "string",
  "doctor_visit_plan": "string",
  "tests_to_discuss": ["string"],
  "treatment_topics_to_discuss": ["string"],
  "treatment_phases": [
    {"phase": "immediate|short_term|long_term", "timeframe": "string", "actions": ["string"]}
  ],
  "monitoring_plan": {"parameters": ["string"], "frequency": "string", "red_flag_thresholds": ["string"]},
  "lifestyle_modifications": ["string"],
  "do_not_do": ["string"],
  "follow_up_timeline": "string",
  "evidence_references": [],
  "disclaimer": "Bu değerlendirme tanı veya tedavi yerine geçmez."
}"""


async def stream_roadmap(
    user_id: int,
    message: str,
    db: AsyncSession,
) -> AsyncGenerator[str, None]:
    """Stream clinical roadmap via SSE format (validated before emitting content)."""

    # AŞAMA 0 — Kural tabanlı acil durum kestirmesi
    if is_emergency_message(message):
        yield _sse("status", {"step": "emergency", "message": "Acil belirti saptandı, 112 yönlendirmesi hazırlanıyor..."})
        data = build_emergency_roadmap_dict()
        data.pop("no_data_warning", None)
        emergency_rm = ClinicalRoadmap(**data)
        yield _sse("roadmap", emergency_rm.model_dump(mode="json"))
        yield _sse("done", {"status": "success"})
        return

    # AŞAMA 1 — Bağlam inşa et
    yield _sse("status", {"step": "context", "message": "Hasta profili yükleniyor..."})
    await asyncio.sleep(0.02)

    try:
        builder = AsyncContextBuilder(db)
        context = await builder.build(user_id)
    except Exception as e:
        logger.error("Streaming hasta profili hatası: %s", e)
        yield _sse("error", {"message": "Hasta profili yüklenemedi."})
        yield _sse("done", {"status": "error"})
        return

    yield _sse("status", {"step": "context_done", "message": "Profil yüklendi"})

    # AŞAMA 2 — Ollama çağrısı (güvenlik doğrulamasından ÖNCE ham token akıtılmaz)
    yield _sse("status", {"step": "llm", "message": "Klinik analiz yapılıyor..."})

    user_prompt = f"""Hasta şikayeti: {message}

{context.to_prompt_text()}

Yukarıdaki bilgilere dayanarak kişiye özel ClinicalRoadmap JSON üret.
Hastanın mevcut ilaçları, alerjileri ve kronik hastalıklarını göz önünde bulundur.
Acil durum varsa immediate_action'da ilk olarak 112 yönlendirmesi yap."""

    accumulated_json = ""

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            async with client.stream(
                "POST",
                OLLAMA_URL,
                json={
                    "model": MODEL,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt},
                    ],
                    "stream": True,
                    "format": "json",
                    "options": {"temperature": 0.1},
                },
            ) as response:
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        chunk = json.loads(line)
                        token = chunk.get("message", {}).get("content", "")
                        if token:
                            accumulated_json += token
                        if chunk.get("done"):
                            break
                    except json.JSONDecodeError:
                        continue

    except Exception as e:
        logger.warning("Streaming Ollama hatası: %s", e)
        yield _sse("status", {"step": "llm_error", "message": "Dil modeli erişilemedi, güvenli şablon uygulanıyor..."})
        accumulated_json = ""

    # AŞAMA 3 — Parse
    yield _sse("status", {"step": "parsing", "message": "Yol haritası oluşturuluyor..."})
    roadmap = _parse_roadmap(accumulated_json)

    # AŞAMA 4 — Safety validation (yasaklı içerik silinir, acil uyarı enjekte edilir)
    yield _sse("status", {"step": "validating", "message": "Güvenlik kontrolü yapılıyor..."})
    validator = SafetyValidator()
    safe_roadmap = validator.validate(roadmap)

    if safe_roadmap.safety_violations:
        yield _sse("safety_warning", {"violations": safe_roadmap.safety_violations})

    # AŞAMA 5 — Doğrulanmış roadmap (yapay yüzde normalizasyonu YOK)
    yield _sse("roadmap", safe_roadmap.model_dump(mode="json"))
    yield _sse("done", {"status": "success"})


def _sse(event: str, data: dict) -> str:
    """Format SSE message."""
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _parse_roadmap(raw_json: str) -> ClinicalRoadmap:
    """Parse LLM JSON response into ClinicalRoadmap."""
    if not raw_json or len(raw_json) < 50:
        return _fallback_roadmap()

    try:
        cleaned = raw_json.strip()

        if cleaned.startswith("```"):
            parts = cleaned.split("```")
            cleaned = parts[1] if len(parts) > 1 else cleaned
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()

        json_match = re.search(r"\{[\s\S]*\}(?=\s*$|\s*\n|\s*`)", cleaned)
        if json_match:
            cleaned = json_match.group(0)

        data = json.loads(cleaned)

        if "treatment_phases" in data and isinstance(data["treatment_phases"], list):
            for phase in data["treatment_phases"]:
                if isinstance(phase, dict) and "phase" in phase:
                    phase_val = phase.get("phase", "").lower()
                    if phase_val == "short term":
                        phase["phase"] = "short_term"
                    elif phase_val == "long term":
                        phase["phase"] = "long_term"
                    elif phase_val == "immediate term":
                        phase["phase"] = "immediate"

        return ClinicalRoadmap.model_validate(data)
    except Exception as exc:
        logger.warning("Streaming roadmap parse hatası: %s", exc)
        return _fallback_roadmap()


def _fallback_roadmap() -> ClinicalRoadmap:
    """Safe fallback roadmap when parsing fails."""
    return ClinicalRoadmap(
        risk_level="medium",
        red_flags=[],
        differential_diagnosis=[],
        recommended_departments=["Aile Hekimi"],
        immediate_action="Lütfen bir sağlık kuruluşuna başvurun.",
        doctor_visit_plan="En kısa sürede aile hekiminize danışın.",
        tests_to_discuss=[],
        treatment_topics_to_discuss=[],
        treatment_phases=[],
        monitoring_plan=MonitoringPlan(
            parameters=[], frequency="", red_flag_thresholds=[]
        ),
        lifestyle_modifications=[],
        do_not_do=[],
        follow_up_timeline="",
        evidence_references=[],
        safety_validated=False,
        disclaimer="Sistem bu sefer yanıt üretemedi. Lütfen bir hekime başvurun.",
        debug_trace=["fallback_roadmap_triggered"],
    )
