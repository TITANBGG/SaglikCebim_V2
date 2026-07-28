# paper_multimodal_cxr/report_gen/retrieval_baseline.py
# -----------------------------------------------------------------------------
# RRG BASELINE #1: gorutu -> en yakin egitim gorutusunun raporu (1-NN retrieval).
# Literaturun "en az bir RRG baseline uret" istegini karsilar; SIZINTISIZ (gorutu->rapor,
# rapor GIRDI degil, referans). multimodal_cxr kodunu DEGISTIRMEZ; sadece CSV+goruntu OKUR.
#
# - Dondurulmus DenseNet-121 (ImageNet, CheXNet-omurgasi) ile gorutu ozelligi cikar (onbellekli).
# - Test her gorutu icin kosinus-en yakin EGITIM gorutusunu bul -> raporunu tahmin say.
# - Alt-sinir baseline'lar: en sik egitim raporu, sabit-seed rastgele egitim raporu.
# - SacreBLEU/METEOR/ROUGE hesapla (metrics_rrg), JSON + ornek ciktilar kaydet.
#
# KULLANIM (torch'lu Python 3.14 ile):
#   <py314> paper_multimodal_cxr/report_gen/retrieval_baseline.py
# -----------------------------------------------------------------------------
import argparse
import json
import os
import sys

import numpy as np

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(__file__)
sys.path.insert(0, HERE)
from metrics_rrg import compute_rrg_metrics, pretty  # noqa: E402

DEFAULT_ROOT = r"C:\Users\AliNebiER\Desktop\masaüstü karışık\Staj2\multimodal_cxr"
CACHE = os.path.join(HERE, "cache")


def load_rows(csv_path):
    import csv
    rows = []
    with open(csv_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({"image_path": r["image_path"], "report_text": r["report_text"],
                         "label": int(r["label"])})
    return rows


def resolve(root, rel):
    p = rel.replace("\\", os.sep).replace("/", os.sep)
    cand = p if os.path.isabs(p) else os.path.join(root, p)
    return cand


def build_encoder(device):
    import torch  # noqa
    import torchvision
    from torchvision.models import DenseNet121_Weights
    weights = DenseNet121_Weights.IMAGENET1K_V1
    net = torchvision.models.densenet121(weights=weights)
    net.classifier = __import__("torch").nn.Identity()  # 1024-d ozellik
    net.eval().to(device)
    tf = weights.transforms()  # kanonik resize/crop/normalize
    return net, tf


def encode_split(name, rows, root, net, tf, device, batch=32):
    import torch
    from PIL import Image
    cache_f = os.path.join(CACHE, f"{name}_feats.npy")
    cache_m = os.path.join(CACHE, f"{name}_meta.json")
    if os.path.exists(cache_f) and os.path.exists(cache_m):
        feats = np.load(cache_f)
        meta = json.load(open(cache_m, encoding="utf-8"))
        print(f"  [{name}] onbellekten: {feats.shape[0]} ozellik")
        return feats, meta["reports"], meta["labels"]

    os.makedirs(CACHE, exist_ok=True)
    feats, reports, labels, missing = [], [], [], 0
    buf_imgs, buf_idx = [], []

    def flush():
        nonlocal buf_imgs
        if not buf_imgs:
            return
        with torch.no_grad():
            x = torch.stack(buf_imgs).to(device)
            f = net(x).cpu().numpy()
        feats.extend(list(f))
        buf_imgs = []

    for r in rows:
        path = resolve(root, r["image_path"])
        if not os.path.exists(path):
            missing += 1
            continue
        try:
            img = Image.open(path).convert("RGB")
        except Exception:
            missing += 1
            continue
        buf_imgs.append(tf(img))
        reports.append(r["report_text"])
        labels.append(r["label"])
        if len(buf_imgs) >= batch:
            flush()
    flush()

    feats = np.asarray(feats, dtype=np.float32)
    np.save(cache_f, feats)
    json.dump({"reports": reports, "labels": labels}, open(cache_m, "w", encoding="utf-8"),
              ensure_ascii=False)
    print(f"  [{name}] encode: {feats.shape[0]} ozellik (atlanan/kayip goruntu: {missing})")
    return feats, reports, labels


def l2norm(x):
    n = np.linalg.norm(x, axis=1, keepdims=True)
    n[n == 0] = 1.0
    return x / n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "retrieval_baseline.json"))
    args = ap.parse_args()

    import torch
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Cihaz: {device} ({torch.cuda.get_device_name(0) if device=='cuda' else 'CPU'})")

    data_dir = os.path.join(args.root, "data", "processed")
    train = load_rows(os.path.join(data_dir, "train.csv"))
    test = load_rows(os.path.join(data_dir, "test.csv"))

    net, tf = build_encoder(device)
    print("Goruntu ozellikleri cikariliyor (dondurulmus DenseNet-121)...")
    tr_feats, tr_reports, _ = encode_split("train", train, args.root, net, tf, device)
    te_feats, te_reports, _ = encode_split("test", test, args.root, net, tf, device)

    # --- 1-NN retrieval (kosinus) ---
    trn = l2norm(tr_feats)
    ten = l2norm(te_feats)
    sims = ten @ trn.T                       # (n_test, n_train)
    nn_idx = sims.argmax(axis=1)
    preds_retr = [tr_reports[i] for i in nn_idx]
    refs = te_reports

    # --- alt-sinir baseline'lar ---
    # en sik egitim raporu
    from collections import Counter
    most_common = Counter(tr_reports).most_common(1)[0][0]
    preds_mostfreq = [most_common] * len(refs)
    # sabit rastgele (seed) egitim raporu
    rng = np.random.RandomState(42)
    rand_idx = rng.randint(0, len(tr_reports), size=len(refs))
    preds_rand = [tr_reports[i] for i in rand_idx]

    print("\nMetrikler hesaplaniyor...")
    results = {}
    for name, preds in [("retrieval_1nn", preds_retr),
                        ("baseline_most_frequent", preds_mostfreq),
                        ("baseline_random", preds_rand)]:
        m = compute_rrg_metrics(preds, refs)
        results[name] = m
        print(f"  {name:24} {pretty(m)}")

    # ornek ciktilar (ilk 5 retrieval)
    samples = [{"ref": refs[i][:300], "pred_1nn": preds_retr[i][:300],
                "cosine": float(sims[i, nn_idx[i]])} for i in range(min(5, len(refs)))]

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump({"n_test": len(refs), "n_train": len(tr_reports),
               "results": results, "samples": samples},
              open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"\nKaydedildi: {args.out}")


if __name__ == "__main__":
    main()
