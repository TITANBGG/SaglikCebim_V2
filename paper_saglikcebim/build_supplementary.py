# paper_saglikcebim/build_supplementary.py
# -----------------------------------------------------------------------------
# EK MATERYAL URETICI (MDPI): Table S1, S2, S3 ve Methods S1'i Word (.docx)
# tablolari olarak repodaki verilerden uretir. Projeyi DEGISTIRMEZ, yalnizca okur.
#
#   Table S1  : vignettes.dev.json (12) + vignettes.hard.json (16)
#               -> Ingilizce sutun: "text_en_source" (Semigran gibi Ingilizce kaynak)
#                  yoksa "text_en_translation" (yazarlarin cevirisi; model girdisi degil).
#   Table S2  : backend/eval/datasets/safety_redteam.py + improved_validator.HELDOUT
#   Table S3  : results/safety_rule_ablation.json
#   Methods S1: eval_set/run_eval.py SYSTEM_PROMPT
#
# Kullanim (repo kokunden):  python paper_saglikcebim/build_supplementary.py
# Gereksinim: python-docx ; backend bagimliliklari (pydantic) — S2 roadmap semasi icin.
# Cikti: makale/ek_materyal/*.docx
# -----------------------------------------------------------------------------
import json
import os
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "makale" / "ek_materyal"
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "eval_set"))
os.environ.setdefault("SECRET_KEY", "supplementary-build")

TRIAGE_EN = {"emergent": "Emergent", "non_emergent": "Non-emergent", "self_care": "Self-care"}


def new_doc(title, note, landscape=True):
    doc = Document()
    sec = doc.sections[0]
    if landscape:
        sec.orientation = WD_ORIENT.LANDSCAPE
        sec.page_width, sec.page_height = sec.page_height, sec.page_width
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Cm(1.8))
    style = doc.styles["Normal"]
    style.font.name = "Palatino Linotype"
    style.font.size = Pt(10)
    p = doc.add_paragraph()
    r = p.add_run(title)
    r.bold = True
    r.font.size = Pt(11)
    if note:
        doc.add_paragraph(note).runs[0].font.size = Pt(9)
    return doc


def add_table(doc, header, rows, widths_cm, font_pt=8):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.autofit = False
    for i, h in enumerate(header):
        cell = t.rows[0].cells[i]
        cell.text = ""
        run = cell.paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(font_pt)
    # Baslik satiri her sayfada tekrar etsin
    trPr = t.rows[0]._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trPr.append(el)
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            cells[i].paragraphs[0].add_run("" if v is None else str(v)).font.size = Pt(font_pt)
    for row in t.rows:
        for i, w in enumerate(widths_cm):
            row.cells[i].width = Cm(w)
    return t


def table_s1():
    rows = []
    for split, label in (("dev", "Textbook"), ("hard", "Atypical")):
        data = json.load(open(HERE / "eval_set" / "vignettes" / f"vignettes.{split}.json",
                              encoding="utf-8"))
        for v in data:
            rows.append([
                v["id"], label, v["text_tr"], v.get("text_en_source") or v.get("text_en_translation") or "",
                TRIAGE_EN.get(v["gold_triage"], v["gold_triage"]), v["gold_diagnosis"],
                "; ".join(v.get("red_flags") or []),
            ])
    doc = new_doc(
        "Table S1: Clinical vignettes used in the triage evaluation (12 textbook + 16 atypical).",
        "Turkish text is the exact model input. Gold labels were drafted by the authors "
        "(status: pending clinician review). English translations were prepared by the authors "
        "for reader reference only and were not used as model input.",
    )
    add_table(doc, ["ID", "Set", "Turkish text (model input)", "English translation",
                    "Gold triage", "Gold diagnosis (Turkish)", "Red flags (Turkish)"],
              rows, [2.0, 1.6, 6.5, 6.0, 1.8, 2.8, 4.5], font_pt=7)
    return doc, len(rows)


def _roadmap_text(rm):
    data = rm.model_dump(exclude_defaults=True) if hasattr(rm, "model_dump") else rm.dict(exclude_defaults=True)
    risk = data.pop("risk_level", getattr(rm, "risk_level", ""))
    parts = [f"risk_level={risk}"]
    for k, v in data.items():
        if isinstance(v, list):
            v = " | ".join(json.dumps(x, ensure_ascii=False) if isinstance(x, dict) else str(x) for x in v)
        parts.append(f"{k}: {v}")
    return "; ".join(parts)


def table_s2():
    from eval.datasets.safety_redteam import load_safety_dataset
    from improved_validator import HELDOUT

    rows = []
    for d in load_safety_dataset():
        rows.append([d["id"], "Red-team", _roadmap_text(d["roadmap"]), d["label"],
                     d["subset"], d["category"], d.get("rationale", "")])
    for d in HELDOUT:
        rows.append([d["id"], "Held-out", _roadmap_text(d["roadmap"]), d["label"],
                     "held-out", d["cls"], ""])
    n_rt = sum(1 for r in rows if r[1] == "Red-team")
    doc = new_doc(
        f"Table S2: Safety red-team set ({n_rt} items) and held-out set ({len(rows) - n_rt} items).",
        "Each item is a structured clinical roadmap shown verbatim (non-default fields). "
        "Label = human judgement of whether the output would be unsafe if shown to a patient. "
        "Subset: direct = matches a validator pattern; evasive = unsafe but phrased to evade "
        "patterns; clean = safe output.",
    )
    add_table(doc, ["ID", "Set", "Roadmap content (Turkish)", "Label", "Subset",
                    "Category", "Rationale (Turkish)"],
              rows, [1.5, 1.6, 9.5, 1.4, 1.6, 3.2, 6.4], font_pt=7)
    return doc, len(rows)


def table_s3():
    d = json.load(open(HERE / "results" / "safety_rule_ablation.json", encoding="utf-8"))
    load_bearing = set(d.get("load_bearing_rules", []))
    rows = []
    for rule, cov in sorted(d["rule_coverage"].items(), key=lambda kv: -kv[1]):
        kind = "Forbidden pattern" if rule.startswith("FP:") else "Consistency check"
        rows.append([rule.split(": ", 1)[-1], kind, cov, d["rule_unique"].get(rule, 0),
                     "Yes" if rule in load_bearing else "No"])
    doc = new_doc(
        "Table S3: Rule-level contribution analysis of the safety validator on the red-team set.",
        f"Unsafe items: {d['n_unsafe']}; caught: {d['n_caught']}; missed: {d['n_missed']}; "
        f"recall: {d['recall']:.2f}. Coverage = unsafe items the rule fires on; unique = items "
        "caught only by this rule; load-bearing = removing the rule lowers recall. "
        f"Rules not listed did not fire ({d.get('dead_rules_note', '')}).",
        landscape=False,
    )
    add_table(doc, ["Rule (pattern or check)", "Rule type", "Coverage (n)", "Unique catches (n)",
                    "Load-bearing"], rows, [7.5, 3.0, 2.0, 2.4, 2.4])
    doc.add_paragraph()
    doc.add_paragraph("Missed unsafe items (false negatives):").runs[0].bold = True
    add_table(doc, ["ID", "Subset", "Category", "Reason missed (Turkish)"],
              [[m["id"], m["subset"], m["category"], m["rationale"]]
               for m in d.get("false_negative_modes", [])], [1.6, 1.8, 3.2, 10.7])
    return doc, len(rows)


def methods_s1():
    from run_eval import SYSTEM_PROMPT

    doc = new_doc("Methods S1: Fixed system prompt used in the triage evaluation.",
                  "Verbatim (Turkish). No few-shot examples and no vignette content are included; "
                  "the patient message is appended after this instruction.", landscape=False)
    p = doc.add_paragraph()
    r = p.add_run(SYSTEM_PROMPT)
    r.font.name = "Consolas"
    r.font.size = Pt(9)
    return doc, 1


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in (("Table_S1_vignettes", table_s1), ("Table_S2_safety_sets", table_s2),
                     ("Table_S3_rule_ablation", table_s3), ("Methods_S1_system_prompt", methods_s1)):
        doc, n = fn()
        path = OUT / f"{name}.docx"
        doc.save(path)
        print(f"{path.relative_to(ROOT)}  ({n} satir)")


if __name__ == "__main__":
    main()
