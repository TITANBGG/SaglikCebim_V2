# makale/sekiller/make_figures.py
# -----------------------------------------------------------------------------
# Makale figurlerini uretir (mevcut sonuclardan; yeni model egitmez).
#  - fig_roc.png        : ROC egrileri (image vs text vs fusion) — sizinti ucurumu
#  - fig_cm_image.png   : image-only confusion matrix (gercek tani modeli)
#  - fig_ablation.png   : redaksiyon ablasyonu (sizinti dagitik/semantik)
#  - fig_rrg.png        : rapor uretimi metrikleri (retrieval vs decoder)
# Torch'lu Python 3.14 ile (matplotlib mevcut). Girdi: classification_ci/persample.json
# -----------------------------------------------------------------------------
import json
import os
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(__file__)
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
PS = os.path.join(REPO, "paper_multimodal_cxr", "classification_ci", "persample.json")


def roc_points(labels, scores):
    order = np.argsort(-np.array(scores))
    y = np.array(labels)[order]
    P = y.sum()
    N = len(y) - P
    tp = fp = 0
    tpr, fpr = [0.0], [0.0]
    for yi in y:
        if yi == 1:
            tp += 1
        else:
            fp += 1
        tpr.append(tp / P)
        fpr.append(fp / N)
    return fpr, tpr


def auc_of(fpr, tpr):
    return float(np.trapezoid(tpr, fpr)) if hasattr(np, "trapezoid") else float(np.trapz(tpr, fpr))


def fig_roc(d):
    tl = d["test_labels"]
    plt.figure(figsize=(5.2, 5))
    styles = {"image": ("Image-only (gerçek tanı)", "#1f77b4", "-"),
              "text": ("Text-only (sızıntı)", "#d62728", "--"),
              "late_fusion": ("Late Fusion (sızıntı)", "#2ca02c", "-.")}
    for mt, (lab, col, ls) in styles.items():
        if mt in d["models"]:
            fpr, tpr = roc_points(tl, d["models"][mt]["test_prob"])
            plt.plot(fpr, tpr, ls, color=col, lw=2, label=f"{lab}  (AUC={auc_of(fpr,tpr):.3f})")
    plt.plot([0, 1], [0, 1], "k:", lw=1)
    plt.xlabel("1 − Özgüllük (FPR)"); plt.ylabel("Duyarlılık (TPR)")
    plt.title("ROC — sızıntı uçurumu (IU X-Ray, test n=493)")
    plt.legend(loc="lower right", fontsize=8); plt.grid(alpha=0.3)
    plt.tight_layout(); out = os.path.join(HERE, "fig_roc.png")
    plt.savefig(out, dpi=200); plt.close(); print("yazildi:", out)


def fig_cm(d):
    tl = d["test_labels"]; tp = d["models"]["image"]["test_prob"]
    # val-esigi 0.4 (analiz ile ayni)
    thr = 0.4
    tn = fp = fn = tpv = 0
    for y, s in zip(tl, tp):
        p = 1 if s >= thr else 0
        if y == 1 and p == 1: tpv += 1
        elif y == 1 and p == 0: fn += 1
        elif y == 0 and p == 1: fp += 1
        else: tn += 1
    cm = np.array([[tn, fp], [fn, tpv]])
    plt.figure(figsize=(4.2, 3.8))
    plt.imshow(cm, cmap="Blues")
    plt.xticks([0, 1], ["Tahmin: Normal", "Tahmin: Anormal"])
    plt.yticks([0, 1], ["Gerçek: Normal", "Gerçek: Anormal"])
    for i in range(2):
        for j in range(2):
            plt.text(j, i, str(cm[i, j]), ha="center", va="center",
                     color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=14)
    plt.title(f"Image-only confusion (eşik={thr})")
    plt.tight_layout(); out = os.path.join(HERE, "fig_cm_image.png")
    plt.savefig(out, dpi=200); plt.close(); print("yazildi:", out)


def fig_ablation():
    K = [0, 10, 25, 50, 100, 200]
    auc = [0.957, 0.959, 0.944, 0.908, 0.826, 0.736]
    plt.figure(figsize=(5.2, 4))
    plt.plot(K, auc, "o-", color="#d62728", lw=2, label="Görüntüsüz metin probu")
    plt.axhline(0.779, color="#1f77b4", ls="--", lw=1.5, label="Image-only (gerçek tanı) = 0.779")
    plt.xlabel("Silinen en ayırıcı kelime sayısı (top-K)")
    plt.ylabel("ROC-AUC (test)")
    plt.title("Redaksiyon ablasyonu — sızıntı dağıtık/semantik")
    plt.legend(fontsize=8); plt.grid(alpha=0.3)
    plt.tight_layout(); out = os.path.join(HERE, "fig_ablation.png")
    plt.savefig(out, dpi=200); plt.close(); print("yazildi:", out)


def fig_rrg():
    metrics = ["BLEU-4", "METEOR", "ROUGE-L"]
    retr = [0.088, 0.216, 0.247]
    dec = [0.063, 0.237, 0.278]
    x = np.arange(len(metrics)); w = 0.35
    plt.figure(figsize=(5.2, 4))
    plt.bar(x - w / 2, retr, w, label="1-NN retrieval", color="#7f7f7f")
    plt.bar(x + w / 2, dec, w, label="Eğitilmiş decoder", color="#2ca02c")
    plt.xticks(x, metrics); plt.ylabel("Skor")
    plt.title("Rapor üretimi (görüntü→rapor, sızıntısız)")
    plt.legend(fontsize=8); plt.grid(alpha=0.3, axis="y")
    plt.tight_layout(); out = os.path.join(HERE, "fig_rrg.png")
    plt.savefig(out, dpi=200); plt.close(); print("yazildi:", out)


def main():
    d = json.load(open(PS, encoding="utf-8"))
    fig_roc(d); fig_cm(d); fig_ablation(); fig_rrg()
    print("Tum figurler uretildi:", HERE)


if __name__ == "__main__":
    main()
