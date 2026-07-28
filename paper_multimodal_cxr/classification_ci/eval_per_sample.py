# paper_multimodal_cxr/classification_ci/eval_per_sample.py
# -----------------------------------------------------------------------------
# ADIM A (GPU): 4 modelin (image/text/late_fusion/cross_attention) val+test uzerinde
# ORNEK-BAZLI olasiliklarini uretir. Onlarin src/ model siniflarini ICE AKTARIR
# (eval.py mantiginin AYNISI) ama multimodal_cxr kodunu DEGISTIRMEZ. Ciktiyi
# persample.json'a onbellekler; guven-araligi/istatistik analizi ADIM B'de (torch'suz).
#
# KULLANIM (torch'lu Python 3.14):
#   <py314> paper_multimodal_cxr/classification_ci/eval_per_sample.py
# -----------------------------------------------------------------------------
import csv
import json
import os
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = r"C:\Users\AliNebiER\Desktop\masaüstü karışık\Staj2\multimodal_cxr"
HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, "persample.json")

# onlarin src/ importlari icin proje kokune gec
os.chdir(ROOT)
sys.path.insert(0, ROOT)

MODELS = [
    ("image",           "runs/image_only_best.ckpt"),
    ("text",            "runs/text_only_best.ckpt"),
    ("late_fusion",     "runs/late_fusion_best.ckpt"),
    ("cross_attention", "runs/cross_attention_best.ckpt"),
]


def read_rows(csv_path):
    with open(csv_path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def run():
    import numpy as np
    import torch
    from torch.utils.data import DataLoader
    from transformers import AutoTokenizer

    from src.datasets import CSVImageTextDataset, collate_fn
    from src.utils.metrics import to_device
    from eval import load_model  # onlarin load_model'i (cfg+state_dict)

    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Cihaz: {device}")

    val_csv = "data/processed/val.csv"
    test_csv = "data/processed/test.csv"
    val_rows = read_rows(val_csv)
    test_rows = read_rows(test_csv)

    result = {
        "n_val": len(val_rows),
        "n_test": len(test_rows),
        "val_labels": [int(r["label"]) for r in val_rows],
        "test_labels": [int(r["label"]) for r in test_rows],
        "test_reports": [r["report_text"] for r in test_rows],
        "test_image": [os.path.basename(r["image_path"]) for r in test_rows],
        "models": {},
    }

    @torch.no_grad()
    def infer(model, model_type, loader, cfg):
        probs = []
        for batch in loader:
            imgs, labels, _, toks = to_device(batch, device)
            if model_type == "image":
                logits = model(imgs)
            elif model_type == "text":
                logits = model(toks["input_ids"], toks["attention_mask"])
            else:
                logits = model(imgs, toks["input_ids"], toks["attention_mask"])
            probs += torch.sigmoid(logits).cpu().numpy().ravel().tolist()
        return probs

    for model_type, ckpt in MODELS:
        if not os.path.exists(ckpt):
            print(f"[SKIP] {ckpt} yok")
            continue
        print(f"\n[{model_type}] yukleniyor: {ckpt}")
        try:
            model, cfg = load_model(ckpt, model_type, device)
            tokenizer = None
            if model_type in ("text", "late_fusion", "cross_attention"):
                tokenizer = AutoTokenizer.from_pretrained(
                    cfg.get("text_model_name", "emilyalsentzer/Bio_ClinicalBERT"))
            bs = min(int(cfg.get("batch_size", 16)), 16)  # 6GB icin guvenli
            imgsz = int(cfg["image_size"])

            def loader_for(csv_path):
                ds = CSVImageTextDataset(csv_path, image_size=imgsz, tokenizer=tokenizer, augment=False)
                return DataLoader(ds, batch_size=bs, shuffle=False, collate_fn=collate_fn)

            vp = infer(model, model_type, loader_for(val_csv), cfg)
            tp = infer(model, model_type, loader_for(test_csv), cfg)
            result["models"][model_type] = {"val_prob": vp, "test_prob": tp}
            print(f"  OK val={len(vp)} test={len(tp)}")
            del model
            if device == "cuda":
                torch.cuda.empty_cache()
        except Exception as e:
            import traceback
            print(f"  HATA: {e}")
            traceback.print_exc()

    json.dump(result, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"\nKaydedildi: {OUT}  (modeller: {list(result['models'])})")


if __name__ == "__main__":
    run()
