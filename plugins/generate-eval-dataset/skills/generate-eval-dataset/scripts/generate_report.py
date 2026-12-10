#!/usr/bin/env python3
"""Write a Word evaluation report from scored test results of a bot.

usage: generate_report.py results.json report.docx

results.json
{
  "meta": {
    "title": "Evaluation report: Support Bot",          # required
    "subtitle": "June 2026",
    "purpose": "text, or a list of paragraphs",           # section 1
    "scope": "optional scope note",
    "strengths": ["..."], "key_limitation": "...", "main_risk": "...",
    "deployment_implication": "...",                      # section 2 bullets (all optional)
    "dimensions": ["Knowledge accuracy", "..."],          # order of the scorecard (optional)
    "observations": {"Knowledge accuracy": "short key observation"},
    "findings": {"Knowledge accuracy": ["paragraph", "paragraph"]},
    "blockers": [{"issue": "...", "observed": "...", "action": "..."}],
    "recommendations": ["..."]
  },
  "results": [
    {"id": 1, "question": "...", "expected": "...", "bot_answer": "...", "difficulty": "EASY",
     "group": "RAG", "dimension": "Knowledge accuracy", "score": 3, "blocker": false, "note": "..."}
  ]
}

Scale: 3 = Pass, 2 = Partial, 1 = Fail. The script computes the scorecard, the composite and the
overall rating from the scores; the narrative (strengths, findings, blockers, recommendations) must be
written by the person or agent who read the evidence. A dimension is flagged Blocker if any of its
results has "blocker": true. Overall rating: "Ready" needs a composite of 2.5 or more and no blocker;
"Partial readiness" from 1.75; otherwise "Not ready".
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor

LABEL = {3: "3 - Pass", 2: "2 - Partial", 1: "1 - Fail"}
BLUE = "1F4E79"


def score_label(scores):
    """Label for a list of scores, with '(mixed)' when two adjacent values are both common."""
    if not scores:
        return "n/a"
    avg = sum(scores) / len(scores)
    c = Counter(scores)
    n = len(scores)
    for lo, hi in ((2, 3), (1, 2)):
        if c[lo] / n >= 0.3 and c[hi] / n >= 0.3 and c[lo] + c[hi] == n and abs(avg - (lo + hi) / 2) <= 0.2:
            return f"{lo}-{hi} (mixed)"
    return LABEL[min(3, max(1, int(avg + 0.5)))]


def shade(cell, color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def add_table(doc, header, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    for i, h in enumerate(header):
        c = t.rows[0].cells[i]
        c.text = ""
        run = c.paragraphs[0].add_run(h)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(c, BLUE)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = str(v)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for run in p.runs:
                    run.font.size = Pt(9.5)
    if widths:
        t.autofit = False  # otherwise Word and LibreOffice ignore the widths
        for i, w in enumerate(widths):
            t.columns[i].width = Pt(w)
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Pt(w)
    doc.add_paragraph()
    return t


def short(s, n=170):
    s = " ".join(str(s or "").split())
    return s if len(s) <= n else s[: n - 1] + "..."


def paras(doc, value):
    for p in ([value] if isinstance(value, str) else value or []):
        doc.add_paragraph(p)


def main(src, out):
    data = json.loads(Path(src).read_text(encoding="utf-8"))
    meta, results = data["meta"], data["results"]
    by_dim = defaultdict(list)
    for r in results:
        by_dim[r["dimension"]].append(r)
    dims = [d for d in meta.get("dimensions", []) if d in by_dim] + [d for d in by_dim if d not in meta.get("dimensions", [])]
    dim_scores = {d: [r["score"] for r in by_dim[d]] for d in dims}
    dim_blocker = {d: any(r.get("blocker") for r in by_dim[d]) for d in dims}
    all_scores = [r["score"] for r in results]
    composite = sum(all_scores) / len(all_scores) if all_scores else 0
    any_blocker = any(dim_blocker.values()) or bool(meta.get("blockers"))
    rating = "Ready" if composite >= 2.5 and not any_blocker else ("Partial readiness" if composite >= 1.75 else "Not ready")
    tally = Counter(all_scores)

    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(10.5)
    title = doc.add_paragraph()
    run = title.add_run(meta["title"])
    run.bold = True
    run.font.size = Pt(20)
    run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
    if meta.get("subtitle"):
        doc.add_paragraph(meta["subtitle"])

    doc.add_heading("1. Purpose and scope", level=1)
    paras(doc, meta.get("purpose"))
    n_q = len(results)
    doc.add_paragraph(f"{n_q} test questions were run. " + (meta.get("scope") or ""))

    doc.add_heading("2. Overall assessment", level=1)
    p = doc.add_paragraph()
    p.add_run("Overall rating: ").bold = True
    p.add_run(f"{rating}. ")
    p.add_run(f"Composite score {composite:.2f} out of 3; {tally[3]} pass, {tally[2]} partial, {tally[1]} fail "
              f"out of {n_q} questions" + (f"; blockers present." if any_blocker else "; no blocker flagged."))
    for label, key in (("Key limitation", "key_limitation"), ("Main risk", "main_risk"), ("Deployment implication", "deployment_implication")):
        if meta.get(key):
            q = doc.add_paragraph(style="List Bullet")
            q.add_run(f"{label}: ").bold = True
            q.add_run(meta[key])
    for s in meta.get("strengths", []):
        q = doc.add_paragraph(style="List Bullet")
        q.add_run("Strength: ").bold = True
        q.add_run(s)

    doc.add_heading("3. Summary scorecard", level=1)
    obs = meta.get("observations", {})
    add_table(doc, ["Dimension", "Score", "Blocker", "Key observation"],
              [[d, score_label(dim_scores[d]), "Yes" if dim_blocker[d] else "No", obs.get(d, "")] for d in dims],
              widths=[110, 80, 50, 230])
    by_diff = defaultdict(list)
    by_group = defaultdict(list)
    for r in results:
        by_diff[r.get("difficulty", "n/a")].append(r["score"])
        by_group[r.get("group", "all")].append(r["score"])
    rows = [[f"Difficulty {k}", len(v), f"{sum(v) / len(v):.2f}", sum(1 for s in v if s == 3)] for k, v in sorted(by_diff.items())]
    rows += [[f"Group {k}", len(v), f"{sum(v) / len(v):.2f}", sum(1 for s in v if s == 3)] for k, v in sorted(by_group.items())]
    add_table(doc, ["Slice", "Questions", "Average score", "Pass"], rows, widths=[160, 70, 90, 60])

    doc.add_heading("4. Findings by dimension", level=1)
    for i, d in enumerate(dims, 1):
        doc.add_heading(f"4.{i} {d} | Score: {score_label(dim_scores[d])}" + ("  | Blocker" if dim_blocker[d] else ""), level=2)
        paras(doc, meta.get("findings", {}).get(d))
        weak = sorted((r for r in by_dim[d] if r["score"] < 3), key=lambda r: (r["score"], r["id"]))[:8]
        if weak:
            add_table(doc, ["#", "Question", "Expected", "Observed", "Score"],
                      [[r["id"], short(r["question"], 110), short(r["expected"]), short(r.get("note") or r.get("bot_answer")), r["score"]] for r in weak],
                      widths=[24, 120, 140, 140, 36])
        else:
            doc.add_paragraph("All questions in this dimension passed.")

    doc.add_heading("5. Blocker issues", level=1)
    if meta.get("blockers"):
        add_table(doc, ["Issue", "What was observed", "Required action"],
                  [[b["issue"], b["observed"], b["action"]] for b in meta["blockers"]], widths=[110, 180, 170])
    else:
        doc.add_paragraph("No blocker issue was identified.")

    doc.add_heading("6. Recommended improvements", level=1)
    for rec in meta.get("recommendations", []):
        doc.add_paragraph(rec, style="List Number")

    doc.add_heading("Appendix: results by question", level=1)
    add_table(doc, ["#", "Difficulty", "Dimension", "Question", "Score"],
              [[r["id"], r.get("difficulty", ""), r["dimension"], short(r["question"], 120), r["score"]] for r in sorted(results, key=lambda r: r["id"])],
              widths=[24, 60, 100, 230, 36])
    doc.save(out)
    print(f"wrote {out}: rating {rating}, composite {composite:.2f}, {n_q} questions, {len(dims)} dimensions")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(2)
    main(sys.argv[1], sys.argv[2])
