#!/usr/bin/env python3
"""Write an evaluation question workbook (Summary + Evaluation Questions).

usage: build_xlsx.py questions.json out.xlsx [--template template.xlsx] [--title "Dataset title"]
                     [--extra key1,key2] [--jsonl out.jsonl]

questions.json: list of {"question", "answer", "difficulty" (EASY|MEDIUM|HARD), "source",
                         "group" (optional), plus any extra keys such as "expected_tools" or "key_facts"}
IDs are assigned in list order.
--extra  appends one column per listed key (lists are joined with "; ", booleans become yes/no).
--jsonl  also writes one JSON object per line (with the assigned id) for an eval harness.
--template reuses a template's styles: row 2 for the text columns, rows 2, 3, 4 for the
           EASY, MEDIUM and HARD difficulty cells.
"""
import argparse
import copy
import json
from collections import Counter
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

HEADERS = ["ID", "Question", "Expected Answer", "Difficulty", "Source"]
WIDTHS = {"A": 5, "B": 50, "C": 62, "D": 14, "E": 42}
EXTRA_WIDTH = 30
DIFF = {"EASY": ("C6EFCE", "006100"), "MEDIUM": ("FFEB9C", "9C6500"), "HARD": ("FFC7CE", "9C0006")}
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def fmt(v):
    if isinstance(v, bool):
        return "yes" if v else "no"
    if isinstance(v, (list, tuple)):
        return "; ".join(str(x) for x in v)
    return "" if v is None else v


def row_height(answer: str) -> float:
    return max(48, min(300, 15 * (len(answer) // 62 + 2)))


def style_header(cell):
    cell.font = Font(bold=True, color="FFFFFF")
    cell.fill = PatternFill("solid", fgColor="1F4E79")
    cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center")
    cell.border = BORDER


def fill_fresh(ws, items, extra):
    for c, h in enumerate(HEADERS + extra, 1):
        style_header(ws.cell(row=1, column=c, value=h))
    for i, it in enumerate(items, 1):
        values = [i, it["question"], it["answer"], it["difficulty"], it["source"]] + [fmt(it.get(k)) for k in extra]
        for c, v in enumerate(values, 1):
            cell = ws.cell(row=i + 1, column=c, value=v)
            cell.border = BORDER
            cell.alignment = Alignment(wrap_text=True, vertical="top", horizontal="center" if c in (1, 4) else None)
            if c == 4:
                bg, fg = DIFF[it["difficulty"]]
                cell.fill = PatternFill("solid", fgColor=bg)
                cell.font = Font(bold=True, color=fg)
        ws.row_dimensions[i + 1].height = row_height(it["answer"])
    for col, w in WIDTHS.items():
        ws.column_dimensions[col].width = w
    for c in range(len(HEADERS) + 1, len(HEADERS) + len(extra) + 1):
        ws.column_dimensions[get_column_letter(c)].width = EXTRA_WIDTH
    ws.freeze_panes = "A2"


def fill_template(ws, items, extra):
    text_styles = {c: copy.copy(ws[f"{c}2"]._style) for c in "ABCDE"}
    head_style = copy.copy(ws["E1"]._style)
    diff_styles = {k: copy.copy(ws[f"D{r}"]._style) for k, r in (("EASY", 2), ("MEDIUM", 3), ("HARD", 4))}
    for r in range(2, ws.max_row + 1):
        for c in range(1, 6):
            ws.cell(row=r, column=c).value = None
    for j, k in enumerate(extra):
        col = 6 + j
        h = ws.cell(row=1, column=col, value=k)
        h._style = copy.copy(head_style)
        ws.column_dimensions[get_column_letter(col)].width = EXTRA_WIDTH
    for i, it in enumerate(items, 1):
        for c, v in zip("ABCDE", (i, it["question"], it["answer"], it["difficulty"], it["source"])):
            cell = ws[f"{c}{i + 1}"]
            cell.value = v
            cell._style = copy.copy(diff_styles[it["difficulty"]] if c == "D" else text_styles[c])
        for j, k in enumerate(extra):
            cell = ws.cell(row=i + 1, column=6 + j, value=fmt(it.get(k)))
            cell._style = copy.copy(text_styles["E"])
        ws.row_dimensions[i + 1].height = row_height(it["answer"])


def fill_summary(ws, items, title, from_template):
    by_diff = Counter(it["difficulty"] for it in items)
    by_group = Counter(it.get("group") or "all" for it in items)
    if not from_template:
        ws["A2"] = title
        ws["A2"].font = Font(size=18, bold=True, color="1F4E79")
        ws["A4"] = "DATASET OVERVIEW"
        ws["A4"].font = Font(size=12, bold=True, color="1F4E79")
        ws.column_dimensions["A"].width = 70
        ws.column_dimensions["B"].width = 12
    else:
        ws["A2"] = title
        for rng in list(ws.merged_cells.ranges):  # merged note rows below the title would block writes
            if rng.min_row >= 6:
                ws.unmerge_cells(str(rng))
        for r in range(6, 40):  # clear old overview lines but keep the title block
            ws[f"A{r}"].value = None
            ws[f"B{r}"].value = None
    ws["A6"] = "By difficulty:"
    ws["A6"].font = Font(bold=True)
    row = 7
    for label, key in (("  Easy (single fact, direct extraction)", "EASY"),
                       ("  Medium (paragraph comprehension, link 2-3 concepts)", "MEDIUM"),
                       ("  Hard (multi-section synthesis, comparison, reasoning)", "HARD")):
        ws[f"A{row}"], ws[f"B{row}"] = label, by_diff[key]
        ws[f"B{row}"].alignment = Alignment(horizontal="center")
        row += 1
    row += 1
    ws[f"A{row}"] = "By group:"
    ws[f"A{row}"].font = Font(bold=True)
    row += 1
    for g, n in by_group.items():
        ws[f"A{row}"], ws[f"B{row}"] = f"  {g}", n
        ws[f"B{row}"].alignment = Alignment(horizontal="center")
        row += 1
    ws[f"A{row + 1}"] = f"Total: {len(items)} questions. Answers are written to be read by people."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("questions")
    ap.add_argument("out")
    ap.add_argument("--template")
    ap.add_argument("--title", default="Evaluation Dataset")
    ap.add_argument("--extra", default="", help="comma-separated extra keys to add as columns")
    ap.add_argument("--jsonl", help="also write a JSON Lines file")
    a = ap.parse_args()
    items = json.loads(Path(a.questions).read_text(encoding="utf-8"))
    extra = [k.strip() for k in a.extra.split(",") if k.strip()]
    for it in items:
        if it["difficulty"] not in DIFF:
            raise SystemExit(f"bad difficulty {it['difficulty']!r}; use EASY, MEDIUM or HARD")
    if a.template:
        wb = openpyxl.load_workbook(a.template)
        fill_template(wb["Evaluation Questions"], items, extra)
        wb["Evaluation Questions"].auto_filter.ref = f"A1:{get_column_letter(5 + len(extra))}{len(items) + 1}"
        fill_summary(wb["Summary"], items, a.title, True)
    else:
        wb = openpyxl.Workbook()
        wb.active.title = "Summary"
        fill_summary(wb["Summary"], items, a.title, False)
        ws = wb.create_sheet("Evaluation Questions")
        fill_fresh(ws, items, extra)
        ws.auto_filter.ref = f"A1:{get_column_letter(5 + len(extra))}{len(items) + 1}"
    wb.save(a.out)
    print(f"wrote {a.out} ({len(items)} questions)")
    if a.jsonl:
        with open(a.jsonl, "w", encoding="utf-8") as f:
            for i, it in enumerate(items, 1):
                f.write(json.dumps({"id": i, **it}, ensure_ascii=False) + "\n")
        print(f"wrote {a.jsonl}")


if __name__ == "__main__":
    main()
