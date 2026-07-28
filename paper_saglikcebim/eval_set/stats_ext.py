# paper_saglikcebim/eval_set/stats_ext.py
# -----------------------------------------------------------------------------
# Istatistik EK modulu (KURAL 7). backend/eval/metrics.py'yi TAMAMLAR
# (o dosyada: bootstrap_ci, wilcoxon_signed_rank, sign_flip_permutation_p,
#  holm_bonferroni, benjamini_hochberg). Burada EKSIK olanlar:
#   - McNemar (eslesmis ikili: iki model ayni ogelerde)
#   - Friedman + Nemenyi post-hoc (k model x n oge siralama)
#   - Non-inferiority (onceden ilan edilmis marj Delta ile)
#   - bootstrap_ci_mean (ortalama farki icin CI)
# Saf Python, deterministik (LCG seed). Harici bagimlilik yok.
# Kendi kendini test: python stats_ext.py
# -----------------------------------------------------------------------------
from __future__ import annotations

import math


def _chi2_sf(x: float, df: int) -> float:
    """Ki-kare sag-kuyruk (survival) — regularized upper incomplete gamma Q(df/2, x/2)."""
    if x <= 0:
        return 1.0
    if df == 1:
        return math.erfc(math.sqrt(x / 2.0))
    if df == 2:
        return math.exp(-x / 2.0)
    # Q(a, s) seri/surekli-kesir (Numerical Recipes gammq)
    a = df / 2.0
    s = x / 2.0
    if s < a + 1.0:
        # seri
        ap = a
        summ = 1.0 / a
        d = summ
        for _ in range(500):
            ap += 1.0
            d *= s / ap
            summ += d
            if abs(d) < abs(summ) * 1e-12:
                break
        gln = math.lgamma(a)
        return 1.0 - summ * math.exp(-s + a * math.log(s) - gln)
    else:
        # surekli kesir
        gln = math.lgamma(a)
        b = s + 1.0 - a
        c = 1e30
        d = 1.0 / b
        h = d
        for i in range(1, 500):
            an = -i * (i - a)
            b += 2.0
            d = an * d + b
            if abs(d) < 1e-30:
                d = 1e-30
            c = b + an / c
            if abs(c) < 1e-30:
                c = 1e-30
            d = 1.0 / d
            delta = d * c
            h *= delta
            if abs(delta - 1.0) < 1e-12:
                break
        return math.exp(-s + a * math.log(s) - gln) * h


def _avg_ranks(row: list[float]) -> list[float]:
    """Artan siralama; buyuk deger buyuk rank. Tie'lar ortalanir."""
    order = sorted(range(len(row)), key=lambda i: row[i])
    ranks = [0.0] * len(row)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and row[order[j + 1]] == row[order[i]]:
            j += 1
        avg = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks


def mcnemar(a_correct: list[bool], b_correct: list[bool]) -> dict:
    """Eslesmis ikili karsilastirma (iki model, ayni ogeler).
    b = a dogru & b yanlis ; c = a yanlis & b dogru. n=b+c kucukse EXACT binom, buyukse chi2(cc)."""
    if len(a_correct) != len(b_correct):
        raise ValueError("uzunluklar esit olmali")
    b = sum(1 for x, y in zip(a_correct, b_correct) if x and not y)
    c = sum(1 for x, y in zip(a_correct, b_correct) if (not x) and y)
    n = b + c
    if n == 0:
        return {"b": 0, "c": 0, "p_two_sided": 1.0, "method": "yok (fark yok)"}
    if n <= 25:
        k = min(b, c)
        p = 2.0 * sum(math.comb(n, i) for i in range(k + 1)) * (0.5 ** n)
        return {"b": b, "c": c, "p_two_sided": round(min(1.0, p), 5), "method": f"exact-binom(n={n})"}
    chi2 = (abs(b - c) - 1) ** 2 / n
    return {"b": b, "c": c, "chi2": round(chi2, 4),
            "p_two_sided": round(_chi2_sf(chi2, 1), 5), "method": "chi2+cc"}


# Nemenyi q_alpha (alpha=0.05) kritik degerleri (studentized range / sqrt(2))
_NEMENYI_Q05 = {2: 1.960, 3: 2.343, 4: 2.569, 5: 2.728, 6: 2.850, 7: 2.949,
                8: 3.031, 9: 3.102, 10: 3.164}


def friedman(data: list[list[float]]) -> dict:
    """Friedman testi. data: n oge x k model skor matrisi (satir=oge). Buyuk skor iyi.
    Doner: chi2, df, p, ortalama-ranklar, ve Nemenyi kritik farki (CD, alpha=0.05)."""
    n = len(data)
    if n == 0:
        return {"error": "veri yok"}
    k = len(data[0])
    R = [0.0] * k
    for row in data:
        r = _avg_ranks(row)
        for j in range(k):
            R[j] += r[j]
    chi2 = 12.0 / (n * k * (k + 1)) * sum(x * x for x in R) - 3.0 * n * (k + 1)
    df = k - 1
    p = _chi2_sf(chi2, df)
    avg_ranks = [round(x / n, 4) for x in R]
    cd = None
    if k in _NEMENYI_Q05:
        cd = _NEMENYI_Q05[k] * math.sqrt(k * (k + 1) / (6.0 * n))
    return {"chi2": round(chi2, 4), "df": df, "p": round(p, 5),
            "avg_ranks": avg_ranks, "nemenyi_CD_0.05": round(cd, 4) if cd else None,
            "note": "iki modelin ortalama-rank farki CD'yi asarsa Nemenyi'ye gore anlamli"}


def bootstrap_ci_mean(values: list[float], n_resamples: int = 2000,
                      alpha: float = 0.05, rng_seed: int = 42) -> tuple[float, float]:
    """Ortalama icin deterministik bootstrap CI (LCG)."""
    n = len(values)
    if n == 0:
        return (0.0, 0.0)
    state = rng_seed & 0x7FFFFFFF
    stats = []
    for _ in range(n_resamples):
        s = 0.0
        for _ in range(n):
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            s += values[state % n]
        stats.append(s / n)
    stats.sort()
    lo = stats[int((alpha / 2) * n_resamples)]
    hi = stats[int((1 - alpha / 2) * n_resamples) - 1]
    return (round(lo, 4), round(hi, 4))


def holm_bonferroni(pvalues: list[float], alpha: float = 0.05) -> list[dict]:
    """Holm step-down coklu-karsilastirma duzeltmesi (orijinal sirada doner)."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvalues[idx])
        running = max(running, val)
        adj[idx] = running
    return [{"p": round(pvalues[i], 5), "p_adj": round(adj[i], 5), "reject": adj[i] < alpha}
            for i in range(m)]


def cluster_bootstrap_ci(vals: list[float], groups: list, n_resamples: int = 2000,
                         alpha: float = 0.05, rng_seed: int = 42) -> tuple[float, float]:
    """KÜMELENMİŞ (cluster) bootstrap: bagimsizlik birimi VİNYET (grup), tahmin DEGIL.
    Ayni vinyetin kosumlari korele oldugundan tahmin-duzeyi bootstrap GA'yi yapay daraltir.
    Vinyetleri (gruplari) yeniden ornekle; her secilen grubun TUM degerlerini dahil et."""
    gmap = {}
    for v, g in zip(vals, groups):
        gmap.setdefault(g, []).append(v)
    keys = list(gmap.keys())
    G = len(keys)
    if G == 0:
        return (0.0, 0.0)
    state = rng_seed & 0x7FFFFFFF
    stats = []
    for _ in range(n_resamples):
        num, den = 0.0, 0
        for _ in range(G):
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            vs = gmap[keys[state % G]]
            num += sum(vs)
            den += len(vs)
        stats.append(num / den if den else 0.0)
    stats.sort()
    lo = stats[int((alpha / 2) * n_resamples)]
    hi = stats[int((1 - alpha / 2) * n_resamples) - 1]
    return (round(lo, 4), round(hi, 4))


def non_inferiority(new_scores: list[float], ref_scores: list[float],
                    margin: float, higher_better: bool = True) -> dict:
    """Onceden ILAN EDILMIS marj (Delta) ile eslesmis non-inferiority.
    higher_better: yuksek skor iyi (accuracy). Dusuk-iyi (under-triage rate) icin False.
    Karar: yeni-ref farkinin bootstrap %95 GA alt siniri > -margin ise NON-INFERIOR."""
    if len(new_scores) != len(ref_scores):
        raise ValueError("uzunluklar esit olmali")
    sign = 1.0 if higher_better else -1.0
    diffs = [sign * (a - b) for a, b in zip(new_scores, ref_scores)]  # pozitif = yeni daha iyi
    mean_diff = sum(diffs) / len(diffs)
    lo, hi = bootstrap_ci_mean(diffs)
    return {"mean_diff": round(mean_diff, 4), "diff_95CI": [lo, hi],
            "margin_delta": margin, "non_inferior": lo > -margin,
            "note": f"Delta ONCEDEN ilan edildi; alt sinir {lo} > -{margin} => non-inferior"}


# ── kendi kendini test ──────────────────────────────────────────────────────
if __name__ == "__main__":
    # McNemar
    a = [True, True, False, True, False, True, True, False, True, True]
    b = [True, False, False, False, False, True, False, False, True, True]
    print("McNemar:", mcnemar(a, b))
    # Friedman (3 model, 6 oge)
    data = [[0.8, 0.6, 0.7], [0.9, 0.5, 0.6], [0.7, 0.6, 0.65],
            [0.85, 0.55, 0.6], [0.75, 0.5, 0.7], [0.9, 0.6, 0.65]]
    print("Friedman:", friedman(data))
    # Non-inferiority (accuracy, Delta=5 puan=0.05)
    new = [0.80, 0.82, 0.79, 0.85, 0.81]
    ref = [0.83, 0.84, 0.80, 0.86, 0.82]
    print("Non-inferiority:", non_inferiority(new, ref, margin=0.05, higher_better=True))
    # chi2 sanity: sf(3.841, df=1) ~ 0.05
    print("chi2 sf(3.841,1)=", round(_chi2_sf(3.841, 1), 4))
