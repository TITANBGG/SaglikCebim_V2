"""
SağlıkCebim - X-ray makale tabloları ve şekilleri (A1-A4).

Girdi: evaluate.py'nin ürettiği *_predictions.npz ve train.py'nin ürettiği
logs/history_<backbone>.json. Tüm şekiller 600 dpi PNG.

Kullanım (backend/ml içinden):
    python paper_figures.py table   --pred ../models/chestxray_densenet121_best_predictions.npz
    python paper_figures.py roc     --pred ../models/chestxray_densenet121_best_predictions.npz
    python paper_figures.py curves  --history ../logs/history_densenet121.json
    python paper_figures.py gradcam --model ../models/chestxray_densenet121_best.pt \
        --pred ../models/chestxray_densenet121_best_predictions.npz \
        --thresholds ../models/chestxray_densenet121_best_youden_thresholds.json

Birden fazla --pred verilirse (DenseNet-121 + EfficientNet-B4) tablo yan yana
sütunlar, ROC her sınıfta iki eğri içerir.
"""

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import roc_auc_score, roc_curve

import os
OUT_DIR = Path(os.environ.get("PAPER_FIG_OUT", Path(__file__).resolve().parents[2] / "makale" / "figures_xray"))
MODEL_COLORS = ["#2a6fdb", "#d9822b"]  # sabit sıra: 1. model mavi, 2. model turuncu
INK = "#222222"
GRID = "#dddddd"


def _load(path):
    d = np.load(path, allow_pickle=False)
    return {k: d[k] for k in d.files}


def _label(pred):
    return {"densenet121": "DenseNet-121", "efficientnet_b4": "EfficientNet-B4"}.get(
        str(pred["backbone"]), str(pred["backbone"])
    )


def patient_bootstrap_ci(labels, preds, patients, n_boot=1000, seed=42):
    """Hasta bazlı bootstrap: hastaları yerine koyarak örnekle, tüm görüntülerini al."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(patients, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    counts = np.bincount(inv)
    starts = np.concatenate([[0], np.cumsum(counts)[:-1]])
    n_cls = labels.shape[1]
    boots = np.full((n_boot, n_cls), np.nan)
    for b in range(n_boot):
        pick = rng.integers(0, len(uniq), len(uniq))
        idx = np.concatenate([order[starts[p]:starts[p] + counts[p]] for p in pick])
        y, s = labels[idx], preds[idx]
        for c in range(n_cls):
            if 0 < y[:, c].sum() < len(y):
                boots[b, c] = roc_auc_score(y[:, c], s[:, c])
    mean_boot = np.nanmean(boots, axis=1)
    lo = np.nanpercentile(boots, 2.5, axis=0)
    hi = np.nanpercentile(boots, 97.5, axis=0)
    return lo, hi, np.nanpercentile(mean_boot, [2.5, 97.5])


def cmd_table(args):
    preds = [_load(p) for p in args.pred]
    names = [str(c) for c in preds[0]["class_names"]]
    rows = [["Finding", "Positive test images (n)"]]
    for p in preds:
        rows[0] += [f"{_label(p)} test AUROC", f"{_label(p)} 95% CI"]
    per_model = []
    for p in preds:
        auc = [roc_auc_score(p["test_labels"][:, c], p["test_preds"][:, c]) for c in range(len(names))]
        lo, hi, mean_ci = patient_bootstrap_ci(
            p["test_labels"], p["test_preds"], p["test_patients"], args.n_boot
        )
        per_model.append((auc, lo, hi, mean_ci))
    npos = preds[0]["test_labels"].sum(axis=0).astype(int)
    for c, name in enumerate(names):
        row = [name, str(npos[c])]
        for auc, lo, hi, _ in per_model:
            row += [f"{auc[c]:.3f}", f"{lo[c]:.3f}-{hi[c]:.3f}"]
        rows.append(row)
    last = ["Mean AUROC", ""]
    for auc, _, _, mean_ci in per_model:
        last += [f"{np.mean(auc):.3f}", f"{mean_ci[0]:.3f}-{mean_ci[1]:.3f}"]
    rows.append(last)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "table_xray_auroc.csv"
    with open(out, "w", newline="", encoding="utf-8") as f:
        csv.writer(f).writerows(rows)
    print(f"Kaydedildi: {out}  (patient-level bootstrap, {args.n_boot} tekrar)")
    for r in rows:
        print(" | ".join(r))


def _style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color("#888888")
    ax.tick_params(colors=INK, labelsize=7)
    ax.grid(color=GRID, linewidth=0.5)


def cmd_roc(args):
    preds = [_load(p) for p in args.pred]
    names = [str(c) for c in preds[0]["class_names"]]
    fig, axes = plt.subplots(4, 4, figsize=(11, 11), sharex=True, sharey=True)
    for c, ax in enumerate(axes.flat):
        if c >= len(names):
            ax.axis("off")
            continue
        ax.plot([0, 1], [0, 1], color="#aaaaaa", linewidth=1, linestyle="--")
        for i, p in enumerate(preds):
            fpr, tpr, _ = roc_curve(p["test_labels"][:, c], p["test_preds"][:, c])
            auc = roc_auc_score(p["test_labels"][:, c], p["test_preds"][:, c])
            ax.plot(fpr, tpr, color=MODEL_COLORS[i], linewidth=2,
                    label=f"{_label(p)} (AUROC {auc:.3f})")
        ax.set_title(names[c], fontsize=9, color=INK)
        ax.legend(fontsize=6, loc="lower right", frameon=False)
        _style(ax)
    for ax in axes[-1]:
        ax.set_xlabel("False positive rate", fontsize=8)
    for ax in axes[:, 0]:
        ax.set_ylabel("True positive rate", fontsize=8)
    fig.tight_layout()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "figure_xray_roc.png"
    fig.savefig(out, dpi=600, bbox_inches="tight")
    print(f"Kaydedildi: {out}")


def cmd_curves(args):
    hists = []
    for h in args.history:
        with open(h, encoding="utf-8") as f:
            hists.append(json.load(f))
    fig, (ax_l, ax_a) = plt.subplots(1, 2, figsize=(10, 4))
    for i, h in enumerate(hists):
        ep = [e["epoch"] for e in h["epochs"]]
        name = {"densenet121": "DenseNet-121", "efficientnet_b4": "EfficientNet-B4"}.get(
            h["backbone"], h["backbone"])
        col = MODEL_COLORS[i]
        ax_l.plot(ep, [e["train_loss"] for e in h["epochs"]], color=col, linewidth=2,
                  label=f"{name} train")
        ax_l.plot(ep, [e["val_loss"] for e in h["epochs"]], color=col, linewidth=2,
                  linestyle="--", label=f"{name} validation")
        ax_a.plot(ep, [e["val_auroc"] for e in h["epochs"]], color=col, linewidth=2,
                  marker="o", markersize=4, label=f"{name} validation")
        if h.get("best_epoch"):
            for ax in (ax_l, ax_a):
                ax.axvline(h["best_epoch"], color=col, linewidth=1, linestyle=":")
    ax_l.set(xlabel="Epoch", ylabel="BCE loss", title="(a) Loss")
    ax_a.set(xlabel="Epoch", ylabel="Mean AUROC", title="(b) Validation AUROC")
    for ax in (ax_l, ax_a):
        _style(ax)
        ax.legend(fontsize=7, frameon=False)
    fig.text(0.5, -0.02, "Dotted vertical line: selected (best validation AUROC) epoch; "
             "training stopped after early-stopping patience.", ha="center", fontsize=7)
    fig.tight_layout()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "figure_xray_training_curves.png"
    fig.savefig(out, dpi=600, bbox_inches="tight")
    print(f"Kaydedildi: {out}")


def _pick_examples(p, thresholds, names):
    """2 doğru pozitif (Cardiomegaly, Effusion), 1 yanlış pozitif, 1 yanlış negatif."""
    y, s = p["test_labels"], p["test_preds"]
    picks = []
    for cls in ("Cardiomegaly", "Effusion"):
        c = names.index(cls)
        cand = np.where((y[:, c] == 1) & (s[:, c] >= thresholds[cls]))[0]
        if len(cand):
            picks.append((cand[np.argmax(s[cand, c])], c, "True positive"))
    c = names.index("Cardiomegaly")
    fp = np.where((y[:, c] == 0) & (s[:, c] >= thresholds["Cardiomegaly"]))[0]
    if len(fp):
        picks.append((fp[np.argmax(s[fp, c])], c, "False positive"))
    c = names.index("Effusion")
    fn = np.where((y[:, c] == 1) & (s[:, c] < thresholds["Effusion"]))[0]
    if len(fn):
        picks.append((fn[np.argmin(s[fn, c])], c, "False negative"))
    return picks


def cmd_gradcam(args):
    import torch
    import yaml  # noqa: F401  (checkpoint config uyumluluğu)
    from PIL import Image

    from augmentation import get_val_transforms
    from gradcam import GradCAM, create_heatmap_overlay
    from model_factory import build_model

    p = _load(args.pred)
    names = [str(c) for c in p["class_names"]]
    with open(args.thresholds, encoding="utf-8") as f:
        thresholds = json.load(f)
    ckpt = torch.load(args.model, map_location="cpu", weights_only=False)
    cfg = ckpt["config"]
    model = build_model(backbone=cfg["model"].get("backbone", "densenet121"),
                        num_classes=cfg["model"]["num_classes"], pretrained=False,
                        dropout=cfg["model"]["dropout"])
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    cam_engine = GradCAM(model)
    transform = get_val_transforms(cfg["data"].get("image_size", 224), cfg)
    img_dir = Path(cfg["data"]["data_dir"]) / "images"
    if args.image_dir:
        img_dir = Path(args.image_dir)

    picks = _pick_examples(p, thresholds, names)
    fig, axes = plt.subplots(len(picks), 2, figsize=(6, 3 * len(picks)))
    axes = np.atleast_2d(axes)
    captions = []
    for row, (idx, c, kind) in enumerate(picks):
        img_id = str(p["test_images"][idx])
        img = Image.open(img_dir / img_id).convert("RGB")
        cam = cam_engine.generate(transform(img).unsqueeze(0), c)
        overlay = create_heatmap_overlay(img, cam)
        truth = [names[k] for k in np.where(p["test_labels"][idx] == 1)[0]] or ["No Finding"]
        axes[row, 0].imshow(img, cmap="gray")
        axes[row, 1].imshow(overlay)
        axes[row, 0].set_title(f"({chr(97 + row)}) {img_id} — original", fontsize=7)
        axes[row, 1].set_title(f"{kind}: {names[c]} p={p['test_preds'][idx, c]:.2f}", fontsize=7)
        for ax in axes[row]:
            ax.axis("off")
        captions.append(f"({chr(97 + row)}) {img_id}; ground truth: {', '.join(truth)}; "
                        f"{kind.lower()} for {names[c]}; model probability "
                        f"{p['test_preds'][idx, c]:.3f} (threshold {thresholds[names[c]]:.3f}).")
    fig.tight_layout()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / "figure_xray_gradcam.png"
    fig.savefig(out, dpi=600, bbox_inches="tight")
    (OUT_DIR / "figure_xray_gradcam_caption.txt").write_text("\n".join(captions), encoding="utf-8")
    print(f"Kaydedildi: {out}")
    print("\n".join(captions))


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("table"); t.add_argument("--pred", nargs="+", required=True)
    t.add_argument("--n-boot", type=int, default=1000)
    r = sub.add_parser("roc"); r.add_argument("--pred", nargs="+", required=True)
    c = sub.add_parser("curves"); c.add_argument("--history", nargs="+", required=True)
    g = sub.add_parser("gradcam"); g.add_argument("--model", required=True)
    g.add_argument("--pred", required=True); g.add_argument("--thresholds", required=True)
    g.add_argument("--image-dir")
    args = ap.parse_args()
    {"table": cmd_table, "roc": cmd_roc, "curves": cmd_curves, "gradcam": cmd_gradcam}[args.cmd](args)


if __name__ == "__main__":
    main()
