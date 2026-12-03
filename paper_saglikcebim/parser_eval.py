# paper_saglikcebim/parser_eval.py
# -----------------------------------------------------------------------------
# LAB RAPORU AYRISTIRICI DEGERLENDIRMESI (Makale Bolum 4.4)
#
# Bu arac PROJEYI DEGISTIRMEZ; yalnizca backend/app/services/pdf_parser.parse_pdf'i
# cagirir ve ciktisini elle yazilmis altin etiketlerle karsilastirir.
#
# Altin etiket CSV'si (UTF-8, baslikli; her test satiri bir satir):
#   rapor_id,format_tipi,satir_no,test_adi_ham,test_kanonik,deger,birim,ref_min,ref_max,durum
#   - rapor_id    : PDF dosya adi uzantisiz (rapor_id.pdf --pdf-dir icinde aranir)
#   - test_kanonik: normalizer kanonik adi (hemoglobin, wbc, ldl, trigliserid, dansite ...)
#   - deger       : sayi (13.5) ya da metinsel sonuc (Negatif)
#   - ref_min/max : bos birakilabilir
#   - durum       : D (dusuk) / N (normal) / Y (yuksek) / B (belirsiz: yas/cinsiyet bazli)
#
# Olculenler:
#   Satir duzeyi    : kesinlik, duyarlilik, F1 (altin satir ayristiricida bulundu mu)
#   Alan duzeyi     : eslesen satirlarda kanonik ad / deger / birim / ref_min / ref_max / durum
#   Tam eslesme     : tum alanlari dogru olan altin satirlarin payi (paydada TUM altin satirlar)
#   Format kirilimi : format_tipi basina ayni metrikler
#
# Kullanim (repo kokunden):
#   python paper_saglikcebim/parser_eval.py --gold makale/parser_gold.csv --pdf-dir makale/parser_pdfs
# Cikti: paper_saglikcebim/results/parser_eval.json + parser_eval_rows.csv (hata analizi)
# -----------------------------------------------------------------------------
import argparse
import csv
import json
import os
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["test_kanonik", "deger", "birim", "ref_min", "ref_max", "durum"]
STATUS_MAP = {"low": "D", "normal": "N", "high": "Y", "abnormal": "Y", "indeterminate": "B"}


def _num(x):
    if x is None:
        return None
    s = str(x).strip().replace(",", ".")
    if s == "":
        return None
    try:
        return float(s)
    except ValueError:
        return None


def _num_eq(a, b, tol=1e-6):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(a - b) <= tol * max(1.0, abs(a), abs(b))


def _fold(s):
    from app.services.normalizer import _fold_text  # noqa: E402
    return _fold_text(str(s or "")).strip()


def _unit_eq(a, b):
    norm = lambda u: _fold(u).replace("μ", "u").replace("µ", "u").replace(" ", "")
    return norm(a) == norm(b)


def pred_fields(p):
    text = p.get("value_text")
    return {
        "test_kanonik": p["test_name"],
        "deger": text if text else p["value"],
        "birim": p.get("unit") or "",
        "ref_min": p.get("ref_min"),
        "ref_max": p.get("ref_max"),
        "durum": STATUS_MAP.get(p.get("status"), str(p.get("status"))),
    }


def field_ok(field, gold, pred):
    if field == "test_kanonik":
        return gold["test_kanonik"].strip().lower() == str(pred["test_kanonik"]).lower()
    if field == "deger":
        g = _num(gold["deger"])
        if g is None:  # metinsel sonuc
            return _fold(gold["deger"]) == _fold(pred["deger"])
        return _num_eq(g, _num(pred["deger"]))
    if field == "birim":
        return _unit_eq(gold["birim"], pred["birim"])
    if field in ("ref_min", "ref_max"):
        return _num_eq(_num(gold[field]), _num(pred[field]))
    if field == "durum":
        return gold["durum"].strip().upper() == pred["durum"]
    raise KeyError(field)


def match_report(gold_rows, preds):
    """Altin satir -> tahmin eslestirmesi (acgozlu).

    Puan: kanonik ad esit (2) + deger esit (1). Puan 0 ise eslesme yok.
    Kanonik ad yanlis ama deger dogru olan tahmin de eslesir; boylece
    "LDL -> Kolesterol" gibi hatalar ad dogrulugunda gorunur.
    """
    pf = [pred_fields(p) for p in preds]
    candidates = []
    for gi, g in enumerate(gold_rows):
        for pi, p in enumerate(pf):
            score = 2 * field_ok("test_kanonik", g, p) + field_ok("deger", g, p)
            if score:
                candidates.append((-score, gi, pi))
    candidates.sort()
    used_g, used_p, pairs = set(), set(), {}
    for _, gi, pi in candidates:
        if gi in used_g or pi in used_p:
            continue
        used_g.add(gi)
        used_p.add(pi)
        pairs[gi] = pi
    return pairs, pf


def summarize(records, n_pred):
    n_gold = len(records)
    matched = [r for r in records if r["matched"]]
    tp = len(matched)
    precision = tp / n_pred if n_pred else 0.0
    recall = tp / n_gold if n_gold else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    field_acc = {
        f: (sum(r[f"ok_{f}"] for r in matched) / tp if tp else None) for f in FIELDS
    }
    exact = sum(1 for r in matched if all(r[f"ok_{f}"] for f in FIELDS))
    return {
        "gold_rows": n_gold,
        "predicted_rows": n_pred,
        "matched_rows": tp,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "field_accuracy_on_matched": field_acc,
        "exact_match_rate": exact / n_gold if n_gold else 0.0,
    }


def _git_hash():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        return None


def _parser_dirty():
    try:
        out = subprocess.check_output(
            ["git", "status", "--porcelain", "backend/app/services/pdf_parser.py",
             "backend/app/services/normalizer.py"], cwd=ROOT, text=True)
        return bool(out.strip())
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gold", required=True)
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--backend", default=str(ROOT / "backend"))
    ap.add_argument("--out", default=str(ROOT / "paper_saglikcebim" / "results"))
    args = ap.parse_args()

    os.environ.setdefault("SECRET_KEY", "parser-eval")
    sys.path.insert(0, args.backend)
    from app.services.pdf_parser import parse_pdf  # noqa: E402

    with open(args.gold, encoding="utf-8-sig", newline="") as f:
        gold = list(csv.DictReader(f))
    missing = {"rapor_id", "format_tipi", *FIELDS} - set(gold[0].keys() if gold else [])
    if missing:
        sys.exit(f"Altin CSV'de eksik sutun(lar): {sorted(missing)}")

    by_report = defaultdict(list)
    for g in gold:
        by_report[g["rapor_id"]].append(g)

    records, pred_count_total = [], 0
    pred_count_by_format = defaultdict(int)
    for rid, rows in by_report.items():
        pdf = Path(args.pdf_dir) / f"{rid}.pdf"
        if not pdf.exists():
            sys.exit(f"PDF bulunamadi: {pdf}")
        preds = parse_pdf(pdf)
        pred_count_total += len(preds)
        fmt = rows[0]["format_tipi"]
        if len({r["format_tipi"] for r in rows}) > 1:
            sys.exit(f"{rid}: bir raporda tek format_tipi olmali")
        pred_count_by_format[fmt] += len(preds)
        pairs, pf = match_report(rows, preds)
        for gi, g in enumerate(rows):
            rec = {"rapor_id": rid, "format_tipi": fmt, "satir_no": g.get("satir_no"),
                   "test_adi_ham": g.get("test_adi_ham"), "matched": gi in pairs}
            p = pf[pairs[gi]] if gi in pairs else None
            for fld in FIELDS:
                rec[f"gold_{fld}"] = g[fld]
                rec[f"pred_{fld}"] = "" if p is None else p[fld]
                rec[f"ok_{fld}"] = bool(p is not None and field_ok(fld, g, p))
            records.append(rec)
        # Altinda karsiligi olmayan tahminler (yanlis pozitif) hata analizine
        for pi, p in enumerate(pf):
            if pi not in pairs.values():
                rec = {"rapor_id": rid, "format_tipi": fmt, "satir_no": "", "test_adi_ham": "",
                       "matched": False, "false_positive": True}
                for fld in FIELDS:
                    rec[f"gold_{fld}"] = ""
                    rec[f"pred_{fld}"] = p[fld]
                    rec[f"ok_{fld}"] = False
                records.append(rec)

    gold_records = [r for r in records if not r.get("false_positive")]
    result = {
        "parser_commit": _git_hash(),
        "parser_uncommitted_changes": _parser_dirty(),
        "n_reports": len(by_report),
        "overall": summarize(gold_records, pred_count_total),
        "by_format": {
            fmt: summarize([r for r in gold_records if r["format_tipi"] == fmt],
                           pred_count_by_format[fmt])
            for fmt in sorted({r["format_tipi"] for r in gold_records})
        },
    }

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "parser_eval.json").write_text(json.dumps(result, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    cols = ["rapor_id", "format_tipi", "satir_no", "test_adi_ham", "matched", "false_positive"]
    cols += [f"{k}_{f}" for f in FIELDS for k in ("gold", "pred", "ok")]
    with open(out / "parser_eval_rows.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in records:
            w.writerow({"false_positive": False, **r})

    o = result["overall"]
    print(f"Rapor: {result['n_reports']}  altin satir: {o['gold_rows']}  tahmin: {o['predicted_rows']}")
    print(f"Satir P/R/F1: {o['precision']:.3f} / {o['recall']:.3f} / {o['f1']:.3f}")
    print("Alan dogrulugu (eslesen satirlar): " + ", ".join(
        f"{k}={v:.3f}" if v is not None else f"{k}=-"
        for k, v in o["field_accuracy_on_matched"].items()))
    print(f"Tam eslesme orani: {o['exact_match_rate']:.3f}")
    print(f"{'Format':<28}{'n':>5}{'P':>7}{'R':>7}{'F1':>7}{'Tam':>7}")
    for fmt, m in result["by_format"].items():
        print(f"{fmt:<28}{m['gold_rows']:>5}{m['precision']:>7.3f}{m['recall']:>7.3f}"
              f"{m['f1']:>7.3f}{m['exact_match_rate']:>7.3f}")
    if result["parser_uncommitted_changes"]:
        print("\nUYARI: pdf_parser.py/normalizer.py commit'lenmemis degisiklik iceriyor; "
              "makale icin once kodu dondurup commit'leyin.")
    print(f"\nKaydedildi: {out / 'parser_eval.json'}, {out / 'parser_eval_rows.csv'}")


if __name__ == "__main__":
    main()
