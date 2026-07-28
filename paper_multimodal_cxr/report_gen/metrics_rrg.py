# paper_multimodal_cxr/report_gen/metrics_rrg.py
# -----------------------------------------------------------------------------
# Radyoloji Rapor Uretimi (RRG) degerlendirme metrikleri — danismanin istedigi:
#   SacreBLEU (BLEU-1..4), METEOR, ROUGE-L (+ ikincil ROUGE-1/2).
# Kanonik kutuphaneler: sacrebleu (BLEU), nltk (METEOR), rouge_score (ROUGE).
# Importable: compute_rrg_metrics(preds, refs) -> dict
# Standalone: py metrics_rrg.py --pairs some.json   (json: [{"pred":..,"ref":..}, ...])
# -----------------------------------------------------------------------------
import argparse
import json
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def _lower_tokenize(s):
    return s.lower().split()


def compute_rrg_metrics(preds, refs):
    """preds, refs: esit uzunlukta string listeleri (her test ornegi icin 1 tahmin, 1 referans).
    Doner: BLEU-1..4 (SacreBLEU, corpus, kumulatif), METEOR (ort.), ROUGE-L/1/2 (ort. F)."""
    assert len(preds) == len(refs) and len(preds) > 0, "preds/refs bos veya esit degil"
    out = {}

    # --- SacreBLEU: kumulatif BLEU-1..4 (corpus) ---
    from sacrebleu.metrics import BLEU
    for n in (1, 2, 3, 4):
        b = BLEU(max_ngram_order=n, effective_order=True)
        out[f"BLEU-{n}"] = round(b.corpus_score(preds, [refs]).score / 100.0, 4)
        if n == 4:
            # imza skorlamadan SONRA alinir (ref sayisi artik biliniyor)
            out["_sacrebleu_signature"] = b.get_signature().format()

    # --- METEOR (nltk, ornek basina, ortalama) ---
    from nltk.translate.meteor_score import meteor_score
    ms = [meteor_score([_lower_tokenize(r)], _lower_tokenize(p)) for p, r in zip(preds, refs)]
    out["METEOR"] = round(sum(ms) / len(ms), 4)

    # --- ROUGE (rouge_score, ornek basina F, ortalama) ---
    from rouge_score import rouge_scorer
    scorer = rouge_scorer.RougeScorer(["rouge1", "rouge2", "rougeL"], use_stemmer=True)
    r1 = r2 = rl = 0.0
    for p, r in zip(preds, refs):
        sc = scorer.score(r, p)   # (target, prediction)
        r1 += sc["rouge1"].fmeasure
        r2 += sc["rouge2"].fmeasure
        rl += sc["rougeL"].fmeasure
    n = len(preds)
    out["ROUGE-1"] = round(r1 / n, 4)
    out["ROUGE-2"] = round(r2 / n, 4)
    out["ROUGE-L"] = round(rl / n, 4)

    out["_n"] = n
    return out


def pretty(metrics):
    order = ["BLEU-1", "BLEU-2", "BLEU-3", "BLEU-4", "METEOR", "ROUGE-1", "ROUGE-2", "ROUGE-L"]
    return "  ".join(f"{k}={metrics[k]}" for k in order if k in metrics)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True, help="json: [{'pred':..,'ref':..}, ...]")
    args = ap.parse_args()
    data = json.load(open(args.pairs, encoding="utf-8"))
    preds = [d["pred"] for d in data]
    refs = [d["ref"] for d in data]
    m = compute_rrg_metrics(preds, refs)
    print(pretty(m))
    print(json.dumps(m, ensure_ascii=False, indent=2))
