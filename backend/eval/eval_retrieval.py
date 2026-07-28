"""
EvidenceEngine getirim (retrieval) değerlendirmesi — P@k / MRR / nDCG@k + BM25 ablasyonu.

Ablasyon: PubMed native relevance sırası (BM25 YOK) vs BM25 yeniden-sıralama.
İlgililik = otomatik anahtar-kelime tabanlı topikal proxy (uzman yargısı DEĞİL — makalede belirtilir).

Çalıştırma (backend/):
    python -m eval.eval_retrieval          # canlı PubMed'e gider
Ortam:
    RETRIEVAL_K   top-k (varsayılan 5)
    RETRIEVAL_N   aday havuzu (varsayılan 20)

GEREKTİRİR: İnternet (NCBI Entrez). Sonuçlar non-deterministiktir (PubMed zamanla değişir)
→ getirilen adaylar sağlamada (provenance) JSON'a snapshot'lanır. Kod DEĞİŞMEZ.
NOT: EvidenceEngine serving `generate()` yoluna bağlı değil; bileşen olarak değerlendirilir.
Bkz docs/MAKALE_YOL_HARITASI.md 4A-3.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from statistics import mean

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import httpx

from app.services.evidence.pubmed_provider import (
    PubMedProvider, _ESEARCH, _EFETCH, _EMAIL,
)
from eval.datasets.retrieval_queries import RETRIEVAL_QUERIES, is_relevant
from eval.metrics import retrieval_metrics

_RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")
_K = int(os.getenv("RETRIEVAL_K", "5"))
_N = int(os.getenv("RETRIEVAL_N", "20"))
# NCBI API key (opsiyonel): ayarlanırsa 3→10 istek/sn ve daha az throttle.
# https://www.ncbi.nlm.nih.gov/account/ → Settings → API Key Management
_API_KEY = os.getenv("NCBI_API_KEY", "").strip()


async def _keyed_esearch(query: str, retmax: int) -> list[str]:
    """Provider ile aynı sorgu, ek olarak api_key + tool (yalnızca eval; ürün kodu değişmez)."""
    params = {
        "db": "pubmed",
        "term": (f"({query}) AND (review[Publication Type] OR "
                 "clinical trial[Publication Type] OR systematic review[Publication Type])"),
        "retmode": "json", "retmax": retmax, "sort": "relevance",
        "email": _EMAIL, "tool": "saglikcebim-eval", "api_key": _API_KEY,
    }
    async with httpx.AsyncClient(timeout=15) as c:
        r = await c.get(_ESEARCH, params=params)
        r.raise_for_status()
        return r.json().get("esearchresult", {}).get("idlist", [])


async def _keyed_efetch(provider: PubMedProvider, pmids: list[str]) -> list:
    """api_key ile efetch; parse için provider._parse_xml yeniden kullanılır."""
    params = {
        "db": "pubmed", "id": ",".join(pmids), "retmode": "xml", "rettype": "abstract",
        "email": _EMAIL, "tool": "saglikcebim-eval", "api_key": _API_KEY,
    }
    async with httpx.AsyncClient(timeout=20) as c:
        r = await c.get(_EFETCH, params=params)
        r.raise_for_status()
        return provider._parse_xml(r.text)


def _relevances(ordered, keywords) -> list[int]:
    return [1 if is_relevant(c.title, c.summary or "", keywords) else 0 for c in ordered]


def _build_query_result(q: dict, native: list) -> dict | None:
    """Bir sorgunun aday listesinden (native sıra) metrikleri hesaplar."""
    if not native:
        return None
    bm25 = PubMedProvider()._rerank(q["query"], native, top_k=len(native))

    rel_native = _relevances(native, q["relevance_keywords"])
    rel_bm25 = _relevances(bm25, q["relevance_keywords"])
    m_native = retrieval_metrics(rel_native, _K)
    m_bm25 = retrieval_metrics(rel_bm25, _K)

    return {
        "id": q["id"], "scenario": q["scenario"], "topic": q["topic"], "query": q["query"],
        "pool_size": len(native),
        "relevant_in_pool": sum(rel_native),
        "native": m_native,
        "bm25": m_bm25,
        "snapshot_top5_bm25": [
            {"pmid": c.pmid, "title": c.title[:120],
             "relevant": bool(is_relevant(c.title, c.summary or "", q["relevance_keywords"]))}
            for c in bm25[:5]
        ],
    }

async def _efetch_all(provider: PubMedProvider, union_pmids: list[str]) -> list:
    """
    TÜM pmid'leri TEK efetch çağrısında çeker — NCBI throttle'ından kaçınmanın anahtarı.
    İzole tek istek güvenilir çalışır; boş dönerse uzun cooldown + 1 retry.
    """
    cands = await provider._efetch(union_pmids)
    if not cands or not any(c.summary for c in cands):
        print("     efetch boş (throttle) — 20s cooldown + retry...", flush=True)
        await asyncio.sleep(20)
        cands = await provider._efetch(union_pmids)
    return cands


async def _main() -> dict:
    provider = PubMedProvider()
    keyed = bool(_API_KEY)
    print(f"  NCBI API key: {'VAR (10 istek/sn)' if keyed else 'YOK (3 istek/sn — throttle riski)'}")

    # FAZ 1 — tüm esearch (hafif), pmid'leri topla
    print("  Faz 1: esearch (pmid toplama)...", flush=True)
    pmids_map: dict[str, list[str]] = {}
    union: list[str] = []
    for q in RETRIEVAL_QUERIES:
        pmids_map[q["id"]] = (await _keyed_esearch(q["query"], _N)) if keyed \
            else (await provider._esearch(q["query"], _N))
        for p in pmids_map[q["id"]]:
            if p not in union:
                union.append(p)
        print(f"     [{q['id']}] {len(pmids_map[q['id']])} pmid", flush=True)
        await asyncio.sleep(0.4 if keyed else 1.2)

    # FAZ 2 — TEK birleşik efetch (throttle'dan kaçın), kısa cooldown sonrası
    print(f"  Faz 2: tek birleşik efetch ({len(union)} pmid)...", flush=True)
    await asyncio.sleep(1 if keyed else 3)
    candidates = (await _keyed_efetch(provider, union)) if keyed else (await _efetch_all(provider, union))
    by_pmid = {c.pmid: c for c in candidates if c.summary}
    print(f"     efetch parse: {len(by_pmid)} makale", flush=True)

    # FAZ 3 — sorgu başına native sırayı yeniden kur + metrik (ağ yok)
    per_query = []
    for q in RETRIEVAL_QUERIES:
        native = [by_pmid[p] for p in pmids_map[q["id"]] if p in by_pmid]
        res = _build_query_result(q, native)
        if res:
            per_query.append(res)
        else:
            print(f"     [{q['id']}] aday parse edilemedi — atlanıyor")

    def _avg(path_a, key):
        vals = [pq[path_a][key] for pq in per_query if key in pq[path_a]]
        return round(mean(vals), 4) if vals else None

    pk = f"precision@{_K}"
    nk = f"ndcg@{_K}"
    aggregate = {
        "native (BM25 yok)": {pk: _avg("native", pk), "mrr": _avg("native", "mrr"), nk: _avg("native", nk)},
        "bm25": {pk: _avg("bm25", pk), "mrr": _avg("bm25", "mrr"), nk: _avg("bm25", nk)},
    }
    # BM25 kazancı
    delta = {}
    for key in (pk, "mrr", nk):
        a, b = aggregate["native (BM25 yok)"][key], aggregate["bm25"][key]
        delta[key] = round(b - a, 4) if (a is not None and b is not None) else None

    result = {
        "component": "EvidenceEngine / PubMedProvider (serving generate() yoluna bağlı DEĞİL — bileşen değerlendirmesi)",
        "k": _K, "candidate_pool_n": _N,
        "n_queries": len(per_query),
        "relevance": "PROXY — otomatik anahtar-kelime topikal ilgililik (uzman yargısı değil)",
        "determinism": "Non-deterministik (canlı PubMed). snapshot_top5_bm25 provenance için saklanır.",
        "api_key_used": bool(_API_KEY),
        "completion_note": (
            "n_queries < 6 ise NCBI IP-throttling nedeniyle efetch boş kalmıştır. "
            "Tamamlamak için: NCBI_API_KEY ortam değişkenini ayarla (10 istek/sn, throttle-toleranslı) "
            "ve yeniden koştur; veya throttle cooldown'ı için bir süre bekleyip tekrar dene."
        ),
        "aggregate": aggregate,
        "bm25_gain (bm25 - native)": delta,
        "per_query": per_query,
    }

    os.makedirs(_RESULTS_DIR, exist_ok=True)
    out_path = os.path.join(_RESULTS_DIR, "retrieval.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    _print_report(result, out_path)
    return result


def _print_report(r: dict, out_path: str) -> None:
    print("=" * 72)
    print("  EvidenceEngine Getirim Değerlendirmesi — P@k / MRR / nDCG + BM25 ablasyonu")
    print(f"  k={r['k']} · aday havuzu={r['candidate_pool_n']} · sorgu={r['n_queries']}")
    print(f"  İlgililik: {r['relevance']}")
    print("=" * 72)
    pk = f"precision@{r['k']}"
    nk = f"ndcg@{r['k']}"
    for pq in r["per_query"]:
        print(f"  {pq['id']} {pq['topic']}  (havuzda ilgili: {pq['relevant_in_pool']}/{pq['pool_size']})")
        print(f"     native: {pk}={pq['native'][pk]} mrr={pq['native']['mrr']} {nk}={pq['native'][nk]}")
        print(f"     bm25  : {pk}={pq['bm25'][pk]} mrr={pq['bm25']['mrr']} {nk}={pq['bm25'][nk]}")
    print("-" * 72)
    print("  TOPLAM (ortalama):")
    for name, m in r["aggregate"].items():
        print(f"     {name:18s}: {pk}={m[pk]}  mrr={m['mrr']}  {nk}={m[nk]}")
    print(f"  BM25 kazancı (bm25 - native): {r['bm25_gain (bm25 - native)']}")
    print("=" * 72)
    print(f"  Ham sonuç: {out_path}")


def run() -> dict:
    return asyncio.run(_main())


if __name__ == "__main__":
    run()
