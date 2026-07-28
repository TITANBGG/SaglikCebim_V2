# paper_multimodal_cxr/report_gen/train_decoder.py
# -----------------------------------------------------------------------------
# RRG MODEL #2: gorutu -> rapor URETIMI (egitilmis, sizintisiz).
# Dondurulmus DenseNet-121 uzamsal ozellikleri (7x7=49 token) uzerine kucuk bir
# Transformer decoder egitir (kelime-duzeyi). 6GB VRAM'a rahat sigar; ozellikler
# onbellekli oldugundan egitim hizlidir. multimodal_cxr kodunu DEGISTIRMEZ.
#
# KULLANIM (torch'lu Python 3.14):
#   <py314> paper_multimodal_cxr/report_gen/train_decoder.py --epochs 40
# -----------------------------------------------------------------------------
import argparse
import json
import math
import os
import sys
from collections import Counter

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

PAD, BOS, EOS, UNK = "<pad>", "<bos>", "<eos>", "<unk>"


def load_rows(csv_path):
    import csv
    rows = []
    with open(csv_path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append({"image_path": r["image_path"], "report_text": r["report_text"]})
    return rows


def resolve(root, rel):
    p = rel.replace("\\", os.sep).replace("/", os.sep)
    return p if os.path.isabs(p) else os.path.join(root, p)


def encode_spatial(name, rows, root, device, batch=32):
    """Dondurulmus DenseNet-121 uzamsal ozellikleri (N,49,1024). Onbellekli."""
    import torch
    import torchvision
    from torchvision.models import DenseNet121_Weights
    from PIL import Image

    cache_f = os.path.join(CACHE, f"{name}_spatial.npy")
    cache_m = os.path.join(CACHE, f"{name}_spatial_meta.json")
    if os.path.exists(cache_f) and os.path.exists(cache_m):
        feats = np.load(cache_f)
        reports = json.load(open(cache_m, encoding="utf-8"))["reports"]
        print(f"  [{name}] uzamsal onbellek: {feats.shape}")
        return feats, reports

    os.makedirs(CACHE, exist_ok=True)
    weights = DenseNet121_Weights.IMAGENET1K_V1
    net = torchvision.models.densenet121(weights=weights).features.eval().to(device)
    tf = weights.transforms()

    feats, reports = [], []
    buf, = ([],)
    def flush():
        nonlocal buf
        if not buf:
            return
        with torch.no_grad():
            x = torch.stack(buf).to(device)
            fmap = net(x)                       # (B,1024,7,7)
            fmap = fmap.flatten(2).transpose(1, 2)  # (B,49,1024)
        feats.extend(list(fmap.cpu().numpy().astype(np.float32)))
        buf = []
    for r in rows:
        path = resolve(root, r["image_path"])
        if not os.path.exists(path):
            continue
        try:
            img = Image.open(path).convert("RGB")
        except Exception:
            continue
        buf.append(tf(img)); reports.append(r["report_text"])
        if len(buf) >= batch:
            flush()
    flush()
    feats = np.asarray(feats, dtype=np.float32)
    np.save(cache_f, feats)
    json.dump({"reports": reports}, open(cache_m, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"  [{name}] uzamsal encode: {feats.shape}")
    return feats, reports


def build_vocab(reports, min_df=2, max_len=60):
    cnt = Counter()
    for r in reports:
        cnt.update(r.lower().split())
    itos = [PAD, BOS, EOS, UNK] + [w for w, c in cnt.items() if c >= min_df]
    stoi = {w: i for i, w in enumerate(itos)}
    return itos, stoi


def encode_report(text, stoi, max_len):
    toks = text.lower().split()[: max_len - 2]
    ids = [stoi[BOS]] + [stoi.get(t, stoi[UNK]) for t in toks] + [stoi[EOS]]
    return ids


class RRGDecoder:
    pass


def build_model(vocab_size, d_model=256, nhead=8, layers=3, ff=1024, dropout=0.1, feat_dim=1024, max_len=60):
    import torch
    import torch.nn as nn

    class Model(nn.Module):
        def __init__(self):
            super().__init__()
            self.vis = nn.Linear(feat_dim, d_model)
            self.emb = nn.Embedding(vocab_size, d_model, padding_idx=0)
            self.pos = nn.Embedding(max_len, d_model)
            dec = nn.TransformerDecoderLayer(d_model, nhead, ff, dropout, batch_first=True)
            self.dec = nn.TransformerDecoder(dec, layers)
            self.out = nn.Linear(d_model, vocab_size)
            self.d_model = d_model

        def forward(self, feats, tgt_in):
            # feats (B,49,feat_dim) ; tgt_in (B,T)
            mem = self.vis(feats)                                # (B,49,d)
            T = tgt_in.size(1)
            pos = torch.arange(T, device=tgt_in.device).unsqueeze(0)
            x = self.emb(tgt_in) * math.sqrt(self.d_model) + self.pos(pos)
            causal = torch.triu(torch.ones(T, T, device=tgt_in.device) * float("-inf"), diagonal=1)
            pad_mask = tgt_in.eq(0)
            h = self.dec(x, mem, tgt_mask=causal, tgt_key_padding_mask=pad_mask)
            return self.out(h)                                   # (B,T,V)

    return Model()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--lr", type=float, default=3e-4)
    ap.add_argument("--max_len", type=int, default=60)
    ap.add_argument("--out", default=os.path.join(HERE, "results", "trained_decoder.json"))
    args = ap.parse_args()

    import torch
    import torch.nn as nn
    device = "cuda" if torch.cuda.is_available() else "cpu"
    torch.manual_seed(42)
    print(f"Cihaz: {device}")

    dd = os.path.join(args.root, "data", "processed")
    tr_rows = load_rows(os.path.join(dd, "train.csv"))
    va_rows = load_rows(os.path.join(dd, "val.csv"))
    te_rows = load_rows(os.path.join(dd, "test.csv"))

    print("Uzamsal ozellikler...")
    tr_f, tr_r = encode_spatial("train", tr_rows, args.root, device)
    va_f, va_r = encode_spatial("val", va_rows, args.root, device)
    te_f, te_r = encode_spatial("test", te_rows, args.root, device)

    itos, stoi = build_vocab(tr_r, min_df=2, max_len=args.max_len)
    print(f"Vocab: {len(itos)}")

    def make_batches(feats, reports, shuffle):
        idx = np.arange(len(reports))
        if shuffle:
            np.random.RandomState(0).shuffle(idx)
        for s in range(0, len(idx), args.batch):
            bi = idx[s:s + args.batch]
            seqs = [encode_report(reports[i], stoi, args.max_len) for i in bi]
            T = max(len(x) for x in seqs)
            arr = np.zeros((len(bi), T), dtype=np.int64)
            for j, sq in enumerate(seqs):
                arr[j, :len(sq)] = sq
            fb = torch.tensor(feats[bi], device=device)
            tb = torch.tensor(arr, device=device)
            yield fb, tb

    model = build_model(len(itos), max_len=args.max_len).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    crit = nn.CrossEntropyLoss(ignore_index=0, label_smoothing=0.1)
    nparams = sum(p.numel() for p in model.parameters())
    print(f"Model parametre: {nparams/1e6:.2f}M")

    @torch.no_grad()
    def greedy_decode(feats):
        model.eval()
        preds = []
        for s in range(0, len(feats), args.batch):
            fb = torch.tensor(feats[s:s + args.batch], device=device)
            B = fb.size(0)
            ys = torch.full((B, 1), stoi[BOS], dtype=torch.long, device=device)
            done = torch.zeros(B, dtype=torch.bool, device=device)
            for _ in range(args.max_len - 1):
                logits = model(fb, ys)[:, -1, :]
                nxt = logits.argmax(-1, keepdim=True)
                ys = torch.cat([ys, nxt], dim=1)
                done = done | nxt.squeeze(1).eq(stoi[EOS])
                if done.all():
                    break
            for row in ys.tolist():
                words = []
                for t in row[1:]:
                    if t == stoi[EOS]:
                        break
                    if t not in (stoi[PAD], stoi[BOS]):
                        words.append(itos[t])
                preds.append(" ".join(words))
        return preds

    best_val, best_state = -1, None
    for ep in range(1, args.epochs + 1):
        model.train()
        tot = 0.0
        for fb, tb in make_batches(tr_f, tr_r, shuffle=True):
            logits = model(fb, tb[:, :-1])
            loss = crit(logits.reshape(-1, logits.size(-1)), tb[:, 1:].reshape(-1))
            opt.zero_grad(); loss.backward()
            nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            opt.step()
            tot += loss.item()
        if ep % 5 == 0 or ep == args.epochs:
            vp = greedy_decode(va_f)
            vm = compute_rrg_metrics(vp, va_r)
            score = vm["BLEU-4"] + vm["ROUGE-L"]
            print(f"  ep{ep:3d} loss={tot:.1f}  VAL {pretty(vm)}")
            if score > best_val:
                best_val = score
                best_state = {k: v.detach().cpu().clone() for k, v in model.state_dict().items()}

    if best_state:
        model.load_state_dict(best_state)
    print("\nTEST degerlendirmesi (en iyi VAL):")
    tp = greedy_decode(te_f)
    tm = compute_rrg_metrics(tp, te_r)
    print(f"  TEST {pretty(tm)}")

    samples = [{"ref": te_r[i][:300], "pred": tp[i][:300]} for i in range(min(6, len(te_r)))]
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump({"model": "DenseNet121(frozen)->Transformer decoder (3L,d256)",
               "params_M": round(nparams / 1e6, 2), "vocab": len(itos),
               "test_metrics": tm, "samples": samples},
              open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(f"Kaydedildi: {args.out}")


if __name__ == "__main__":
    main()
