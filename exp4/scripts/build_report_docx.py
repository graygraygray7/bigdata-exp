#!/usr/bin/env python3
"""把 实验报告-实验四.md 填进课程模板（大数据实验报告模板.docx）。

直接使用模板的表格与版式：
- 顶部课程抬头、实验题目/学号/日期/班级/姓名/Email 信息表；
- 六个内容格：实验目的、实验软件和硬件环境、实验原理和方法、实验步骤、
  结论分析与体会、问答题；
- 正文宋体小四（12 pt）、1.25 倍行距、首行缩进 2 字符；表格五号（10.5 pt）。

用法（需要 python-docx）：
    ~/.agents/.venv/bin/python scripts/build_report_docx.py
"""
import re
from collections import OrderedDict
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT.parent / "大数据实验报告模板.docx"
SRC = ROOT / "实验报告-实验四.md"
DST = ROOT / "实验报告-实验四.docx"

FONT = "宋体"
BODY_PT = 12
TABLE_PT = 10.5
CODE_PT = 9
INLINE = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")


def set_font(run, size=BODY_PT, bold=False):
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    rpr = run._element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.append(fonts)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), FONT)


def shade(element, fill):
    pr = element.get_or_add_tcPr() if element.tag.endswith("tc") else element.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pr.append(shd)


def add_inline(par, text, size=BODY_PT, bold=False):
    for part in INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            run = par.add_run(part[2:-2])
            set_font(run, size, bold=True)
        elif part.startswith("`") and part.endswith("`"):
            run = par.add_run(part[1:-1])
            set_font(run, size, bold=bold)
        else:
            run = par.add_run(part)
            set_font(run, size, bold=bold)


def cell_par(cell, text):
    par = cell.add_paragraph()
    pf = par.paragraph_format
    pf.line_spacing = 1.25
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.first_line_indent = Pt(BODY_PT * 2)
    par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    add_inline(par, text)
    return par


def cell_heading(cell, text):
    par = cell.add_paragraph()
    pf = par.paragraph_format
    pf.line_spacing = 1.25
    pf.space_before = Pt(8)
    pf.space_after = Pt(2)
    pf.first_line_indent = Pt(0)
    pf.keep_with_next = True
    add_inline(par, text, bold=True)
    return par


def cell_code(cell, lines):
    par = cell.add_paragraph()
    shade(par._p, "F2F2F2")
    pf = par.paragraph_format
    pf.line_spacing = 1.0
    pf.space_before = Pt(3)
    pf.space_after = Pt(6)
    pf.left_indent = Cm(0.4)
    pf.first_line_indent = Pt(0)
    for i, line in enumerate(lines):
        run = par.add_run(line)
        set_font(run, CODE_PT)
        if i < len(lines) - 1:
            run.add_break()
    return par


def cell_bullet(cell, text):
    par = cell.add_paragraph()
    pf = par.paragraph_format
    pf.line_spacing = 1.25
    pf.space_before = Pt(0)
    pf.space_after = Pt(0)
    pf.left_indent = Cm(0.6)
    pf.first_line_indent = Cm(-0.3)
    par.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = par.add_run("• ")
    set_font(run, BODY_PT)
    add_inline(par, text)


def cjk_len(s):
    return sum(2 if ord(ch) > 127 else 1 for ch in s)


def set_table_borders(table):
    tblpr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    tblpr.append(borders)


def cell_table(cell, rows):
    header, body = rows[0], rows[1:]
    table = cell.add_table(rows=len(rows), cols=len(header))
    set_table_borders(table)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    weights = []
    for j in range(len(header)):
        cell_max = max(cjk_len(r[j]) for r in rows if j < len(r))
        weights.append(min(max(cell_max, 6), 14))
    total = sum(weights)
    usable = 14.4
    widths = [max(usable * w / total, 1.9) for w in weights]

    for i, row in enumerate(rows):
        tr = table.rows[i]
        trpr = tr._tr.get_or_add_trPr()
        trpr.append(OxmlElement("w:cantSplit"))
        if i == 0:
            trpr.append(OxmlElement("w:tblHeader"))
        for j, value in enumerate(row):
            tc = tr.cells[j]
            tc.width = Cm(widths[j])
            shade(tc._tc, "EDEDED" if i == 0 else "FFFFFF")
            par = tc.paragraphs[0]
            par.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pf = par.paragraph_format
            pf.line_spacing = 1.0
            pf.space_before = Pt(1)
            pf.space_after = Pt(1)
            pf.first_line_indent = Pt(0)
            pf.keep_together = True
            if i < len(rows) - 1:
                pf.keep_with_next = True
            add_inline(par, value, size=TABLE_PT)

    # cell.add_table 已自动在表后补一个空段落，压缩其行高
    tail = cell.paragraphs[-1]
    tail.paragraph_format.line_spacing = Pt(1)
    tail.paragraph_format.space_before = Pt(0)
    tail.paragraph_format.space_after = Pt(0)
    return table


def parse_markdown(text):
    title = "实验四 并行化数据挖掘算法设计"
    sections = OrderedDict()
    current = None
    for line in text.splitlines():
        if line.startswith("# "):
            title = line[2:].strip()
        elif line.startswith("## "):
            current = line[3:].strip()
            sections[current] = []
        elif current is not None:
            sections[current].append(line)
    return title, sections


def split_row(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def render(lines, cell):
    i = 0
    pending = []

    def flush():
        if pending:
            cell_par(cell, "".join(pending))
            pending.clear()

    while i < len(lines):
        stripped = lines[i].strip()
        if not stripped:
            flush()
            i += 1
            continue
        if stripped.startswith("```"):
            flush()
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            cell_code(cell, block)
            i += 1
            continue
        if stripped.startswith("|"):
            flush()
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = split_row(lines[i])
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in row):
                    rows.append(row)
                i += 1
            if rows:
                cell_table(cell, rows)
            continue
        if stripped.startswith("### "):
            flush()
            cell_heading(cell, stripped[4:])
            i += 1
            continue
        if stripped.startswith("- "):
            flush()
            cell_bullet(cell, stripped[2:])
            i += 1
            continue
        pending.append(stripped)
        i += 1
    flush()


def keep_first_paragraph(cell):
    for p in cell.paragraphs[1:]:
        p._element.getparent().remove(p._element)


def fix_course_title(doc):
    """模板抬头有一处重复的“学院”，顺手修正。"""
    p = doc.paragraphs[0]
    for run in list(p.runs):
        run._element.getparent().remove(run._element)
    run = p.add_run("人工智能学院 大数据管理与分析 课程实验报告")
    run.font.name = "黑体"
    run.font.size = Pt(16)
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rf.set(qn(attr), "黑体")


def main():
    title, sections = parse_markdown(SRC.read_text(encoding="utf-8"))
    doc = Document(TEMPLATE)
    table = doc.tables[0]

    fix_course_title(doc)

    # 实验题目
    cell = table.rows[0].cells[0]
    par = cell.paragraphs[0]
    run = par.add_run(title)
    set_font(run, BODY_PT)

    order = [
        (3, "实验目的"),
        (4, "实验软件和硬件环境"),
        (5, "实验原理和方法"),
        (6, "实验步骤"),
        (7, "结论分析与体会"),
        (8, "问答题（自拟 3 道）"),
    ]
    for row, name in order:
        cell = table.rows[row].cells[0]
        keep_first_paragraph(cell)
        render(sections[name], cell)

    doc.save(DST)
    print(f"已按模板生成 {DST}")


if __name__ == "__main__":
    main()
