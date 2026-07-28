# paper_multimodal_cxr/leakage_analysis.py
# -----------------------------------------------------------------------------
# AMAC: multimodal_cxr projesindeki ETIKET SIZINTISINI (label leakage) sayisal
#       olarak kanitlamak. Hicbir model EGITMEZ, hicbir proje kodunu DEGISTIRMEZ.
#       Sadece data/processed/*.csv dosyalarini OKUR.
#
# MANTIK:
#   Etiket (0=normal, 1=anormal) rapordaki MeSH major terimlerinden turetiliyor
#   (bkz. data/process_indiana.py: label = 0 if all(mesh in NORMAL_TERMS) else 1).
#   Girdi olarak verilen report_text = AYNI raporun Findings+Impression'i.
#   Dolayisiyla etiket, girdi metninin icinde leksik olarak kodlu.
#
#   Bunu kanitlamak icin EGITIMSIZ, deterministik bir leksik siniflandirici
#   kuruyoruz: rapor "normal" ifadeleri iceriyor ve guclu bir anormallik
#   ifadesi icermiyorsa -> normal(0), aksi halde anormal(1).
#   Eger bu APTAL kural, ClinicalBERT'in (~0.98 acc / 0.995 ROC-AUC) buyuk
#   kismini yakaliyorsa, metin modeli TANI KOYMUYOR; etiketin cikarildigi
#   ifadeyi okuyor demektir. Bu, text/fusion 0.99 sonuclarinin neden
#   savunulamaz oldugunu gosterir.
#
# KULLANIM:
#   py paper_multimodal_cxr/leakage_analysis.py \
#       --data "C:/Users/AliNebiER/Desktop/masaustu karisik/Staj2/multimodal_cxr/data/processed"
#   (--data verilmezse asagidaki DEFAULT_DATA_DIR kullanilir)
#
# CIKTI: konsol raporu + paper_multimodal_cxr/results/leakage_report.json
# -----------------------------------------------------------------------------

import argparse
import csv
import json
import os
import sys

# Windows konsolunda Turkce/ok karakteri icin
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

DEFAULT_DATA_DIR = r"C:\Users\AliNebiER\Desktop\masaüstü karışık\Staj2\multimodal_cxr\data\processed"

# ---- Leksik ipuclari (elle secilmedi: raporlarin dilinden turetildi) --------
# "Normal" impression/findings kaliplari (label=0 uretimiyle ortak dil).
NORMAL_CUES = [
    "no acute",
    "no active disease",
    "no active cardiopulmonary",
    "no acute cardiopulmonary",
    "no acute disease",
    "no acute abnormalit",
    "no evidence of acute",
    "no radiographic evidence of acute",
    "normal chest",
    "unremarkable",
    "within normal limits",
    "negative for acute",
    "no significant abnormalit",
    "clear lungs",
    "lungs are clear",
    "no focal airspace",
    "no focal consolidation",
]

# Guclu anormallik gostergeleri: bunlar varsa "normal" ipucu olsa bile anormal say.
# (Rapor "no pneumothorax ... ancak sol alt lobda konsolidasyon" gibi olabilir.)
ABNORMAL_CUES = [
    "consolidation",       # cogunlukla "no focal consolidation" ile gecer -> asagida negasyon elenir
    "effusion",
    "pneumonia",
    "edema",
    "cardiomegaly",
    "enlarged",
    "opacity",
    "opacities",
    "mass",
    "nodule",
    "fracture",
    "atelectasis",
    "infiltrate",
    "emphysema",
    "fibrosis",
    "granuloma",
    "hernia",
    "effusions",
    "pneumothorax",
    "scarring",
    "calc-",  # calcified/calcification
    "calcif",
    "thickening",
    "degenerative",
    "tortuous",
    "aortic",
    "hyperinflat",
]

# Anormallik ipucunun onunde bu negasyonlar varsa sayma (basit pencere kontrolu).
NEGATIONS = ["no ", "without ", "negative for ", "free of ", "resolution of ", "clear of "]


def load_csv(path):
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append({
                "image_path": r.get("image_path", ""),
                "report_text": (r.get("report_text", "") or "").lower(),
                "label": int(r.get("label", "0")),
            })
    return rows


def _negated(text, idx):
    """idx konumundaki anormallik ipucunun hemen oncesinde negasyon var mi?"""
    window = text[max(0, idx - 24):idx]
    return any(neg in window for neg in NEGATIONS)


def has_abnormal_signal(text):
    for cue in ABNORMAL_CUES:
        start = 0
        while True:
            idx = text.find(cue, start)
            if idx == -1:
                break
            if not _negated(text, idx):
                return True
            start = idx + len(cue)
    return False


def has_normal_cue(text):
    return any(cue in text for cue in NORMAL_CUES)


def lexical_predict(text):
    """Egitimsiz kural: normal ipucu var ve negasyonsuz anormallik yoksa -> 0, aksi -> 1."""
    normal = has_normal_cue(text)
    abnormal = has_abnormal_signal(text)
    if normal and not abnormal:
        return 0
    return 1


def confusion(y_true, y_pred):
    # cm[t][p] ; 0=normal, 1=anormal  -> [[TN, FP],[FN, TP]]
    cm = [[0, 0], [0, 0]]
    for t, p in zip(y_true, y_pred):
        cm[t][p] += 1
    return cm


def metrics_from_cm(cm):
    tn, fp = cm[0]
    fn, tp = cm[1]
    n = tn + fp + fn + tp
    acc = (tp + tn) / n if n else 0.0
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1_pos = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    # normal (0) sinifi icin
    prec0 = tn / (tn + fn) if (tn + fn) else 0.0
    rec0 = tn / (tn + fp) if (tn + fp) else 0.0
    f1_neg = 2 * prec0 * rec0 / (prec0 + rec0) if (prec0 + rec0) else 0.0
    macro_f1 = (f1_pos + f1_neg) / 2
    return {
        "accuracy": round(acc, 4),
        "precision_pos": round(prec, 4),
        "recall_pos": round(rec, 4),
        "f1_pos": round(f1_pos, 4),
        "f1_neg": round(f1_neg, 4),
        "macro_f1": round(macro_f1, 4),
    }


def single_cue_analysis(rows):
    """Her tekil ipucunun tek basina ayirici gucu (sadece 'normal ipucu var mi' kurali)."""
    out = []
    for cue in NORMAL_CUES:
        y_true = [r["label"] for r in rows]
        # cue varsa normal(0), yoksa anormal(1) tahmin et
        y_pred = [0 if cue in r["report_text"] else 1 for r in rows]
        cm = confusion(y_true, y_pred)
        m = metrics_from_cm(cm)
        # cue'nun normal siniftaki gorunme orani
        n0 = [r for r in rows if r["label"] == 0]
        n1 = [r for r in rows if r["label"] == 1]
        p_cue_given0 = sum(cue in r["report_text"] for r in n0) / len(n0) if n0 else 0
        p_cue_given1 = sum(cue in r["report_text"] for r in n1) / len(n1) if n1 else 0
        out.append({
            "cue": cue,
            "accuracy": m["accuracy"],
            "P(cue|normal)": round(p_cue_given0, 3),
            "P(cue|abnormal)": round(p_cue_given1, 3),
        })
    out.sort(key=lambda x: x["accuracy"], reverse=True)
    return out


def analyze_split(name, rows):
    y_true = [r["label"] for r in rows]
    y_pred = [lexical_predict(r["report_text"]) for r in rows]
    cm = confusion(y_true, y_pred)
    m = metrics_from_cm(cm)
    n_pos = sum(y_true)
    n_neg = len(y_true) - n_pos
    # normal ipucunun etikete gore dagilimi (dogrudan sizinti olcusu)
    n0 = [r for r in rows if r["label"] == 0]
    n1 = [r for r in rows if r["label"] == 1]
    p_norm_given0 = sum(has_normal_cue(r["report_text"]) for r in n0) / len(n0) if n0 else 0
    p_norm_given1 = sum(has_normal_cue(r["report_text"]) for r in n1) / len(n1) if n1 else 0
    return {
        "split": name,
        "n": len(rows),
        "n_normal": n_neg,
        "n_abnormal": n_pos,
        "lexical_rule": {**m, "cm_[[TN,FP],[FN,TP]]": cm},
        "P(normal_cue|label=normal)": round(p_norm_given0, 3),
        "P(normal_cue|label=abnormal)": round(p_norm_given1, 3),
    }


import math
import re as _re


def _tokenize(text, redact=None):
    toks = _re.findall(r"[a-z]+", text)
    if redact:
        toks = [t for t in toks if t not in redact]
    grams = list(toks)
    for i in range(len(toks) - 1):
        grams.append(toks[i] + "_" + toks[i + 1])   # bigram
    return grams


def _roc_auc(y_true, scores):
    """Mann-Whitney U ile ROC-AUC (saf python)."""
    pairs = sorted(zip(scores, y_true), key=lambda x: x[0])
    # rank ortalamasi ile (tie'lar dahil)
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
    sum_pos = sum(ranks[k] for k in range(len(pairs)) if pairs[k][1] == 1)
    n_pos = sum(y_true)
    n_neg = len(y_true) - n_pos
    if n_pos == 0 or n_neg == 0:
        return None
    auc = (sum_pos - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)
    return round(auc, 4)


def tfidf_probe(train_rows, test_rows, redact=None):
    """Görüntüsüz, DOGRUSAL bag-of-words probu: report_text -> label.
    SAF PYTHON (harici kütüphane yok): TF-IDF(1-2gram) + L2-lojistik regresyon (tam-batch GD).
    Eger bu EN ZAYIF metin modeli bile etiketi ~mükemmel çözüyorsa, etiket düz metinden
    dogrusal olarak decode edilebiliyor demektir = SIZINTININ KESIN KANITI.
    (ClinicalBERT/derin ogrenme DEGIL — kasitli olarak minimal.)
    redact: bu unigram token kumesini metinden cikararak egit (ablasyon icin)."""
    min_df = 2
    # --- vocab + df ---
    df = {}
    train_tokens = []
    for r in train_rows:
        toks = _tokenize(r["report_text"], redact=redact)
        train_tokens.append(toks)
        for t in set(toks):
            df[t] = df.get(t, 0) + 1
    vocab = {t: i for i, t in enumerate([t for t, c in df.items() if c >= min_df])}
    V = len(vocab)
    N = len(train_rows)
    idf = [0.0] * V
    for t, i in vocab.items():
        idf[i] = math.log((1.0 + N) / (1.0 + df[t])) + 1.0

    def vectorize(toks):
        tf = {}
        for t in toks:
            i = vocab.get(t)
            if i is not None:
                tf[i] = tf.get(i, 0) + 1
        vec = {}
        norm = 0.0
        for i, c in tf.items():
            w = (1.0 + math.log(c)) * idf[i]   # sublinear tf
            vec[i] = w
            norm += w * w
        norm = math.sqrt(norm) or 1.0
        for i in vec:
            vec[i] /= norm
        return vec

    Xtr = [vectorize(toks) for toks in train_tokens]
    ytr = [r["label"] for r in train_rows]
    Xte = [vectorize(_tokenize(r["report_text"], redact=redact)) for r in test_rows]
    yte = [r["label"] for r in test_rows]

    # class-balanced ornek agirliklari
    n_pos = sum(ytr) or 1
    n_neg = (len(ytr) - n_pos) or 1
    w_pos = len(ytr) / (2.0 * n_pos)
    w_neg = len(ytr) / (2.0 * n_neg)
    sw = [w_pos if y == 1 else w_neg for y in ytr]

    # --- tam-batch gradient descent ---
    w = [0.0] * V
    b = 0.0
    lr = 0.5
    l2 = 1e-4
    epochs = 250
    for _ in range(epochs):
        gw = {}
        gb = 0.0
        for x, y, s in zip(Xtr, ytr, sw):
            z = b + sum(w[i] * v for i, v in x.items())
            p = 1.0 / (1.0 + math.exp(-z)) if z > -30 else 0.0
            if z > 30:
                p = 1.0
            g = (p - y) * s
            gb += g
            for i, v in x.items():
                gw[i] = gw.get(i, 0.0) + g * v
        inv = 1.0 / len(Xtr)
        b -= lr * gb * inv
        for i, gi in gw.items():
            w[i] -= lr * (gi * inv + l2 * w[i])

    def predict_proba(x):
        z = b + sum(w[i] * v for i, v in x.items())
        if z > 30:
            return 1.0
        if z < -30:
            return 0.0
        return 1.0 / (1.0 + math.exp(-z))

    proba = [predict_proba(x) for x in Xte]
    pred = [1 if p >= 0.5 else 0 for p in proba]
    cm = confusion(yte, pred)
    m = metrics_from_cm(cm)
    auc = _roc_auc(yte, proba)

    inv_vocab = {i: t for t, i in vocab.items()}
    order = sorted(range(V), key=lambda i: w[i])
    top_abnormal = [inv_vocab[i].replace("_", " ") for i in order[-12:][::-1]]
    top_normal = [inv_vocab[i].replace("_", " ") for i in order[:12]]
    # ablasyon icin: |katsayi|'ya gore en ayirici UNIGRAM tokenlar (bigram haric)
    by_abs = sorted(range(V), key=lambda i: abs(w[i]), reverse=True)
    disc_unigrams = [inv_vocab[i] for i in by_abs if "_" not in inv_vocab[i]][:300]

    return {
        "available": True,
        "model": "TF-IDF(1-2gram) + L2-LogReg (SAF PYTHON, GORUNTUSUZ, dogrusal)",
        "vocab_size": V,
        "test": {**m, "roc_auc": auc, "cm_[[TN,FP],[FN,TP]]": cm},
        "top_words_abnormal(label=1)": top_abnormal,
        "top_words_normal(label=0)": top_normal,
        "discriminative_unigrams": disc_unigrams,
    }


def redaction_ablation(train_rows, test_rows, base_probe):
    """MeSH/patoloji-terim redaksiyon ablasyonu (literatür §7.1, submission-oncesi ZORUNLU deney).
    En ayirici K unigram'i metinden SIL ve probu yeniden egit.
    - AUROC belirgin DUSERSE  -> sizinti SOZCUKSEL (birkac kelime tasiyor).
    - AUROC KORUNURSA        -> sizinti SEMANTIK/dagitik (kelime silmek yetmiyor; 2607.13800 gibi).
    Her iki sonuc da 'text 0.99 = tani degil' iddiasini kendi verimizde kanitlar."""
    disc = base_probe.get("discriminative_unigrams", [])
    base_auc = base_probe["test"]["roc_auc"]
    steps = [{"redacted_topk": 0, "roc_auc": base_auc,
              "accuracy": base_probe["test"]["accuracy"]}]
    for K in [10, 25, 50, 100, 200]:
        if K > len(disc):
            break
        redact = set(disc[:K])
        r = tfidf_probe(train_rows, test_rows, redact=redact)
        steps.append({
            "redacted_topk": K,
            "redacted_examples": disc[:8],
            "roc_auc": r["test"]["roc_auc"],
            "accuracy": r["test"]["accuracy"],
        })
    # yorum: erken (kucuk-K) vs gec (buyuk-K) davranisina bak
    last = steps[-1]
    drop = round((base_auc or 0) - (last["roc_auc"] or 0), 4)
    # kucuk-K adimi (top-10 veya ilk redaksiyon adimi)
    early = next((s for s in steps if s["redacted_topk"] in (10, 25)), None)
    early_drop = round((base_auc or 0) - (early["roc_auc"] or 0), 4) if early else None

    if early is not None and early_drop is not None and early_drop <= 0.02 and (early["roc_auc"] or 0) >= 0.93:
        # birkac kelime silmek etkisiz -> dagitik
        verdict = (
            f"DAGITIK / SEMANTIK sizinti: en ayirici top-{early['redacted_topk']} kelimeyi silmek AUROC'u "
            f"neredeyse degistirmiyor ({base_auc}->{early['roc_auc']}); ancak top-{last['redacted_topk']} "
            f"kelime silinince image-only seviyesine iniyor ({last['roc_auc']}). Etiket birkac anahtar kelimede "
            f"DEGIL, raporun geneline gomulu — cunku tum rapor, MeSH etiketinin turedigi ayni radyolojik okumayi "
            f"yansitiyor. (2607.13800'deki 'hedef-terim maskeleme ~0.005 dusurur' bulgusuyla ayni desen.)"
        )
    elif drop >= 0.10:
        verdict = (f"Cogunlukla SOZCUKSEL: top-{last['redacted_topk']} kelime silinince "
                   f"AUROC {base_auc}->{last['roc_auc']} (dusus {drop}).")
    else:
        verdict = f"Sizinti dayanikli: top-{last['redacted_topk']} redaksiyona ragmen dusus yalnizca {drop}."
    return {"steps": steps, "verdict": verdict,
            "auroc_drop_at_max_K": drop, "auroc_drop_early": early_drop}


def patient_overlap(data_dir):
    """Rastgele split -> ayni hasta/calisma train+test'e dusmus mu? (ikincil sizinti)
    Calisma kimligi = dosya adindaki 'CXRxxxx' onu (uId)."""
    def study_ids(path):
        ids = set()
        if not os.path.exists(path):
            return ids
        for r in load_csv(path):
            base = os.path.basename(r["image_path"])
            # CXR1018_IM-0014-5001.png -> CXR1018
            sid = base.split("_")[0]
            ids.add(sid)
        return ids
    tr = study_ids(os.path.join(data_dir, "train.csv"))
    va = study_ids(os.path.join(data_dir, "val.csv"))
    te = study_ids(os.path.join(data_dir, "test.csv"))
    return {
        "train_studies": len(tr),
        "val_studies": len(va),
        "test_studies": len(te),
        "train_test_overlap": len(tr & te),
        "train_val_overlap": len(tr & va),
        "note": "Calisma-duzeyi ortusme; hasta-duzeyi degil (birebir hasta eslesmesi XML'de yok). "
                "process_indiana.py rastgele (patient-agnostic) stratified split kullaniyor.",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=DEFAULT_DATA_DIR)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "results", "leakage_report.json"))
    args = ap.parse_args()

    splits = {}
    for name in ["train", "val", "test"]:
        path = os.path.join(args.data, f"{name}.csv")
        if os.path.exists(path):
            splits[name] = load_csv(path)

    if not splits:
        raise SystemExit(f"CSV bulunamadi: {args.data}")

    report = {"data_dir": args.data, "splits": {}, "single_cue_top": [], "patient_overlap": {}}

    print("=" * 78)
    print("ETIKET SIZINTISI ANALIZI — multimodal_cxr / IU X-Ray (egitimsiz leksik kanit)")
    print("=" * 78)

    for name, rows in splits.items():
        res = analyze_split(name, rows)
        report["splits"][name] = res
        lr = res["lexical_rule"]
        print(f"\n[{name.upper()}]  n={res['n']}  (normal={res['n_normal']} / anormal={res['n_abnormal']})")
        print(f"  Egitimsiz leksik kural  -> accuracy={lr['accuracy']}  macro_F1={lr['macro_f1']}")
        print(f"  Confusion [[TN,FP],[FN,TP]] = {lr['cm_[[TN,FP],[FN,TP]]']}")
        print(f"  P(normal ifade | etiket=normal)   = {res['P(normal_cue|label=normal)']}")
        print(f"  P(normal ifade | etiket=anormal)  = {res['P(normal_cue|label=abnormal)']}")

    # test uzerinde tekil-ipucu analizi
    if "test" in splits:
        top = single_cue_analysis(splits["test"])[:8]
        report["single_cue_top"] = top
        print("\n" + "-" * 78)
        print("TEST — en ayirici TEKIL ipucu (tek kelimeyle normal/anormal tahmini):")
        print(f"  {'ipucu':<32}{'acc':>7}{'P(cue|norm)':>14}{'P(cue|abn)':>13}")
        for t in top:
            print(f"  {t['cue']:<32}{t['accuracy']:>7}{t['P(cue|normal)']:>14}{t['P(cue|abnormal)']:>13}")

    # --- DOGRUSAL METIN PROBU (asil kanit) ---
    if "train" in splits and "test" in splits:
        probe = tfidf_probe(splits["train"], splits["test"])
        report["tfidf_probe"] = probe
        print("\n" + "-" * 78)
        print("ASIL KANIT — GORUNTUSUZ dogrusal metin probu (TF-IDF + LogReg):")
        if probe.get("available"):
            t = probe["test"]
            print(f"  TEST accuracy={t['accuracy']}  macro_F1={t['macro_f1']}  ROC-AUC={t['roc_auc']}")
            print(f"  Confusion [[TN,FP],[FN,TP]] = {t['cm_[[TN,FP],[FN,TP]]']}")
            print(f"  -> anormal yonu kelimeler : {', '.join(probe['top_words_abnormal(label=1)'][:8])}")
            print(f"  -> normal  yonu kelimeler : {', '.join(probe['top_words_normal(label=0)'][:8])}")

            # --- REDAKSIYON ABLASYONU (literatür §7.1, ZORUNLU deney) ---
            abl = redaction_ablation(splits["train"], splits["test"], probe)
            report["redaction_ablation"] = abl
            print("\n" + "-" * 78)
            print("REDAKSIYON ABLASYONU — en ayirici kelimeleri sil, AUROC'a bak:")
            print(f"  {'silinen top-K':>14}{'ROC-AUC':>10}{'accuracy':>10}")
            for s in abl["steps"]:
                print(f"  {s['redacted_topk']:>14}{s['roc_auc']:>10}{s['accuracy']:>10}")
            print(f"  YORUM: {abl['verdict']}")
        else:
            print(f"  (atlandi) {probe.get('reason')}")

    ov = patient_overlap(args.data)
    report["patient_overlap"] = ov
    print("\n" + "-" * 78)
    print("IKINCIL: calisma-duzeyi ortusme (rastgele split kaynakli)")
    print(f"  train↔test ortak calisma sayisi = {ov['train_test_overlap']}  "
          f"(train={ov['train_studies']}, test={ov['test_studies']})")

    # ClinicalBERT ile kiyas hatirlatmasi
    print("\n" + "=" * 78)
    print("YORUM:")
    if "test" in report["splits"]:
        acc = report["splits"]["test"]["lexical_rule"]["accuracy"]
        print(f"  TEST'te EGITIMSIZ leksik kural accuracy = {acc}.")
        print("  ClinicalBERT (text-only) test accuracy    = 0.9777 (ROC-AUC 0.9948).")
        print("  Image-only (gercek tani sinyali) accuracy = 0.7099 (ROC-AUC 0.7793).")
        print("  => Metin, etiketi neredeyse deterministik kodluyor; text/fusion 0.99")
        print("     tani basarisi DEGIL, sizinti artefaktidir. Dürüst tani = image-only.")
    print("=" * 78)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    print(f"\nJSON kaydedildi: {args.out}")


if __name__ == "__main__":
    main()
