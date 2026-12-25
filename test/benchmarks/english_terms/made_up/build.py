#!/usr/bin/env python3
"""Builds the made-up tenders: src/*.md -> files/*.pdf and *.docx, and one answer key for each group.

    python test/benchmarks/english_terms/made_up/build.py

Needs reportlab and python-docx, which are NOT dependencies of Civil Buddy; the built files are committed, so that scoring
and tests need nothing beyond pypdf. "===" in a source file starts a new page. The build stops when a text does not fit
its page, or when a piece of a key does not stand on a page the key names - a key with a typing error is no key.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
#: a1 is a Word file that stores its page breaks, b2 one that stores none; the others are PDF
WORD = {"a1_town_council_cleaning": True, "b2_condominium_repainting": False}


def pages_of(source: Path) -> list[list[tuple[str, object]]]:
    pages = []
    for part in source.read_text(encoding="utf-8").split("\n===\n"):
        blocks: list[tuple[str, object]] = []
        for line in part.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.startswith("|"):
                row = [cell.strip() for cell in line.strip("|").split("|")]
                if blocks and blocks[-1][0] == "table" and len(blocks[-1][1][0]) == len(row):
                    blocks[-1][1].append(row)
                else:
                    blocks.append(("table", [row]))
            elif line.startswith("#"):
                blocks.append(("h" + str(len(line) - len(line.lstrip("#"))), line.lstrip("# ")))
            else:
                blocks.append(("p", line))
        pages.append(blocks)
    return pages


def build_pdf(pages, target: Path) -> None:
    from pypdf import PdfReader
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=11, leading=14, spaceAfter=5)
    cell = ParagraphStyle("cell", fontName="Times-Roman", fontSize=10, leading=12)
    heads = {"h1": ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=15, leading=20, spaceAfter=8),
             "h2": ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=16, spaceBefore=6, spaceAfter=6)}
    safe = lambda text: str(text).replace("&", "&amp;").replace("<", "&lt;")  # noqa: E731
    story = []
    for number, blocks in enumerate(pages):
        if number:
            story.append(PageBreak())
        for kind, value in blocks:
            if kind == "table":
                widths = {2: (60, 110), 3: (55, 40, 75), 4: (15, 85, 35, 35)}.get(len(value[0]))
                grid = Table([[Paragraph(safe(c), cell) for c in row] for row in value], colWidths=[w * mm for w in widths] if widths else None)
                grid.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.5, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
                story += [grid, Spacer(1, 8)]
            else:
                story.append(Paragraph(safe(value), heads.get(kind, body)))

    def footer(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.drawCentredString(A4[0] / 2, 12 * mm, f"Page {doc.page} of {len(pages)}")

    SimpleDocTemplate(str(target), pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=20 * mm, bottomMargin=22 * mm,
                      title=target.stem, invariant=1).build(story, onFirstPage=footer, onLaterPages=footer)
    if len(PdfReader(str(target)).pages) != len(pages):
        raise SystemExit(f"{target.name}: a page of the source does not fit one page")


def build_docx(pages, target: Path, breaks: bool) -> None:
    import datetime

    import docx

    document = docx.Document()
    document.core_properties.created = document.core_properties.modified = datetime.datetime(2026, 1, 1)
    for number, blocks in enumerate(pages):
        if number and breaks:
            document.add_page_break()
        for kind, value in blocks:
            if kind == "table":
                table = document.add_table(rows=0, cols=len(value[0]))
                table.style = "Table Grid"
                for row in value:
                    for cell, text in zip(table.add_row().cells, row):
                        cell.text = text
            elif kind == "p":
                document.add_paragraph(value)
            else:
                document.add_heading(value, level=int(kind[1]))
    document.save(str(target))


def main() -> int:
    from score import piece_in

    out = HERE / "files"
    out.mkdir(exist_ok=True)
    groups: dict[str, list] = {"a": [], "b": [], "c": [], "d": [], "e": [], "f": []}
    for source in sorted((HERE / "src").glob("*.md")):
        name = source.stem
        pages = pages_of(source)
        target = out / (name + (".docx" if name in WORD else ".pdf"))
        if name in WORD:
            build_docx(pages, target, WORD[name])
        else:
            build_pdf(pages, target)
        terms = json.loads(source.with_name(name + ".key.json").read_text(encoding="utf-8"))
        plain = [re.sub(r"[|#]", " ", part) for part in source.read_text(encoding="utf-8").split("\n===\n")]
        for term, entry in terms.items():
            for value in entry.get("required", []) + entry.get("optional", []):
                for piece in value["has"]:
                    for page in value["pages"]:
                        if not piece_in(piece, plain[page - 1]):
                            raise SystemExit(f"{name}: {term}: {piece!r} does not stand on page {page}")
        groups[name[0]].append({"id": name.split("_")[0].upper(), "file": target.name, "made_up": True, "pages": len(pages),
                                "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "terms": terms})
    for group, files in groups.items():
        (HERE / f"key_{group}.json").write_text(json.dumps({"set": f"made-up {group.upper()}", "files": files}, ensure_ascii=False, indent=1) + "\n",
                                                encoding="utf-8", newline="\n")
        print(f"group {group}: {len(files)} files")
    listed = HERE.parent / "known_files.json"
    known = json.loads(listed.read_text(encoding="utf-8"))
    known["files"] = [f for f in known["files"] if not f.get("made_up")] + [
        {"id": f["id"], "made_up": True, "file": f["file"], "pages": f["pages"], "sha256": f["sha256"]} for files in groups.values() for f in files]
    listed.write_text(json.dumps(known, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
