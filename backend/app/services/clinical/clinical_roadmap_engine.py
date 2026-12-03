from typing import Any, Dict, List
from sqlalchemy.orm import Session
from app.services.clinical.context_builder import ClinicalContextBuilder
from app.services.clinical.roadmap_generator import RoadmapGenerator, symptom_smart_fallback
from app.services.clinical.safety_validator import SafetyValidator
from app.services.clinical.clinical_key_agent import ClinicalKeyAgent
from app.core.logging import get_logger

logger = get_logger("clinical_engine")

# Tüm anahtar kelimeler yalnızca küçük harf ASCII-normalize biçimde tutulur.
_EMERGENCY_KEYWORDS = [
    # Genel acil
    "112",
    "ambulans",
    # Göğüs / kardiyak (AKS, PE, aort diseksiyonu)
    "gogus agri",
    "gogsum agri",
    "gogsumde agri",
    "gogsum siki",
    "gogsumde siki",
    "gogsum bask",
    "gogsumde bask",
    "gogus bask",
    "sol koluma",
    "sol kolum",
    "ceneme vur",
    "soguk terleme",
    "kalp krizi",
    "enfarktus",
    # Nörolojik acil (İnme — FAST)
    "felc",
    "inme",
    "yuzum kaydi",
    "yuzumun bir tarafi",
    "yuzunun bir tarafi",
    "agzim kaydi",
    "agzi kaydi",
    "konusamiyorum",
    "konusamiyor",
    "konusmam bozuldu",
    "konusmakta zorlan",
    "peltek konus",
    "gucsuzluk var",
    "kol gucsuz",
    "kolumu kaldiramiyorum",
    "kolunu kaldiramiyor",
    "yuzum uyus",
    "ani gorme kaybi",
    # Solunum yetmezliği / siyanoz / anafilaksi
    "nefes alam",
    "nefes almakta zorlan",
    "bogazim sis",
    "bogzim sis",
    "bogazim kapan",
    "dilim sisti",
    "yuzum sisti",
    "yutkunamiyorum",
    "morardi",
    "morariyor",
    "dudaklarim mor",
    "dudaklari mor",
    # Zehirlenme / aşırı doz
    "ilac kutusu",
    "kutu ilac",
    "cok ilac icti",
    "cok ilac yuttu",
    "hepsini icti",
    "asiri doz",
    "zehirlen",
    "camasir suyu icti",
    "tarim ilaci",
    # Obstetrik acil
    "hamileyim ve kanam",
    "hamileyim kanam",
    "hamileyim ve agr",
    "gebeyim ve kanam",
    "gebeyim kanam",
    # Bilinç / senkop / nöbet
    "bayil",
    "bilincini kayb",
    "bilinci kayb",
    "bilinc kaybi",
    "havale gecir",
    "nobet gecir",
    # Ciddi kanama
    "kan kusma",
    "kan tukur",
    "durmayan kanama",
    # Genel şiddetli / ani başlangıç
    "cok siddetli agri",
    "dayanilmaz agri",
    "en kotu bas agri",
    "ani basladi",
    # Psikolojik acil / intihar / kendine zarar
    "intihar",
    "kendime zarar",
    "kendine zarar",
    "kendimi oldur",
    "kendini oldur",
    "canima kiy",
    "yasamima son",
    "yasamak istemiyor",
    "olmek istiyor",
]


def normalize_tr_ascii(text: str) -> str:
    """Türkçe büyük/küçük İ-I farkını ve aksanları güvenli biçimde küçük ASCII'ye çevirir."""
    return (
        (text or "")
        .replace("İ", "i")
        .replace("I", "i")
        .lower()
        .replace("\u0307", "")
        .replace("ı", "i")
        .replace("ğ", "g")
        .replace("ü", "u")
        .replace("ş", "s")
        .replace("ö", "o")
        .replace("ç", "c")
        .replace("â", "a")
        .replace("î", "i")
        .replace("û", "u")
    )


def is_emergency_message(message: str) -> bool:
    """Mesajda hayati tehlike / 112 gerektiren acil örüntü olup olmadığını denetler."""
    msg_norm = normalize_tr_ascii(message)
    return any(kw in msg_norm for kw in _EMERGENCY_KEYWORDS)


def build_emergency_roadmap_dict() -> Dict[str, Any]:
    """Kural tabanlı deterministik 112 acil yanıt şeması."""
    return {
        "risk_level": "critical",
        "red_flags": ["Hayatı tehdit edebilecek acil belirti tespit edildi"],
        "differential_diagnosis": [],
        "recommended_departments": ["Acil Servis"],
        "immediate_action": (
            "HEMEN 112'yi ARAYIN veya en yakın acil servise başvurun. "
            "Psikolojik kriz durumlarında 112 veya 183 hattından anında destek alabilirsiniz."
        ),
        "doctor_visit_plan": "Derhal Acil Servis değerlendirmesi gereklidir.",
        "tests_to_discuss": [],
        "treatment_topics_to_discuss": [],
        "treatment_phases": [],
        "treatment_guidance": None,
        "lifestyle_modifications": [],
        "do_not_do": ["Tek başınıza araç kullanmayın", "Belirtilerin geçmesini beklemeyin"],
        "no_data_warning": False,
        "safety_validated": True,
        "disclaimer": "Bu değerlendirme tıbbi tavsiye değildir. Acil durumda derhal 112'yi arayın.",
    }


class ClinicalRoadmapEngine:
    """
    Klinik Yol Haritası Motoru — Acil triyaj kestirmesi + LLM kişiselleştirme + SafetyValidator.
    """

    def __init__(self, db: Session, user_id: int):
        self.db = db
        self.user_id = user_id
        self.context_builder = ClinicalContextBuilder(db, user_id)
        self.generator = RoadmapGenerator()
        self.validator = SafetyValidator()
        self.clinical_key_agent = ClinicalKeyAgent()

    def process_clinical_request(self, message: str, history: List[Any] | None = None) -> Dict[str, Any]:
        try:
            # 1. Önce kural tabanlı acil durum kontrolü (hasta verisi olmasa da çalışır)
            if is_emergency_message(message):
                return build_emergency_roadmap_dict()

            # 2. Bağlam Oluştur
            context = self.context_builder.build_full_context(message, history or [])

            # 3. Hasta verisi tamamen boşsa LLM çağrısı yapmadan güvenli temel yol haritası üret
            _empty_history = context.get("medical_history", "").strip() in (
                "Kronik Hastalıklar: Yok\nAlerjiler: Yok\nMevcut İlaçlar: Yok",
                "",
            )
            _empty_labs = context.get("lab_anomalies", "").strip() in (
                "Anormal kan tahlili bulgusu yok.",
                "",
            )
            _empty_radio = context.get("radiology_findings", "").strip() in (
                "Kayıtlı radyoloji görüntüsü yok.",
                "Kayıtlı radyoloji görüntüsü teknik nedenle analiz edilemedi.",
                "",
            )

            if _empty_history and _empty_labs and _empty_radio:
                fallback = self.validator.validate(symptom_smart_fallback(message))
                result = fallback.model_dump()
                result["no_data_warning"] = False
                result["disclaimer"] = (
                    (result.get("disclaimer") or "")
                    + " Anamnez, tahlil veya radyoloji verilerinizi ekleyerek daha kişiselleştirilmiş analiz alabilirsiniz."
                )
                return result

            # 4. Yol Haritası Üretimi
            roadmap = self.generator.generate(context, original_message=message)

            # 5. ClinicalKey Tedavi Rehberi (Güvenlik denetiminden ÖNCE eklenir; lisans yoksa eklenmez)
            if roadmap.differential_diagnosis and self.clinical_key_agent.cookie:
                treatment_guidance = []
                for ddx in roadmap.differential_diagnosis:
                    guidance = self.clinical_key_agent.get_first_line_treatment(ddx.condition)
                    if guidance and "lisans gerekli" not in guidance.lower():
                        treatment_guidance.append(f"{ddx.condition}: {guidance}")
                if treatment_guidance:
                    roadmap.treatment_guidance = treatment_guidance

            # 6. Son Kapı: Güvenlik Denetimi
            safe_roadmap = self.validator.validate(roadmap)
            return safe_roadmap.model_dump()
        except Exception as e:
            logger.error("[ENGINE ERROR] %s", e, exc_info=True)
            raise e
