# paper_multimodal_cxr/classification_ci/analyze_ci.py
# -----------------------------------------------------------------------------
# ADIM B (torch YOK): persample.json'dan istatistiksel analiz.
#  - Esik VAL'de secilir (macro-F1 maks), TEST'te uygulanir (dogru protokol).
#  - Her model: AUROC, PR-AUC, Accuracy, Sens, Spec, Macro-F1 + %95 GA (bootstrap).
#  - Accuracy/Sens/Spec icin ayrica Wilson %95 GA (sayimdan).
#  - Eslesmis test: image-only vs fusion AUROC farki + %95 GA + bootstrap p.
#  - "Prediction vs Rapor" ornek tablosu.
#  - Onlarin rapor ettigi sayilari YENIDEN URETIM dogrulamasi.
# Cikti: results/classification_ci.json + PREDICTION_VS_RAPOR.md
# -----------------------------------------------------------------------------
import json
import math
import os
import random
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(__file__)
PS = os.path.join(HERE, "persample.json")
random.seed(42)

MODEL_LABELS = {
    "image": "Image-only (EffNet-B0)",
    "text": "Text-only (ClinicalBERT)",
    "late_fusion": "Late Fusion",
    "cross_attention": "Cross-Attention (ViT+BERT)",
}


def roc_auc(labels, scores):
    pairs = sorted(zip(scores, labels), key=lambda x: x[0])
    ranks = [0.0] * len(pairs)
    i = 0
    while i < len(pairs):
        j = i
        while j < len(pairs) and pairs[j][0] == pairs[i][0]:
            j += 1
        avg = (i + 1 + j) / 2.0
        for k in range(i, j):
            ranks[k] = avg
        i = j
    n_pos = sum(labels)
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return 0.5
    sum_pos = sum(ranks[k] for k in range(len(pairs)) if pairs[k][1] == 1)
    return (sum_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def pr_auc(labels, scores):
    # average precision (adim fonksiyonu, sklearn.average_precision_score ile ayni)
    order = sorted(range(len(scores)), key=lambda i: -scores[i])
    tp = fp = 0
    total_pos = sum(labels)
    if total_pos == 0:
        return 0.0
    ap = 0.0
    prev_recall = 0.0
    for i in order:
        if labels[i] == 1:
            tp += 1
        else:
            fp += 1
        recall = tp / total_pos
        precision = tp / (tp + fp)
        ap += precision * (recall - prev_recall)
        prev_recall = recall
    return ap


def cm_at(labels, scores, thr):
    tn = fp = fn = tp = 0
    for y, s in zip(labels, scores):
        p = 1 if s >= thr else 0
        if y == 1 and p == 1:
            tp += 1
        elif y == 1 and p == 0:
            fn += 1
        elif y == 0 and p == 1:
            fp += 1
        else:
            tn += 1
    return tn, fp, fn, tp


def metrics_at(labels, scores, thr):
    tn, fp, fn, tp = cm_at(labels, scores, thr)
    n = tn + fp + fn + tp
    acc = (tp + tn) / n
    sens = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1p = 2 * prec * sens / (prec + sens) if (prec + sens) else 0.0
    prec0 = tn / (tn + fn) if (tn + fn) else 0.0
    f1n = 2 * prec0 * spec / (prec0 + spec) if (prec0 + spec) else 0.0
    return {"accuracy": acc, "sensitivity": sens, "specificity": spec,
            "macro_f1": (f1p + f1n) / 2, "cm": [[tn, fp], [fn, tp]]}


def select_threshold_val(labels, scores):
    best_t, best_f1 = 0.5, -1
    t = 0.05
    while t <= 0.95:
        m = metrics_at(labels, scores, t)
        if m["macro_f1"] > best_f1:
            best_f1, best_t = m["macro_f1"], round(t, 2)
        t += 0.05
    return best_t


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (round((c - half) / d, 4), round((c + half) / d, 4))


def bootstrap_ci(labels, scores, thr, fn, B=2000):
    n = len(labels)
    vals = []
    idxs = list(range(n))
    for _ in range(B):
        samp = [random.randrange(n) for _ in range(n)]
        bl = [labels[i] for i in samp]
        bs = [scores[i] for i in samp]
        vals.append(fn(bl, bs, thr))
    vals.sort()
    lo = vals[int(0.025 * B)]
    hi = vals[int(0.975 * B)]
    return round(lo, 4), round(hi, 4)


def ci_str(lo, hi):
    return f"[{lo:.3f}, {hi:.3f}]"


def paired_auc_test(labels, s_a, s_b, B=2000):
    """image (a) vs fusion (b): AUROC farki + %95 GA + bootstrap p (fark=0 hipotezi)."""
    n = len(labels)
    diff0 = roc_auc(labels, s_b) - roc_auc(labels, s_a)
    diffs = []
    for _ in range(B):
        samp = [random.randrange(n) for _ in range(n)]
        bl = [labels[i] for i in samp]
        da = roc_auc(bl, [s_a[i] for i in samp])
        db = roc_auc(bl, [s_b[i] for i in samp])
        diffs.append(db - da)
    diffs.sort()
    lo, hi = diffs[int(0.025 * B)], diffs[int(0.975 * B)]
    # iki-yonlu bootstrap p: 0'i asma orani
    neg = sum(1 for d in diffs if d <= 0)
    p = 2.0 * min(neg, B - neg) / B
    return round(diff0, 4), (round(lo, 4), round(hi, 4)), round(p, 4)


def main():
    d = json.load(open(PS, encoding="utf-8"))
    vl = d["val_labels"]
    tl = d["test_labels"]
    reports = d["test_reports"]
    images = d["test_image"]
    models = d["models"]

    # onlarin rapor ettigi test AUROC'lari (dogrulama)
    reported = {"image": 0.7793, "text": 0.9948, "late_fusion": 0.9948, "cross_attention": 0.9927}

    print("=" * 80)
    print("SINIFLANDIRMA — orneklem-bazli yeniden degerlendirme (esik VAL'de, %95 GA bootstrap)")
    print(f"Test n={len(tl)}  (normal={tl.count(0)} / anormal={tl.count(1)})")
    print("=" * 80)

    out = {"n_test": len(tl), "n_val": len(vl), "models": {}}
    for mt in ["image", "text", "late_fusion", "cross_attention"]:
        if mt not in models:
            continue
        vp = models[mt]["val_prob"]
        tp = models[mt]["test_prob"]
        thr = select_threshold_val(vl, vp)
        auc = roc_auc(tl, tp)
        prauc = pr_auc(tl, tp)
        m = metrics_at(tl, tp, thr)
        tn, fp, fn, tpv = m["cm"][0][0], m["cm"][0][1], m["cm"][1][0], m["cm"][1][1]

        auc_ci = bootstrap_ci(tl, tp, thr, lambda l, s, t: roc_auc(l, s))
        acc_ci = bootstrap_ci(tl, tp, thr, lambda l, s, t: metrics_at(l, s, t)["accuracy"])
        f1_ci = bootstrap_ci(tl, tp, thr, lambda l, s, t: metrics_at(l, s, t)["macro_f1"])
        sens_w = wilson(tpv, tpv + fn)
        spec_w = wilson(tn, tn + fp)
        acc_w = wilson(tpv + tn, len(tl))

        rep = reported.get(mt)
        repro = "OK" if rep and abs(auc - rep) < 0.01 else f"DIKKAT (rapor {rep})"

        out["models"][mt] = {
            "label": MODEL_LABELS[mt], "val_threshold": thr,
            "roc_auc": round(auc, 4), "roc_auc_95CI": auc_ci,
            "pr_auc": round(prauc, 4),
            "accuracy": round(m["accuracy"], 4), "accuracy_95CI_boot": acc_ci, "accuracy_95CI_wilson": acc_w,
            "sensitivity": round(m["sensitivity"], 4), "sensitivity_95CI_wilson": sens_w,
            "specificity": round(m["specificity"], 4), "specificity_95CI_wilson": spec_w,
            "macro_f1": round(m["macro_f1"], 4), "macro_f1_95CI_boot": f1_ci,
            "cm_[[TN,FP],[FN,TP]]": m["cm"],
            "reproduction_vs_reported_auc": repro,
        }
        print(f"\n[{MODEL_LABELS[mt]}]  (val esik={thr})  yeniden-uretim: {repro}")
        print(f"  ROC-AUC = {auc:.4f}  GA{ci_str(*auc_ci)}   PR-AUC={prauc:.4f}")
        print(f"  Accuracy= {m['accuracy']:.4f} GA{ci_str(*acc_ci)}   Macro-F1={m['macro_f1']:.4f} GA{ci_str(*f1_ci)}")
        print(f"  Sensitivity={m['sensitivity']:.4f} Wilson{ci_str(*sens_w)}   Specificity={m['specificity']:.4f} Wilson{ci_str(*spec_w)}")
        print(f"  Confusion [[TN,FP],[FN,TP]] = {m['cm']}")

    # eslesmis testler: image vs fusion / cross
    print("\n" + "-" * 80)
    print("ESLESMIS AUROC FARKI (fusion/cross - image), %95 GA + bootstrap p:")
    out["paired_tests"] = {}
    if "image" in models:
        for other in ["late_fusion", "cross_attention", "text"]:
            if other in models:
                diff, (lo, hi), p = paired_auc_test(tl, models["image"]["test_prob"], models[other]["test_prob"])
                out["paired_tests"][f"{other}_vs_image"] = {"delta_auc": diff, "95CI": [lo, hi], "boot_p": p}
                sig = "ANLAMLI" if (lo > 0 or hi < 0) else "belirsiz"
                print(f"  {other:16} - image : Δ={diff:+.4f}  GA[{lo:+.4f},{hi:+.4f}]  p={p}  ({sig})")
    # KRITIK: fuzyon text-only'yi geciyor mu? (multimodal katki var mi?)
    print("  --- multimodal katki testi (fusion - TEXT): ---")
    if "text" in models:
        for other in ["late_fusion", "cross_attention"]:
            if other in models:
                diff, (lo, hi), p = paired_auc_test(tl, models["text"]["test_prob"], models[other]["test_prob"])
                out["paired_tests"][f"{other}_vs_text"] = {"delta_auc": diff, "95CI": [lo, hi], "boot_p": p}
                sig = "ANLAMLI FARK" if (lo > 0 or hi < 0) else "FARK YOK (multimodal katki YOK)"
                print(f"  {other:16} - text  : Δ={diff:+.4f}  GA[{lo:+.4f},{hi:+.4f}]  p={p}  ({sig})")

    # PREDICTION vs RAPOR ornek tablosu
    img_tp = models.get("image", {}).get("test_prob")
    txt_tp = models.get("text", {}).get("test_prob")
    thr_img = out["models"].get("image", {}).get("val_threshold", 0.5)
    thr_txt = out["models"].get("text", {}).get("val_threshold", 0.5)
    rows = []
    if img_tp and txt_tp:
        # image-only YANLIS ama text DOGRU olan vakalar (sizinti gorunur) + birkac dogru
        idx_sorted = sorted(range(len(tl)), key=lambda i: -abs(img_tp[i] - tl[i]))
        picked = idx_sorted[:8] + [i for i in range(len(tl)) if abs(img_tp[i] - tl[i]) < 0.1][:4]
        for i in picked[:12]:
            rows.append({
                "image": images[i], "true": tl[i],
                "image_prob": round(img_tp[i], 3), "image_pred": int(img_tp[i] >= thr_img),
                "text_prob": round(txt_tp[i], 3), "text_pred": int(txt_tp[i] >= thr_txt),
                "report": reports[i][:110],
            })
    out["prediction_vs_report"] = rows

    os.makedirs(os.path.join(HERE, "results"), exist_ok=True)
    json.dump(out, open(os.path.join(HERE, "results", "classification_ci.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)

    # markdown "prediction vs rapor"
    md = ["# Prediction vs Rapor (örnek test vakaları)\n",
          f"> Test n={len(tl)}. Image eşik={thr_img}, Text eşik={thr_txt}. 0=normal, 1=anormal.\n",
          "| Görüntü | Gerçek | Image olasılık→tahmin | Text olasılık→tahmin | Rapor (kısaltılmış) |",
          "|---|:--:|:--:|:--:|---|"]
    for r in rows:
        md.append(f"| {r['image']} | {r['true']} | {r['image_prob']}→{r['image_pred']} | "
                  f"{r['text_prob']}→{r['text_pred']} | {r['report']}… |")
    md.append("\n**Yorum:** Image-only'nin yanıldığı (ör. görüntüde belirsiz) vakalarda text, raporun "
              "sonucunu okuyarak neredeyse her zaman doğru — bu, text kanalının tanı koymadığını, "
              "etiketin kaynağı olan raporu okuduğunu gösterir (sızıntı).")
    open(os.path.join(HERE, "PREDICTION_VS_RAPOR.md"), "w", encoding="utf-8").write("\n".join(md))
    print(f"\nKaydedildi: results/classification_ci.json + PREDICTION_VS_RAPOR.md")


if __name__ == "__main__":
    main()
