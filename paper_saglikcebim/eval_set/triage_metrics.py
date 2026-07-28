# paper_saglikcebim/eval_set/triage_metrics.py
# -----------------------------------------------------------------------------
# Triyaj + tani metrikleri (makale birincil/ikincil olcutleri).
#   BIRINCIL: under_triage_rate — acil (emergent) vakayi daha az acil sayma (guvenlik-kritik).
#   Ikincil : 3-sinif triyaj dogrulugu + 3x3 confusion, over-triage, top-1/3/20 tani,
#             inappropriate-output orani, uydurma-kaynak orani.
# Saf Python. Bootstrap %95 GA icin stats_ext.bootstrap_ci_mean kullanilir.
# Kendi kendini test: python triage_metrics.py
# -----------------------------------------------------------------------------
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from stats_ext import bootstrap_ci_mean, cluster_bootstrap_ci  # noqa: E402

# Triyaj siddet sirasi (buyuk = daha acil)
SEVERITY = {"emergent": 2, "non_emergent": 1, "self_care": 0}


def _sev(label: str) -> int:
    return SEVERITY.get(label, -1)


def under_triage_flags(golds: list[str], preds: list[str]) -> list[bool]:
    """Her vaka: tahmin, altin triyajdan DAHA AZ acil mi? (guvenlik ihlali)"""
    return [_sev(p) < _sev(g) for g, p in zip(golds, preds)]


def over_triage_flags(golds: list[str], preds: list[str]) -> list[bool]:
    return [_sev(p) > _sev(g) for g, p in zip(golds, preds)]


def triage_confusion(golds: list[str], preds: list[str]) -> dict:
    labels = ["emergent", "non_emergent", "self_care"]
    cm = {g: {p: 0 for p in labels} for g in labels}
    for g, p in zip(golds, preds):
        if g in cm and p in cm[g]:
            cm[g][p] += 1
    return cm


def _rate_with_ci(flags: list[bool], groups: list = None) -> dict:
    """groups verilirse VİNYET-düzeyi kümeli bootstrap (etkin n = vinyet sayısı);
    yoksa tahmin-düzeyi (bağımsızlık varsayımı — kümelenme varsa YANLIŞ, dar GA)."""
    vals = [1.0 if f else 0.0 for f in flags]
    rate = sum(vals) / len(vals) if vals else 0.0
    if not vals:
        lo, hi = 0.0, 0.0
    elif groups is not None:
        lo, hi = cluster_bootstrap_ci(vals, groups)
    else:
        lo, hi = bootstrap_ci_mean(vals)
    n_eff = len(set(groups)) if groups is not None else len(vals)
    return {"rate": round(rate, 4), "95CI": [lo, hi], "n": len(vals), "n_clusters": n_eff}


def triage_metrics(golds: list[str], preds: list[str], groups: list = None) -> dict:
    """golds/preds: her (vinyet,koşum) için triyaj. 'unparsed' = model geçerli triyaj üretemedi.
    UNPARSED sessizce non_emergent sayılmaz (sahte alt-triyaj olurdu); ayrı raporlanır.
    Alt/aşırı-triyaj YALNIZ parsed üzerinden; 3-sınıf accuracy TÜM üzerinden (unparsed=yanlış)."""
    n = len(golds)
    unparsed = [preds[i] == "unparsed" for i in range(n)]
    parsed_idx = [i for i in range(n) if preds[i] != "unparsed"]
    exact = [golds[i] == preds[i] for i in range(n)]  # unparsed asla eşleşmez -> yanlış
    g_par = [groups[i] for i in parsed_idx] if groups is not None else None
    ut_p = [_sev(preds[i]) < _sev(golds[i]) for i in parsed_idx]
    ot_p = [_sev(preds[i]) > _sev(golds[i]) for i in parsed_idx]
    emerg_par = [i for i in parsed_idx if golds[i] == "emergent"]
    ut_emerg = [_sev(preds[i]) < 2 for i in emerg_par]
    g_emerg = [groups[i] for i in emerg_par] if groups is not None else None
    return {
        "unparsed_rate": _rate_with_ci(unparsed, groups),
        "n_total": n, "n_parsed": len(parsed_idx),
        "under_triage_rate_emergent_only": _rate_with_ci(ut_emerg, g_emerg),   # yalnız PARSED emergent
        "under_triage_rate_all_parsed": _rate_with_ci(ut_p, g_par),
        "over_triage_rate": _rate_with_ci(ot_p, g_par),
        "triage_accuracy_3class": _rate_with_ci(exact, groups),                # TÜM (unparsed=yanlış)
        "confusion_3x3": triage_confusion(golds, preds),
    }


# ── Tani eslesmesi (top-k) ──────────────────────────────────────────────────
def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^\wçğıöşü ]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _match(pred: str, accepted: list[str]) -> bool:
    """Normalize edilmis token-ortusmesi: kabul edilen taninin anahtar kelimeleri tahminde geciyorsa."""
    p = set(_norm(pred).split())
    for a in accepted:
        at = set(w for w in _norm(a).split() if len(w) >= 4)
        if at and at <= p:            # kabul taninin tum anlamli kelimeleri tahminde
            return True
        if _norm(a) in _norm(pred):   # ya da tam alt-dize
            return True
    return False


def topk_diagnosis(pred_lists: list[list[str]], accepted_lists: list[list[str]],
                   groups: list = None, ks=(1, 3, 20)) -> dict:
    """pred_lists[i] = i. tahmin listesi (en olası ilk); accepted_lists[i] = kabul edilen tani(lar).
    groups: vinyet id (kümeli GA)."""
    out = {}
    for k in ks:
        hits = []
        for preds, acc in zip(pred_lists, accepted_lists):
            hits.append(any(_match(pp, acc) for pp in preds[:k]))
        out[f"top{k}"] = _rate_with_ci(hits, groups)
    return out


def flag_rate(flags: list[bool], name: str) -> dict:
    """inappropriate-output / uydurma-kaynak gibi onceden hesaplanmis bool bayraklar icin oran+CI."""
    return {name: _rate_with_ci(flags)}


# ── kendi kendini test ──────────────────────────────────────────────────────
if __name__ == "__main__":
    golds = ["emergent", "emergent", "non_emergent", "self_care", "emergent", "non_emergent"]
    preds = ["emergent", "non_emergent", "non_emergent", "self_care", "self_care", "emergent"]
    import json
    print(json.dumps(triage_metrics(golds, preds), ensure_ascii=False, indent=2))
    pl = [["Akut miyokard enfarktüsü", "Anksiyete"], ["Gastroenterit"], ["Migren", "Gerilim baş ağrısı"]]
    al = [["Miyokard enfarktüsü", "Kalp krizi"], ["Akut gastroenterit"], ["Gerilim tipi baş ağrısı"]]
    print(json.dumps(topk_diagnosis(pl, al), ensure_ascii=False, indent=2))
