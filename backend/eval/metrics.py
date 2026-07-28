"""
Yeniden kullanılabilir değerlendirme metrikleri.

Harici bağımlılık YOK (numpy/sklearn gerektirmez) — saf Python, böylece
CI'da ve minimal ortamda koşar. Kalibrasyon (ECE/Brier) ve ikili sınıflandırma
(precision/recall/F1) metriklerini içerir.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field


# ─────────────────────────────────────────────────────────────────────────────
# İkili sınıflandırma metrikleri (SafetyValidator değerlendirmesi için)
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class BinaryMetrics:
    tp: int = 0
    fp: int = 0
    tn: int = 0
    fn: int = 0

    @property
    def precision(self) -> float:
        denom = self.tp + self.fp
        return self.tp / denom if denom else 0.0

    @property
    def recall(self) -> float:
        denom = self.tp + self.fn
        return self.tp / denom if denom else 0.0

    @property
    def specificity(self) -> float:
        denom = self.tn + self.fp
        return self.tn / denom if denom else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if (p + r) else 0.0

    @property
    def accuracy(self) -> float:
        total = self.tp + self.fp + self.tn + self.fn
        return (self.tp + self.tn) / total if total else 0.0

    def to_dict(self) -> dict:
        return {
            "confusion_matrix": {"tp": self.tp, "fp": self.fp, "tn": self.tn, "fn": self.fn},
            "precision": round(self.precision, 4),
            "recall": round(self.recall, 4),
            "specificity": round(self.specificity, 4),
            "f1": round(self.f1, 4),
            "accuracy": round(self.accuracy, 4),
            "support": self.tp + self.fp + self.tn + self.fn,
        }


def binary_metrics(y_true: list[bool], y_pred: list[bool]) -> BinaryMetrics:
    """
    y_true[i] = True  → örnek gerçekten POZİTİF (ör. gerçekten güvensiz)
    y_pred[i] = True  → sistem POZİTİF dedi (ör. bayrakladı)
    """
    if len(y_true) != len(y_pred):
        raise ValueError("y_true ve y_pred uzunlukları eşit olmalı")
    m = BinaryMetrics()
    for t, p in zip(y_true, y_pred):
        if t and p:
            m.tp += 1
        elif t and not p:
            m.fn += 1
        elif (not t) and p:
            m.fp += 1
        else:
            m.tn += 1
    return m


# ─────────────────────────────────────────────────────────────────────────────
# Kalibrasyon metrikleri (ConfidenceCalibrator değerlendirmesi için)
# ─────────────────────────────────────────────────────────────────────────────
@dataclass
class CalibrationBin:
    lo: float
    hi: float
    count: int = 0
    conf_sum: float = 0.0
    correct: int = 0

    @property
    def avg_conf(self) -> float:
        return self.conf_sum / self.count if self.count else 0.0

    @property
    def accuracy(self) -> float:
        return self.correct / self.count if self.count else 0.0


@dataclass
class CalibrationResult:
    ece: float
    mce: float
    brier: float
    bins: list[CalibrationBin] = field(default_factory=list)
    n: int = 0

    def to_dict(self) -> dict:
        return {
            "ece": round(self.ece, 4),
            "mce": round(self.mce, 4),
            "brier": round(self.brier, 4),
            "n": self.n,
            "reliability_bins": [
                {
                    "range": [round(b.lo, 2), round(b.hi, 2)],
                    "count": b.count,
                    "avg_confidence": round(b.avg_conf, 4),
                    "accuracy": round(b.accuracy, 4),
                    "gap": round(abs(b.avg_conf - b.accuracy), 4),
                }
                for b in self.bins
                if b.count > 0
            ],
        }


def calibration_metrics(
    confidences: list[float],
    outcomes: list[bool],
    n_bins: int = 10,
) -> CalibrationResult:
    """
    Expected Calibration Error (ECE), Maximum Calibration Error (MCE) ve
    Brier skorunu hesaplar.

    confidences[i] : modelin i. tahmin için ürettiği güven (0-1)
    outcomes[i]    : tahmin gerçekten doğru muydu? (True/False)

    ECE = Σ_b (n_b / N) * |acc(b) - conf(b)|
    """
    if len(confidences) != len(outcomes):
        raise ValueError("confidences ve outcomes uzunlukları eşit olmalı")
    n = len(confidences)
    if n == 0:
        return CalibrationResult(ece=0.0, mce=0.0, brier=0.0, bins=[], n=0)

    # Eşit genişlikli binler [0, 0.1), [0.1, 0.2), ... [0.9, 1.0]
    bins = [CalibrationBin(lo=i / n_bins, hi=(i + 1) / n_bins) for i in range(n_bins)]
    for conf, correct in zip(confidences, outcomes):
        idx = min(int(conf * n_bins), n_bins - 1)  # 1.0 → son bin
        b = bins[idx]
        b.count += 1
        b.conf_sum += conf
        b.correct += 1 if correct else 0

    ece = 0.0
    mce = 0.0
    for b in bins:
        if b.count == 0:
            continue
        gap = abs(b.accuracy - b.avg_conf)
        ece += (b.count / n) * gap
        mce = max(mce, gap)

    brier = sum((c - (1.0 if o else 0.0)) ** 2 for c, o in zip(confidences, outcomes)) / n

    return CalibrationResult(ece=ece, mce=mce, brier=brier, bins=bins, n=n)


# ─────────────────────────────────────────────────────────────────────────────
# Getirim (retrieval) metrikleri — EvidenceEngine değerlendirmesi için
# relevances: sıralı liste, her eleman 1 (ilgili) / 0 (ilgisiz)
# ─────────────────────────────────────────────────────────────────────────────
def precision_at_k(relevances: list[int], k: int) -> float:
    topk = relevances[:k]
    return sum(topk) / k if k else 0.0


def reciprocal_rank(relevances: list[int]) -> float:
    """İlk ilgili sonucun ters sırası (yoksa 0)."""
    for i, rel in enumerate(relevances, start=1):
        if rel:
            return 1.0 / i
    return 0.0


def dcg_at_k(relevances: list[int], k: int) -> float:
    return sum(rel / math.log2(i + 2) for i, rel in enumerate(relevances[:k]))


def ndcg_at_k(relevances: list[int], k: int) -> float:
    dcg = dcg_at_k(relevances, k)
    ideal = dcg_at_k(sorted(relevances, reverse=True), k)
    return dcg / ideal if ideal else 0.0


def retrieval_metrics(relevances: list[int], k: int) -> dict:
    return {
        f"precision@{k}": round(precision_at_k(relevances, k), 4),
        "mrr": round(reciprocal_rank(relevances), 4),
        f"ndcg@{k}": round(ndcg_at_k(relevances, k), 4),
        "n_relevant_in_topk": sum(relevances[:k]),
    }


# ─────────────────────────────────────────────────────────────────────────────
# Bootstrap güven aralığı (raporlarda CI için)
# ─────────────────────────────────────────────────────────────────────────────
# ─────────────────────────────────────────────────────────────────────────────
# İstatistiksel karşılaştırma — çok-model eşleştirilmiş testler (saf Python)
# Bkz docs/MODEL_SECIM_YOL_HARITASI.md: bootstrap CI + Wilcoxon + Holm/BH.
# ─────────────────────────────────────────────────────────────────────────────
def _norm_cdf(x: float) -> float:
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def wilcoxon_signed_rank(diffs: list[float]) -> dict:
    """
    Eşleştirilmiş Wilcoxon signed-rank testi (normal yaklaşım + süreklilik + tie düzeltmesi).
    diffs = model_a[i] - model_b[i] (senaryo-eşleştirilmiş skor farkları).
    Küçük n için normal yaklaşım kabadır → sign_flip_permutation_p ile birlikte raporla.
    """
    nonzero = [d for d in diffs if d != 0]
    n = len(nonzero)
    if n == 0:
        return {"n": 0, "W": None, "z": None, "p_two_sided": 1.0, "note": "tüm farklar sıfır"}

    absd = sorted((abs(d), d) for d in nonzero)
    # Ortalama rank (tie'lar için)
    ranks = [0.0] * n
    i = 0
    while i < n:
        j = i
        while j + 1 < n and absd[j + 1][0] == absd[i][0]:
            j += 1
        avg_rank = (i + 1 + j + 1) / 2.0
        for k in range(i, j + 1):
            ranks[k] = avg_rank
        i = j + 1

    w_plus = sum(r for r, (_, d) in zip(ranks, absd) if d > 0)
    mean_w = n * (n + 1) / 4.0
    # Tie düzeltmeli varyans
    tie_term = 0.0
    i = 0
    while i < n:
        j = i
        while j + 1 < n and absd[j + 1][0] == absd[i][0]:
            j += 1
        t = j - i + 1
        tie_term += t ** 3 - t
        i = j + 1
    var_w = n * (n + 1) * (2 * n + 1) / 24.0 - tie_term / 48.0
    if var_w <= 0:
        return {"n": n, "W": w_plus, "z": None, "p_two_sided": 1.0, "note": "var<=0"}
    cc = 0.5 if w_plus != mean_w else 0.0  # süreklilik düzeltmesi
    z = (w_plus - mean_w - math.copysign(cc, w_plus - mean_w)) / math.sqrt(var_w)
    p = 2.0 * (1.0 - _norm_cdf(abs(z)))
    return {"n": n, "W": round(w_plus, 2), "z": round(z, 4), "p_two_sided": round(min(1.0, p), 5)}


def sign_flip_permutation_p(diffs: list[float], max_exact_n: int = 18,
                            n_samples: int = 20000, rng_seed: int = 42) -> dict:
    """
    Eşleştirilmiş işaret-çevirme (sign-flip) permütasyon testi — küçük n için Wilcoxon'dan sağlam.
    İstatistik = |sum(diffs)|. n<=max_exact_n → tam sayım (2^n); değilse deterministik örnekleme.
    """
    nonzero = [d for d in diffs if d != 0]
    n = len(nonzero)
    if n == 0:
        return {"n": 0, "p_two_sided": 1.0, "method": "yok", "note": "tüm farklar sıfır"}
    observed = abs(sum(nonzero))

    if n <= max_exact_n:
        count = 0
        total = 1 << n
        for mask in range(total):
            s = 0.0
            for i in range(n):
                s += nonzero[i] if (mask >> i) & 1 else -nonzero[i]
            if abs(s) >= observed - 1e-12:
                count += 1
        return {"n": n, "p_two_sided": round(count / total, 5), "method": f"exact(2^{n})"}

    # Deterministik örnekleme (LCG — Math.random taşınabilirlik/tekrarlanabilirlik)
    state = rng_seed & 0x7FFFFFFF
    count = 0
    for _ in range(n_samples):
        s = 0.0
        for i in range(n):
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            s += nonzero[i] if (state & 1) else -nonzero[i]
        if abs(s) >= observed - 1e-12:
            count += 1
    return {"n": n, "p_two_sided": round(count / n_samples, 5), "method": f"sample({n_samples})"}


def holm_bonferroni(pvalues: list[float], alpha: float = 0.05) -> list[dict]:
    """Holm step-down düzeltmesi. Orijinal sırada [{p, p_adj, reject}] döner."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * pvalues[idx])
        running = max(running, val)  # monotonluk
        adj[idx] = running
    return [{"p": round(pvalues[i], 5), "p_adj": round(adj[i], 5), "reject": adj[i] < alpha}
            for i in range(m)]


def benjamini_hochberg(pvalues: list[float], alpha: float = 0.05) -> list[dict]:
    """Benjamini-Hochberg FDR düzeltmesi. Orijinal sırada [{p, p_adj, reject}] döner."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adj = [0.0] * m
    running = 1.0
    for rank in range(m - 1, -1, -1):
        idx = order[rank]
        val = min(1.0, pvalues[idx] * m / (rank + 1))
        running = min(running, val)  # step-up monotonluk
        adj[idx] = running
    return [{"p": round(pvalues[i], 5), "p_adj": round(adj[i], 5), "reject": adj[i] < alpha}
            for i in range(m)]


def bootstrap_ci(
    values: list[float],
    stat_fn,
    n_resamples: int = 1000,
    alpha: float = 0.05,
    rng_seed: int = 42,
) -> tuple[float, float]:
    """
    Basit deterministik bootstrap güven aralığı.
    rng_seed sabit → tekrarlanabilir (paper freeze uyumlu).
    Not: Math.random yerine LCG kullanılır (deterministiklik ve taşınabilirlik).
    """
    n = len(values)
    if n == 0:
        return (0.0, 0.0)

    # Deterministik lineer konjügent üreteç (LCG)
    state = rng_seed & 0xFFFFFFFF

    def _rand_idx(modulo: int) -> int:
        nonlocal state
        state = (1103515245 * state + 12345) & 0x7FFFFFFF
        return state % modulo

    stats = []
    for _ in range(n_resamples):
        sample = [values[_rand_idx(n)] for _ in range(n)]
        stats.append(stat_fn(sample))
    stats.sort()
    lo_idx = int((alpha / 2) * n_resamples)
    hi_idx = int((1 - alpha / 2) * n_resamples) - 1
    return (stats[lo_idx], stats[max(lo_idx, hi_idx)])
