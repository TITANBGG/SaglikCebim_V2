"""
Türkçe metin normalizasyonu ve esnek eşleştirme — değerlendirme yardımcıları.
Golden-correctness ve retrieval değerlendirmeleri paylaşır.
"""
from __future__ import annotations

_TR_MAP = str.maketrans({
    "ı": "i", "İ": "i", "ğ": "g", "Ğ": "g", "ü": "u", "Ü": "u",
    "ş": "s", "Ş": "s", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c",
    "â": "a", "î": "i", "û": "u",
})


def norm(text: str) -> str:
    """Küçük harf + Türkçe karakter sadeleştirme + boşluk normalize."""
    if not text:
        return ""
    return " ".join(text.translate(_TR_MAP).lower().split())


def contains_term(haystack: str, term: str) -> bool:
    """
    'term' esnek olarak 'haystack' içinde geçiyor mu?
    Kural: normalize edilmiş term, normalize edilmiş haystack'in alt-dizgesiyse eşleşir.
    """
    return norm(term) in norm(haystack)


def any_term_in(haystack: str, terms: list[str]) -> bool:
    return any(contains_term(haystack, t) for t in terms)


def recall_of(expected_terms: list[str], produced_texts: list[str]) -> tuple[int, int, list[str]]:
    """
    expected_terms'in kaçı produced_texts (liste) içinde bulunuyor?
    Döndürür: (bulunan, toplam, kaçırılanlar).
    """
    joined = " || ".join(produced_texts)
    found, missed = 0, []
    for term in expected_terms:
        if contains_term(joined, term):
            found += 1
        else:
            missed.append(term)
    return found, len(expected_terms), missed
