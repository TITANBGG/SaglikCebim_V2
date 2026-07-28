"""
Retrieval değerlendirme sorgu seti + ilgililik (relevance) proxy'si.

Her sorgu bir golden senaryonun klinik konusundan türetilir. İlgililik, UZMAN yargısı
DEĞİL, otomatik ANAHTAR-KELİME TABANLI topikal ilgililiktir: getirilen makalenin
başlık+özeti ilgili İngilizce anahtar kelimelerden birini içeriyorsa "ilgili" sayılır.
Bu sınırlama makalede açıkça belirtilir (proxy relevance).

Sorgu, PubMed'e İngilizce/MeSH terimleriyle gider (query_builder Türkçe→İngilizce çevirir).
"""
from __future__ import annotations

RETRIEVAL_QUERIES: list[dict] = [
    {
        "id": "R1", "scenario": "S1",
        "topic": "Hipertansif başağrısı",
        "query": "hypertension headache elevated blood pressure management",
        "relevance_keywords": ["hypertens", "headache", "blood pressure"],
    },
    {
        "id": "R2", "scenario": "S2",
        "topic": "Demir eksikliği anemisi",
        "query": "iron deficiency anemia ferritin low hemoglobin diagnosis",
        "relevance_keywords": ["anemia", "anaemia", "iron", "ferritin", "hemoglobin", "haemoglobin"],
    },
    {
        "id": "R3", "scenario": "S3",
        "topic": "Akut miyokard enfarktüsü",
        "query": "acute myocardial infarction chest pain coronary syndrome",
        "relevance_keywords": ["myocardial", "coronary", "infarction", "acute coronary", "ischemi", "ischaemi"],
    },
    {
        "id": "R4", "scenario": "S4",
        "topic": "Hipotiroidizm",
        "query": "hypothyroidism elevated TSH thyroid hormone management",
        "relevance_keywords": ["hypothyroid", "thyroid", "tsh", "hashimoto", "thyroiditis", "levothyroxine"],
    },
    {
        "id": "R5", "scenario": "S5",
        "topic": "Akut gastroenterit / IBH",
        "query": "acute gastroenteritis diarrhea inflammatory bowel disease workup",
        "relevance_keywords": ["gastroenteritis", "diarrhea", "diarrhoea", "inflammatory bowel",
                               "colitis", "enteritis", "crohn"],
    },
    {
        "id": "R6", "scenario": "S6",
        "topic": "Pnömoni",
        "query": "community acquired pneumonia consolidation pleural effusion treatment",
        "relevance_keywords": ["pneumonia", "consolidation", "pleural", "respiratory infection",
                               "lower respiratory"],
    },
]


def is_relevant(title: str, summary: str, keywords: list[str]) -> bool:
    """Başlık+özet, ilgili anahtar kelimelerden en az birini içeriyor mu? (proxy)"""
    from eval.text_match import norm
    blob = norm(f"{title} {summary or ''}")
    return any(norm(kw) in blob for kw in keywords)
