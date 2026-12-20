"""Build a formatted Word thesis draft from the markdown content.

This is a convenience converter for the final deliverables. It does not overwrite
the university template. Run from the repository root:

    python presentation/build_thesis_docx.py
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parent
MD_PATH = ROOT / "YOG_BTech_Thesis_Draft.md"
OUT_PATH = ROOT / "YOG_BTech_Thesis_Draft.docx"


def set_cell_shading(cell, fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    tc_pr.append(shd)


def set_paragraph_shading(paragraph, fill: str) -> None:
    p_pr = paragraph._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), fill)
    p_pr.append(shd)


def add_page_number_footer(section) -> None:
    footer = section.footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run()
    fld_char1 = OxmlElement("w:fldChar")
    fld_char1.set(qn("w:fldCharType"), "begin")
    instr_text = OxmlElement("w:instrText")
    instr_text.set(qn("xml:space"), "preserve")
    instr_text.text = "PAGE"
    fld_char2 = OxmlElement("w:fldChar")
    fld_char2.set(qn("w:fldCharType"), "end")
    run._r.append(fld_char1)
    run._r.append(instr_text)
    run._r.append(fld_char2)
    run.font.name = "Calibri"
    run.font.size = Pt(10)


INLINE_RE = re.compile(
    r"(\*\*.*?\*\*|\*[^*\n]+\*|`[^`\n]+`|\[\[PLACEHOLDER:.*?\]\])"
)


def add_inline_runs(paragraph, text: str) -> None:
    """Render simple markdown inline syntax, highlighting placeholders."""
    pos = 0
    for match in INLINE_RE.finditer(text):
        if match.start() > pos:
            run = paragraph.add_run(text[pos : match.start()])
            run.font.name = "Calibri"
            run.font.size = Pt(12)
        token = match.group(0)
        if token.startswith("**") and token.endswith("**"):
            run = paragraph.add_run(token[2:-2])
            run.bold = True
            run.font.name = "Calibri"
            run.font.size = Pt(12)
        elif token.startswith("`") and token.endswith("`"):
            run = paragraph.add_run(token[1:-1])
            run.font.name = "Consolas"
            run.font.size = Pt(10.5)
            if "[[PLACEHOLDER" in token:
                run.font.highlight_color = 7
        elif token.startswith("[["):
            run = paragraph.add_run(token)
            run.font.name = "Calibri"
            run.font.size = Pt(12)
            run.font.highlight_color = 7  # yellow
        else:
            run = paragraph.add_run(token[1:-1])
            run.italic = True
            run.font.name = "Calibri"
            run.font.size = Pt(12)
        pos = match.end()
    if pos < len(text):
        run = paragraph.add_run(text[pos:])
        run.font.name = "Calibri"
        run.font.size = Pt(12)


def parse_table(lines: list[str], doc: Document) -> None:
    rows = []
    for line in lines:
        stripped = line.strip().strip("|")
        cells = [c.strip() for c in stripped.split("|")]
        rows.append(cells)
    if len(rows) < 2:
        return
    # remove separator row (---)
    data_rows = [rows[0]] + [
        r for r in rows[1:] if not all(re.fullmatch(r":?-{2,}:?", c or "") for c in r)
    ]
    if not data_rows:
        return
    ncols = max(len(r) for r in data_rows)
    table = doc.add_table(rows=len(data_rows), cols=ncols)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = True
    for ri, row in enumerate(data_rows):
        for ci in range(ncols):
            cell = table.cell(ri, ci)
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.line_spacing = 1.0
            value = row[ci] if ci < len(row) else ""
            # render inline bold/placeholders without large body font
            pos = 0
            for match in INLINE_RE.finditer(value):
                if match.start() > pos:
                    run = p.add_run(value[pos : match.start()])
                    run.font.name = "Calibri"
                    run.font.size = Pt(9.5)
                token = match.group(0)
                if token.startswith("**") and token.endswith("**"):
                    run = p.add_run(token[2:-2])
                    run.bold = True
                    run.font.name = "Calibri"
                    run.font.size = Pt(9.5)
                elif token.startswith("`") and token.endswith("`"):
                    run = p.add_run(token[1:-1])
                    run.font.name = "Consolas"
                    run.font.size = Pt(9)
                    if "[[PLACEHOLDER" in token:
                        run.font.highlight_color = 7
                elif token.startswith("[["):
                    run = p.add_run(token)
                    run.font.name = "Calibri"
                    run.font.size = Pt(9.5)
                    run.font.highlight_color = 7
                else:
                    run = p.add_run(token[1:-1])
                    run.italic = True
                    run.font.name = "Calibri"
                    run.font.size = Pt(9.5)
                pos = match.end()
            if pos < len(value):
                run = p.add_run(value[pos:])
                run.font.name = "Calibri"
                run.font.size = Pt(9.5)
            if ri == 0:
                for run in p.runs:
                    run.bold = True
                set_cell_shading(cell, "D9E2F3")
    doc.add_paragraph()


def add_code_block(lines: list[str], doc: Document) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.25)
    p.paragraph_format.right_indent = Inches(0.25)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.0
    set_paragraph_shading(p, "F2F2F2")
    for i, line in enumerate(lines):
        run = p.add_run(line)
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        if i < len(lines) - 1:
            run.add_break()


def add_title_page(doc: Document) -> None:
    for _ in range(3):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("YOG")
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(28)
    r.font.color.rgb = RGBColor(0x0B, 0x1F, 0x3A)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("A Deterministic Policy Decision Engine for Secure AI-Agent Tool Use")
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(20)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("\nB.Tech Project Work\nin\nDepartment of Computer Science and Engineering")
    r.font.name = "Calibri"
    r.font.size = Pt(14)

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run("Submitted By")
    r.bold = True
    r.font.name = "Calibri"
    r.font.size = Pt(13)

    table = doc.add_table(rows=5, cols=3)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Sl. No.", "Name", "Reg. No."]
    for ci, h in enumerate(headers):
        cell = table.cell(0, ci)
        cell.text = h
        for run in cell.paragraphs[0].runs:
            run.bold = True
            run.font.size = Pt(11)
    for ri in range(1, 5):
        table.cell(ri, 0).text = str(ri)
        table.cell(ri, 1).text = "[[PLACEHOLDER: Student name]]"
        table.cell(ri, 2).text = "[[PLACEHOLDER: Reg. No.]]"
        for ci in range(3):
            for run in table.cell(ri, ci).paragraphs[0].runs:
                run.font.size = Pt(10.5)
                if "[[" in run.text:
                    run.font.highlight_color = 7

    doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        "Supervisor: [[PLACEHOLDER: Supervisor 1]]\n"
        "[[PLACEHOLDER: Supervisor 2, if applicable]]\n\n"
        "December 2026\n\n"
        "Faculty of Engineering and Technology\n"
        "M. S. Ramaiah University of Applied Sciences\n"
        "Bengaluru – 560 054"
    )
    r.font.name = "Calibri"
    r.font.size = Pt(12)
    r.font.highlight_color = 7 if "[[" in r.text else None
    doc.add_page_break()


def main() -> None:
    text = MD_PATH.read_text(encoding="utf-8")
    # Skip the markdown title block and use the custom title page instead.
    marker = "## Declaration"
    idx = text.find(marker)
    if idx == -1:
        raise SystemExit("Could not find '## Declaration' in the markdown.")
    body = text[idx:]

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.9)
    section.bottom_margin = Inches(0.9)
    section.left_margin = Inches(1.1)
    section.right_margin = Inches(0.9)
    add_page_number_footer(section)

    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(12)
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, bold, color in [
        ("Heading 1", 16, True, RGBColor(0x0B, 0x1F, 0x3A)),
        ("Heading 2", 12, True, RGBColor(0x0B, 0x1F, 0x3A)),
        ("Heading 3", 12, True, RGBColor(0x0B, 0x1F, 0x3A)),
    ]:
        st = styles[name]
        st.font.name = "Calibri"
        st.font.size = Pt(size)
        st.font.bold = bold
        st.font.color.rgb = color
        st.paragraph_format.space_before = Pt(12)
        st.paragraph_format.space_after = Pt(6)

    add_title_page(doc)

    lines = body.splitlines()
    i = 0
    in_code = False
    code_lines: list[str] = []
    table_lines: list[str] = []
    first_h2 = True

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if in_code:
            if stripped.startswith("```"):
                in_code = False
                add_code_block(code_lines, doc)
                code_lines = []
            else:
                code_lines.append(line)
            i += 1
            continue

        if stripped.startswith("```"):
            in_code = True
            code_lines = []
            i += 1
            continue

        if stripped.startswith("|"):
            table_lines = [line]
            i += 1
            while i < len(lines) and lines[i].strip().startswith("|"):
                table_lines.append(lines[i])
                i += 1
            parse_table(table_lines, doc)
            continue

        if not stripped or stripped == "---":
            i += 1
            continue

        if stripped.startswith("### "):
            doc.add_heading(stripped[4:].strip(), level=3)
            i += 1
            continue
        if stripped.startswith("## "):
            if not first_h2:
                doc.add_page_break()
            first_h2 = False
            doc.add_heading(stripped[3:].strip(), level=2)
            i += 1
            continue
        if stripped.startswith("# "):
            if not first_h2:
                doc.add_page_break()
            first_h2 = False
            doc.add_heading(stripped[2:].strip(), level=1)
            i += 1
            continue

        if stripped.startswith("> "):
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.25)
            p.paragraph_format.right_indent = Inches(0.25)
            set_paragraph_shading(p, "FFF4CE")
            add_inline_runs(p, stripped[2:].strip())
            for run in p.runs:
                run.italic = True
            i += 1
            continue

        if stripped.startswith("- "):
            p = doc.add_paragraph(style="List Bullet")
            add_inline_runs(p, stripped[2:].strip())
            i += 1
            continue

        m = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if m:
            p = doc.add_paragraph(style="List Number")
            add_inline_runs(p, m.group(2))
            i += 1
            continue

        # Normal paragraph: collect continuation lines until blank/special.
        para_lines = [stripped]
        i += 1
        while i < len(lines):
            nxt = lines[i].strip()
            if (
                not nxt
                or nxt.startswith(("#", "|", "```", "- ", "> "))
                or re.match(r"^\d+\.\s+", nxt)
                or nxt == "---"
            ):
                break
            para_lines.append(nxt)
            i += 1
        p = doc.add_paragraph()
        add_inline_runs(p, " ".join(para_lines))

    # Ensure body text is not left in a code block state.
    if in_code and code_lines:
        add_code_block(code_lines, doc)

    doc.save(OUT_PATH)
    print(f"Wrote {OUT_PATH} ({OUT_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
