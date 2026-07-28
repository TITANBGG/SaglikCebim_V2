# paper_saglikcebim/eval_set/compare_models.py
# -----------------------------------------------------------------------------
# Cross-model istatistik (KURAL 7): records_<split>.jsonl'den vinyet-bazli
# dogruluk cikarip McNemar (eslesmis ikili) + Friedman/Nemenyi (cok-model).
# Bagimsizlik birimi VINYET (kosumlar kumelenir): her vinyet icin "kosumlarin
# dogru orani" (Friedman skoru) ve "cogunluk-dogru" (McNemar ikili).
# Kullanim: py compare_models.py --split dev
# -----------------------------------------------------------------------------
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stats_ext import mcnemar, friedman, holm_bonferroni  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    args = ap.parse_args()
    rec_path = os.path.join(HERE, "results", f"records_{args.split}.jsonl")
    if not os.path.exists(rec_path):
        raise SystemExit(f"Kayit yok: {rec_path} (once run_eval.py kos)")

    recs = [json.loads(l) for l in open(rec_path, encoding="utf-8") if l.strip()]
    # model -> vignette -> [correct(bool) per run]
    data = {}
    vids = []
    for r in recs:
        m, v = r["model"], r["vignette_id"]
        correct = (r["pred_triage"] == r["gold_triage"])
        data.setdefault(m, {}).setdefault(v, []).append(correct)
        if v not in vids:
            vids.append(v)
    models = list(data.keys())
    vids.sort()

    # vinyet-bazli skorlar
    frac = {m: {v: (sum(data[m][v]) / len(data[m][v]) if v in data[m] else 0.0) for v in vids} for m in models}
    majcorrect = {m: {v: (1 if frac[m][v] >= 0.5 else 0) for v in vids} for m in models}

    out = {"split": args.split, "models": models, "n_vignettes": len(vids)}

    # Friedman (vinyet x model, skor=dogru orani)
    matrix = [[frac[m][v] for m in models] for v in vids]
    out["friedman"] = friedman(matrix)

    # McNemar pairwise + Holm
    pairs, pvals = [], []
    for i in range(len(models)):
        for j in range(i + 1, len(models)):
            a = [majcorrect[models[i]][v] == 1 for v in vids]
            b = [majcorrect[models[j]][v] == 1 for v in vids]
            mc = mcnemar(a, b)
            pairs.append((models[i], models[j], mc))
            pvals.append(mc["p_two_sided"])
    adj = holm_bonferroni(pvals) if pvals else []
    out["mcnemar_pairwise"] = [
        {"model_a": a, "model_b": b, **mc, "p_holm": adj[k]["p_adj"], "reject_holm": adj[k]["reject"]}
        for k, (a, b, mc) in enumerate(pairs)
    ]

    json.dump(out, open(os.path.join(HERE, "results", f"compare_{args.split}.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    print(f"Cross-model ({args.split}) — {len(models)} model, {len(vids)} vinyet")
    fr = out["friedman"]
    print(f"Friedman: chi2={fr.get('chi2')} p={fr.get('p')} avg_ranks={dict(zip(models, fr.get('avg_ranks', [])))}")
    print(f"  Nemenyi CD(0.05)={fr.get('nemenyi_CD_0.05')}")
    print("McNemar (Holm-duzeltilmis):")
    for row in out["mcnemar_pairwise"]:
        sig = "ANLAMLI" if row["reject_holm"] else "fark yok"
        print(f"  {row['model_a']:16} vs {row['model_b']:16} b={row['b']} c={row['c']} "
              f"p={row['p_two_sided']} p_holm={row['p_holm']} ({sig})")
    print("\nNOT: dev = boru hattı doğrulaması; bunlar BULGU DEĞİL.")


if __name__ == "__main__":
    main()
