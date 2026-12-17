"""Small helpers on top of python-docx, shared by the proposal and the report.

Inline markup understood by para(), bullets() and table cells:
    **bold**   *italic*   `code`   [[placeholder]] (yellow highlight)
"""
from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT = "Calibri"
CODE_FONT = "Consolas"
NAVY = RGBColor(0x1B, 0x2A, 0x41)
GREY = RGBColor(0x55, 0x5F, 0x6B)
BLUE = RGBColor(0x25, 0x7D, 0xE0)
HEAD_FILL = "E8EEF5"
CODE_FILL = "F3F5F8"
TEXT_WIDTH_CM = 15.92            # A4 with 2.54 cm margins

_TOKEN = re.compile(r"(\*\*.+?\*\*|`.+?`|\[\[.+?\]\]|\*.+?\*)")


def _set_font(run, name: str) -> None:
    run.font.name = name
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        fonts.set(qn(attr), name)


def add_inline(paragraph, text: str, size: float | None = None, colour=None, bold=None):
    """Add text with the inline markup described in the module docstring."""
    for part in _TOKEN.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = paragraph.add_run(part[2:-2])
            run.bold = True
        elif part.startswith("`") and part.endswith("`"):
            run = paragraph.add_run(part[1:-1])
            _set_font(run, CODE_FONT)
            run.font.size = Pt((size or 11) - 1)
        elif part.startswith("[[") and part.endswith("]]"):
            run = paragraph.add_run(part[2:-2])
            run.font.highlight_color = WD_COLOR_INDEX.YELLOW
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            run = paragraph.add_run(part[1:-1])
            run.italic = True
        else:
            run = paragraph.add_run(part)
        if size and not (part.startswith("`") and part.endswith("`")):
            run.font.size = Pt(size)
        if colour is not None:
            run.font.color.rgb = colour
        if bold is not None and not run.bold:
            run.bold = bold
    return paragraph


def _shade(element_pr, fill: str) -> None:
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element_pr.append(shd)


def new_document(title: str, author: str) -> Document:
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(2.54)
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    doc.core_properties.title = title
    doc.core_properties.author = author

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.08

    for name, size, before, after in (("Heading 1", 15, 14, 5), ("Heading 2", 12, 9, 3)):
        st = doc.styles[name]
        st.font.name = BODY_FONT
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = NAVY
        st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)
        st.element.rPr.rFonts.set(qn("w:asciiTheme"), BODY_FONT)
        st.element.rPr.rFonts.set(qn("w:hAnsiTheme"), BODY_FONT)
        for attr in ("w:asciiTheme", "w:hAnsiTheme"):
            del st.element.rPr.rFonts.attrib[qn(attr)]
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(after)
        st.paragraph_format.keep_with_next = True

    for name in ("List Bullet", "List Number"):
        st = doc.styles[name]
        st.paragraph_format.space_after = Pt(2)
    return doc


def page_numbers(doc: Document, text: str = "") -> None:
    """Centred footer: optional text, then the page number.
    The first page (the cover) has no footer."""
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    p = sec.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run((text + "  |  Page ") if text else "Page ")
    run.font.size = Pt(9)
    run.font.color.rgb = GREY
    for kind, instr in (("begin", None), (None, "PAGE"), ("end", None)):
        r = p.add_run()
        r.font.size = Pt(9)
        r.font.color.rgb = GREY
        if kind:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        else:
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = instr
        r._element.append(el)


def page_header(doc: Document, logo: Path, left: str, right: str = "",
                logo_cm: float = 0.95) -> None:
    """Header: the logo and `left` on the left, `right` on the right, a thin line below.
    It sits inside the top margin, so the text of the pages does not move.
    The first page (the cover) has no header."""
    sec = doc.sections[0]
    sec.different_first_page_header_footer = True
    sec.header_distance = Cm(0.8)
    header = sec.header
    last = header.paragraphs[0]                 # a header has to end with a paragraph
    widths = [logo_cm + 0.3, 9.4, TEXT_WIDTH_CM - logo_cm - 0.3 - 9.4]
    t = header.add_table(1, 3, Cm(TEXT_WIDTH_CM))
    last._p.addprevious(t._tbl)
    t.autofit = False
    margins = OxmlElement("w:tblCellMar")
    for edge in ("left", "right"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:w"), "0")
        el.set(qn("w:type"), "dxa")
        margins.append(el)
    t._tbl.tblPr.append(margins)
    cells = t.rows[0].cells
    for k, (cell, w) in enumerate(zip(cells, widths)):
        t.columns[k].width = Cm(w)
        cell.width = Cm(w)
        borders = OxmlElement("w:tcBorders")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "0")
        bottom.set(qn("w:color"), "257DE0")
        borders.append(bottom)
        cell._tc.get_or_add_tcPr().append(borders)
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(3)
        p.paragraph_format.line_spacing = 1.0
    cells[0].paragraphs[0].add_run().add_picture(str(logo), width=Cm(logo_cm))
    add_inline(cells[1].paragraphs[0], left, size=10, colour=NAVY, bold=True)
    cells[2].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.RIGHT
    add_inline(cells[2].paragraphs[0], right, size=9, colour=GREY)
    last.paragraph_format.space_after = Pt(0)
    last.paragraph_format.line_spacing = Pt(2)


def h1(doc, text):
    return doc.add_heading(text, level=1)


def h2(doc, text):
    return doc.add_heading(text, level=2)


def para(doc, text, align=None, after=None, size=None, colour=None, keep=False):
    p = doc.add_paragraph()
    add_inline(p, text, size=size, colour=colour)
    if align == "center":
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "justify":
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if keep:
        p.paragraph_format.keep_with_next = True
    return p


def bullets(doc, items, numbered=False):
    for item in items:
        p = doc.add_paragraph(style="List Number" if numbered else "List Bullet")
        add_inline(p, item)
    doc.paragraphs[-1].paragraph_format.space_after = Pt(6)


def code(doc, text: str, size: float = 8.8):
    """A shaded block of monospaced text kept together on one page."""
    p = doc.add_paragraph()
    _shade(p._p.get_or_add_pPr(), CODE_FILL)
    p.paragraph_format.left_indent = Cm(0.25)
    p.paragraph_format.right_indent = Cm(0.25)
    p.paragraph_format.space_before = Pt(3)
    p.paragraph_format.space_after = Pt(8)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.keep_together = True
    lines = text.strip("\n").split("\n")
    for k, line in enumerate(lines):
        run = p.add_run(line)
        _set_font(run, CODE_FONT)
        run.font.size = Pt(size)
        if k < len(lines) - 1:
            run.add_break(WD_BREAK.LINE)
    return p


def table(doc, header, rows, widths_cm, size: float = 9.5, mono_cols=(), align_right=(),
          keep_together: bool = False):
    """A bordered table with a shaded header row.  Widths are in centimetres."""
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:color"), "BFC7D1")
        borders.append(el)
    t._tbl.tblPr.append(borders)

    def fill(cell, text, head=False, mono=False, right=False):
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(1.5)
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.line_spacing = 1.0
        if right:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        if mono and not head:
            run = p.add_run(str(text))
            _set_font(run, CODE_FONT)
            run.font.size = Pt(size - 0.8)
        else:
            add_inline(p, str(text), size=size, bold=True if head else None)
        if head:
            _shade(cell._tc.get_or_add_tcPr(), HEAD_FILL)

    for k, text in enumerate(header):
        fill(t.rows[0].cells[k], text, head=True, right=k in align_right)
    # repeat the header row if the table breaks across pages
    tr_pr = t.rows[0]._tr.get_or_add_trPr()
    rep = OxmlElement("w:tblHeader")
    rep.set(qn("w:val"), "true")
    tr_pr.append(rep)
    for row in rows:
        cells = t.add_row().cells
        for k, text in enumerate(row):
            fill(cells[k], text, mono=k in mono_cols, right=k in align_right)
    for row in t.rows:
        cant = OxmlElement("w:cantSplit")
        row._tr.get_or_add_trPr().append(cant)
        for k, w in enumerate(widths_cm):
            row.cells[k].width = Cm(w)
    if keep_together:                       # every row stays with the one below it
        for row in t.rows[:-1]:
            for cell in row.cells:
                for par in cell.paragraphs:
                    par.paragraph_format.keep_with_next = True
    after = doc.add_paragraph()
    after.paragraph_format.space_after = Pt(2)
    after.paragraph_format.line_spacing = 0.6
    return t


def figure(doc, path: Path, caption: str, width_cm: float = TEXT_WIDTH_CM):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(path), width=Cm(width_cm))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_after = Pt(9)
    add_inline(c, caption, size=9.5, colour=GREY)
    return c


def table_caption(doc, text):
    c = doc.add_paragraph()
    c.paragraph_format.space_after = Pt(3)
    c.paragraph_format.keep_with_next = True
    add_inline(c, text, size=9.5, colour=GREY)
    return c


def page_break(doc):
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


def rule(doc, colour: str = "257DE0", size: int = 12):
    """A horizontal line drawn as a paragraph border."""
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(6)
    pbdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), str(size))
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), colour)
    pbdr.append(bottom)
    p._p.get_or_add_pPr().append(pbdr)
    return p


def cover(doc, kicker, title, subtitle, topic_line, members, facts, date_text,
          logo=None, logo_cm: float = 3.4):
    """Cover page.  members = [(name, registration)], facts = [(label, value)].
    logo = path of an image shown centred at the top (optional)."""
    if logo:
        doc.add_paragraph()
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_after = Pt(20)
        p.add_run().add_picture(str(logo), width=Cm(logo_cm))
    else:
        for _ in range(3):
            doc.add_paragraph()
    para(doc, kicker, size=11, colour=GREY, after=2)
    rule(doc)
    p = para(doc, title, size=34, colour=NAVY, after=4)
    for r in p.runs:
        r.bold = True
    para(doc, subtitle, size=14, colour=GREY, after=26)
    p = para(doc, topic_line, size=14, colour=NAVY, after=26)
    for r in p.runs:
        r.bold = True

    para(doc, "**Group members**", size=11, after=4)
    table(doc, ["Name", "Registration number"], members, [9.0, 6.0], size=11)
    doc.add_paragraph()
    for label, value in facts:
        para(doc, f"**{label}:** {value}", size=11, after=3)
    doc.add_paragraph()
    para(doc, date_text, size=11, colour=GREY)
    page_break(doc)


def to_pdf(docx_path: Path, pdf_path: Path) -> None:
    """Convert with Microsoft Word (the same way a user would: Save As PDF)."""
    import win32com.client
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    try:
        d = word.Documents.Open(str(docx_path), ReadOnly=True)
        d.Fields.Update()
        d.ExportAsFixedFormat(str(pdf_path), 17)          # 17 = wdExportFormatPDF
        pages = d.ComputeStatistics(2)                    # 2 = wdStatisticPages
        d.Close(False)
        print(f"{pdf_path.name}: {pages} pages")
    finally:
        word.Quit()
