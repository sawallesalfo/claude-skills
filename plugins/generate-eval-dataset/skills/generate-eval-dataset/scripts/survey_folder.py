#!/usr/bin/env python3
"""Survey a folder of source documents: inventory, layout patterns, and page images.

usage: survey_folder.py DATA_DIR OUT_DIR [--dpi 80] [--max-pages 30] [--no-render] [--no-office-render]

For every file it records what kind of layout it holds (prose, tables, diagrams or figures,
multi-column, scanned) and renders pages to PNG so you can LOOK at them with an image viewer.
Pages with tables or diagrams are rendered first, because those are where text extraction
loses the most and where layout-dependent questions come from.

Outputs in OUT_DIR:
  inventory.json   machine-readable result
  inventory.md     readable summary with the list of pages worth looking at
  pages/<file>/pNNN.png   rendered pages

Needs: pymupdf (fitz). Optional: python-docx, python-pptx, openpyxl, and LibreOffice
(`soffice`) to render .docx/.pptx pages. Missing optional pieces are reported, not fatal.
"""
import argparse
import csv
import json
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None

IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tif", ".tiff"}
OFFICE_EXT = {".docx", ".pptx"}
SHEET_EXT = {".xlsx", ".xlsm"}
TEXT_EXT = {".md", ".txt", ".html", ".htm"}


def safe_name(p: Path, root: Path) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", str(p.relative_to(root)))[:80]


def classify_page(page) -> dict:
    """Layout facts and a pattern tag for one PDF page."""
    text = page.get_text("text") or ""
    chars = len(text.strip())
    n_images = len(page.get_images(full=True))
    try:
        n_draw = len(page.get_drawings())
    except Exception:
        n_draw = 0
    try:
        n_tables = len(page.find_tables().tables)
    except Exception:
        n_tables = 0
    blocks = [b for b in page.get_text("blocks") if b[6] == 0 and len(b[4].strip()) > 20]
    width = page.rect.width
    left = sum(1 for b in blocks if b[0] < width * 0.4 and b[2] < width * 0.55)
    right = sum(1 for b in blocks if b[0] > width * 0.45)
    multi_col = left >= 3 and right >= 3
    sizes = []
    try:
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for sp in ln["spans"]:
                    if sp["text"].strip():
                        sizes.append((round(sp["size"], 1), sp["text"].strip()))
    except Exception:
        pass
    heads = []
    if sizes:
        body = statistics.median(s for s, _ in sizes)
        heads = [t[:70] for s, t in sizes if s >= body * 1.25 and len(t) > 3][:4]
    tags = []
    if chars < 40 and n_images:
        tags.append("scanned-or-image-only")
    if n_tables:
        tags.append("table")
    if n_draw > 150 or (n_images and chars < 500):
        tags.append("diagram-or-figure")
    if multi_col:
        tags.append("multi-column")
    if not tags:
        tags.append("prose" if chars >= 40 else "near-empty")
    return {"chars": chars, "images": n_images, "drawings": n_draw, "tables": n_tables,
            "headings": heads, "tags": tags}


def render_pdf(pdf: Path, out_dir: Path, dpi: int, max_pages: int, render: bool) -> dict:
    doc = fitz.open(pdf)
    pages = [dict(page=i + 1, **classify_page(doc[i])) for i in range(len(doc))]
    flagged = [p["page"] for p in pages if set(p["tags"]) & {"table", "diagram-or-figure", "scanned-or-image-only", "multi-column"}]
    chosen = list(dict.fromkeys(flagged[:max_pages] + list(range(1, len(pages) + 1))))[:max_pages]
    rendered = []
    if render:
        out_dir.mkdir(parents=True, exist_ok=True)
        for n in sorted(chosen):
            path = out_dir / f"p{n:03d}.png"
            doc[n - 1].get_pixmap(dpi=dpi).save(path)
            rendered.append(str(path))
    counts = {}
    for p in pages:
        for t in p["tags"]:
            counts[t] = counts.get(t, 0) + 1
    return {"pages": len(pages), "layout_counts": counts, "flagged_pages": flagged,
            "rendered": rendered, "page_details": pages}


def office_to_pdf(path: Path, tmp: Path):
    exe = shutil.which("soffice")
    if not exe:
        return None
    try:
        subprocess.run([exe, "--headless", "--convert-to", "pdf", "--outdir", str(tmp), str(path)],
                       check=True, capture_output=True, timeout=180)
    except Exception:
        return None
    out = tmp / (path.stem + ".pdf")
    return out if out.exists() else None


def inspect_docx(path: Path) -> dict:
    try:
        import docx
    except ImportError:
        return {"note": "python-docx not installed"}
    d = docx.Document(path)
    styles = {}
    for p in d.paragraphs:
        if p.style.name.lower().startswith("heading"):
            styles[p.style.name] = styles.get(p.style.name, 0) + 1
    return {"headings": styles, "tables": [f"{len(t.rows)}x{len(t.columns)}" for t in d.tables][:20],
            "inline_images": len(d.inline_shapes)}


def inspect_pptx(path: Path) -> dict:
    try:
        from pptx import Presentation
    except ImportError:
        return {"note": "python-pptx not installed"}
    prs = Presentation(path)
    slides = []
    for i, s in enumerate(prs.slides, 1):
        kinds = [sh.shape_type for sh in s.shapes]
        title = s.shapes.title.text[:60] if s.shapes.title is not None and s.shapes.title.has_text_frame else ""
        slides.append({"slide": i, "title": title, "shapes": len(kinds),
                       "pictures": sum(1 for sh in s.shapes if sh.shape_type == 13),
                       "tables": sum(1 for sh in s.shapes if getattr(sh, "has_table", False) and sh.has_table),
                       "charts": sum(1 for sh in s.shapes if getattr(sh, "has_chart", False) and sh.has_chart)})
    return {"slides": slides}


def inspect_xlsx(path: Path) -> dict:
    try:
        import openpyxl
    except ImportError:
        return {"note": "openpyxl not installed"}
    wb = openpyxl.load_workbook(path, data_only=True)
    sheets = []
    for ws in wb.worksheets:
        rows = list(ws.iter_rows(min_row=1, max_row=6, values_only=True))
        sample = [[("" if c is None else str(c))[:30] for c in r[:8]] for r in rows]
        merged = len(ws.merged_cells.ranges)
        header_filled = bool(rows) and sum(c is not None for c in rows[0]) >= max(2, (ws.max_column or 1) // 2)
        pattern = "flat table" if header_filled and merged == 0 else ("report-style layout (merged cells or sparse header)" if merged or not header_filled else "table")
        sheets.append({"sheet": ws.title, "state": ws.sheet_state, "rows": ws.max_row, "cols": ws.max_column,
                       "merged_ranges": merged, "pattern": pattern, "first_rows": sample})
    return {"sheets": sheets}


def inspect_csv(path: Path) -> dict:
    with open(path, newline="", encoding="utf-8", errors="replace") as f:
        rows = list(csv.reader(f, delimiter="\t" if path.suffix == ".tsv" else ","))
    return {"rows": len(rows), "header": rows[0][:12] if rows else [], "sample": rows[1:4]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--dpi", type=int, default=80)
    ap.add_argument("--max-pages", type=int, default=30, help="max rendered pages per file")
    ap.add_argument("--no-render", action="store_true")
    ap.add_argument("--no-office-render", action="store_true", help="skip LibreOffice conversion of docx/pptx")
    a = ap.parse_args()
    root, out = Path(a.data_dir).resolve(), Path(a.out_dir).resolve()
    if fitz is None:
        sys.exit("pymupdf is required: pip install pymupdf")
    out.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in root.rglob("*") if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts)
                   and not p.name.startswith("~$"))
    inventory = []
    tmp = Path(tempfile.mkdtemp(prefix="survey_"))
    for p in files:
        ext = p.suffix.lower()
        entry = {"file": str(p.relative_to(root)), "type": ext.lstrip("."), "bytes": p.stat().st_size}
        try:
            pages_dir = out / "pages" / safe_name(p, root)
            if ext == ".pdf":
                entry.update(render_pdf(p, pages_dir, a.dpi, a.max_pages, not a.no_render))
            elif ext in OFFICE_EXT:
                entry.update(inspect_docx(p) if ext == ".docx" else inspect_pptx(p))
                if not a.no_office_render and not a.no_render:
                    pdf = office_to_pdf(p, tmp)
                    if pdf:
                        r = render_pdf(pdf, pages_dir, a.dpi, a.max_pages, True)
                        entry.update({k: r[k] for k in ("pages", "layout_counts", "flagged_pages", "rendered", "page_details")})
                    else:
                        entry["render_note"] = "LibreOffice (soffice) not available or conversion failed"
            elif ext in SHEET_EXT:
                entry.update(inspect_xlsx(p))
            elif ext in (".csv", ".tsv"):
                entry.update(inspect_csv(p))
            elif ext in IMG_EXT:
                entry["note"] = "image file: view it directly"
            elif ext in TEXT_EXT:
                t = p.read_text(encoding="utf-8", errors="replace")
                entry.update({"chars": len(t), "markdown_headings": len(re.findall(r"^#{1,6} ", t, re.M))})
            else:
                entry["note"] = "unsupported type, listed only"
        except Exception as e:  # keep going: one bad file must not stop the survey
            entry["error"] = f"{type(e).__name__}: {e}"
        inventory.append(entry)
    shutil.rmtree(tmp, ignore_errors=True)
    (out / "inventory.json").write_text(json.dumps(inventory, indent=1, ensure_ascii=False), encoding="utf-8")

    md = [f"# Survey of {root.name}", "", f"{len(inventory)} files.", "",
          "| File | Type | Pages or sheets | Layout patterns |", "|---|---|---|---|"]
    look = []
    for e in inventory:
        patt = ", ".join(f"{k} x{v}" for k, v in e.get("layout_counts", {}).items())
        if "sheets" in e:
            patt = "; ".join(f"{s['sheet']}: {s['pattern']}" for s in e["sheets"])
        elif "header" in e:
            patt = f"flat table, {e['rows']} rows, columns: {', '.join(e['header'][:6])}"
        n = e.get("pages") or len(e.get("sheets", [])) or len(e.get("slides", [])) or ""
        md.append(f"| {e['file']} | {e['type']} | {n} | {patt or e.get('note') or e.get('error', '')} |")
        for img in e.get("rendered", []):
            pg = int(re.search(r"p(\d+)\.png", img).group(1))
            if pg in e.get("flagged_pages", []):
                look.append(img)
    md += ["", "## Pages worth looking at (tables, diagrams, multi-column, scans)", ""]
    md += [f"- {x}" for x in look] or ["- none flagged"]
    (out / "inventory.md").write_text("\n".join(md), encoding="utf-8")
    print(f"surveyed {len(inventory)} files; {len(look)} flagged pages rendered. See {out / 'inventory.md'}")


if __name__ == "__main__":
    main()
