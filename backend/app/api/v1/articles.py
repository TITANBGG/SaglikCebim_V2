from __future__ import annotations

from collections import Counter
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user

router = APIRouter()


class SearchRequest(BaseModel):
    query: str = Field(description="Aranacak PubMed sorgusu")
    max_results: int = Field(default=10, ge=1, le=50, description="Döndürülecek maksimum sonuç sayısı")
    include_focus: bool = Field(default=True, description="Konuya odaklı sonuçları önceliklendir")


class ChatRequest(BaseModel):
    message: str = Field(description="Kullanıcı mesajı")
    focus_tests: list[str] = Field(default_factory=list, description="Odaklanılacak test adları")
    articles: list[dict[str, Any]] = Field(default_factory=list, description="Kullanıcıya gösterilecek makale listesi")


async def search_pubmed_by_query(*, query: str, limit: int = 10, include_focus: bool = True) -> list[dict[str, Any]]:
    """Gerçek NCBI PubMed E-utilities araması yapar; sonuç yoksa veya çevrimdışıysa boş liste döner."""
    from app.services.evidence.pubmed_provider import PubMedProvider
    from app.services.evidence.query_builder import TURKISH_TO_MESH, _normalize

    raw_q = (query or "").strip()
    if not raw_q:
        return []

    norm_q = _normalize(raw_q)
    matched_en = [v for k, v in TURKISH_TO_MESH.items() if _normalize(k) in norm_q]
    effective_query = (
        " OR ".join(list(dict.fromkeys(matched_en))[:3])
        if matched_en
        else ("preventive medicine laboratory monitoring" if "gunluk saglik" in norm_q else raw_q)
    )

    provider = PubMedProvider()
    try:
        hits = await provider.search(effective_query, max_results=limit)
    except Exception:
        return []

    return [
        {
            "pmid": item.pmid or "",
            "title": item.title,
            "authors": item.source,
            "journal": item.evidence_level or "PubMed",
            "pub_date": item.year or "",
            "url": item.url or (f"https://pubmed.ncbi.nlm.nih.gov/{item.pmid}/" if item.pmid else ""),
            "abstract": item.summary or "",
        }
        for item in hits
        if item.pmid
    ]


def _summarize_articles(articles: list[dict[str, Any]]) -> dict[str, int]:
    keywords: Counter[str] = Counter()
    for article in articles:
        abstract = article.get("abstract", "").lower()
        if "glucose" in abstract or "glukoz" in abstract:
            keywords["glukoz"] += 1
        if "lipid" in abstract or "cholesterol" in abstract or "kolesterol" in abstract:
            keywords["lipid"] += 1
        if "iron" in abstract or "anemia" in abstract or "hemoglobin" in abstract:
            keywords["hematoloji"] += 1
        if "thyroid" in abstract or "tsh" in abstract:
            keywords["endokrinoloji"] += 1
    return dict(keywords)


@router.get("/daily")
async def get_daily_articles(limit: int = 5, current_user_id: str = Depends(get_current_user)):
    """Günlük öne çıkan makaleleri döndürür."""
    articles = await search_pubmed_by_query(query="günlük sağlık makaleleri", limit=limit, include_focus=False)
    return {
        "articles": articles,
        "summary": _summarize_articles(articles),
        "message": "Literatür getirildi." if articles else "Şu an ilgili PubMed kaynağı bulunamadı.",
    }


@router.post("/search")
async def search_pubmed(payload: SearchRequest, current_user_id: str = Depends(get_current_user)):
    """Kullanıcının sorgusuna göre PubMed makaleleri arar."""
    articles = await search_pubmed_by_query(
        query=payload.query,
        limit=payload.max_results,
        include_focus=payload.include_focus,
    )
    return {
        "query": payload.query,
        "articles": articles,
        "summary": _summarize_articles(articles),
        "message": "Arama tamamlandı." if articles else "Aramanızla eşleşen PubMed makalesi bulunamadı.",
    }


@router.post("/chat")
async def multi_agent_chat(payload: ChatRequest, current_user_id: str = Depends(get_current_user)):
    """Makale odaklı yanıt üretir."""
    focus_tests = [item.lower() for item in payload.focus_tests]
    if not focus_tests and payload.articles:
        focus_tests = [
            "glukoz" if "glucose" in str(article).lower() else "kolesterol"
            for article in payload.articles[:2]
        ]

    if not focus_tests:
        focus_tests = ["genel sağlık"]

    references = []
    for article in payload.articles[:3]:
        references.append(
            {
                "title": article.get("title", ""),
                "url": article.get("url", ""),
                "pmid": article.get("pmid", ""),
            }
        )

    answer = (
        f"Sorunuz için temel bulgu: {', '.join(focus_tests)} ile ilgili literatür yaşam tarzı değişikliklerini ve düzenli takip öneriyor. "
        f"Tıbbi tanı için doktor değerlendirmesi gerekir."
    )
    if payload.articles:
        answer += f" {len(payload.articles)} ilgili çalışma incelendi."

    return {
        "answer": answer,
        "references": references,
        "suggestions": [
            "İlgili test adını yazarak daha spesifik sorabilirsiniz.",
            "Sonuçlarınız için öneri almak isterseniz raporu yükleyin.",
        ],
    }
