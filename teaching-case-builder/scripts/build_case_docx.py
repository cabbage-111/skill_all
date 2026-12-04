#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""教学案例 DOCX 组装器。

读取一份案例内容 JSON（case.json），按「卓越店总训练营」这套案例的排版规格
输出可编辑的 .docx。

用法：
    python3 build_case_docx.py case.json -o out/case.docx
    python3 build_case_docx.py case.json -o out/case.docx --check   # 只做内容完整性检查

排版规格（与参考成品一致）：
    页面 A4 / 上下左右 2.54cm
    标题   26pt 加粗，段前 24pt 段后 24pt
    H1     18pt 加粗，段前 19pt 段后 7pt
    H2     16pt 加粗，段前 16pt 段后 6pt
    H3     15pt 加粗，段前 15pt 段后 6pt
    正文   11pt，行距 1.2，段前段后 6pt，左对齐，无首行缩进
    中文字体 等线，西文 Arial
"""

import argparse
import json
import os
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

BODY_FONT_CN = "等线"
BODY_FONT_EN = "Arial"
GREY = RGBColor(0x6E, 0x6E, 0x6E)
LINK_BLUE = RGBColor(0x33, 0x70, 0xFF)
TABLE_BORDER = "BFBFBF"
HEADER_FILL = "F2F3F5"

IMAGE_WIDTH_CM = 15.4


# --------------------------------------------------------------- 基础设置
def setup_document(doc):
    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(2.54)
    sec.bottom_margin = Cm(2.54)
    sec.left_margin = Cm(2.54)
    sec.right_margin = Cm(2.54)

    normal = doc.styles["Normal"]
    normal.font.name = BODY_FONT_EN
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT_CN)
    pf = normal.paragraph_format
    pf.line_spacing = 1.2
    pf.space_before = Pt(6)
    pf.space_after = Pt(6)
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT
    # 关闭首行缩进与自动断词
    ppr = normal.element.get_or_add_pPr()
    ind = OxmlElement("w:ind")
    ind.set(qn("w:firstLine"), "0")
    ind.set(qn("w:left"), "0")
    ppr.append(ind)


def set_run(run, size=None, bold=None, color=None, cn=BODY_FONT_CN, en=BODY_FONT_EN):
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if color is not None:
        run.font.color.rgb = color
    run.font.name = en
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.append(rf)
    rf.set(qn("w:eastAsia"), cn)
    rf.set(qn("w:ascii"), en)
    rf.set(qn("w:hAnsi"), en)


def para(doc, text="", size=11, bold=False, align=None, before=None, after=None,
         line=1.2, color=None, style=None, keep_next=False):
    p = doc.add_paragraph(style=style)
    if text:
        set_run(p.add_run(text), size=size, bold=bold, color=color)
    pf = p.paragraph_format
    pf.line_spacing = line
    if before is not None:
        pf.space_before = Pt(before)
    if after is not None:
        pf.space_after = Pt(after)
    if align:
        pf.alignment = align
    if keep_next:
        pf.keep_with_next = True
    return p


def h1(doc, text):
    return para(doc, text, size=18, bold=True, before=19, after=7, keep_next=True)


def h2(doc, text):
    return para(doc, text, size=16, bold=True, before=16, after=6, keep_next=True)


def h3(doc, text):
    return para(doc, text, size=15, bold=True, before=15, after=6, keep_next=True)


def caption(doc, text):
    return para(doc, text, size=9, align=WD_ALIGN_PARAGRAPH.CENTER,
                before=3, after=10, color=GREY)


def add_picture(doc, path, width_cm=IMAGE_WIDTH_CM):
    if not path or not os.path.exists(path):
        print(f"  ! 图片缺失：{path}")
        return None
    p = doc.add_paragraph()
    p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(6)
    p.paragraph_format.space_after = Pt(6)
    p.add_run().add_picture(path, width=Cm(width_cm))
    return p


# --------------------------------------------------------------- 超链接
def add_hyperlink(paragraph, url, text, size=11):
    part = paragraph.part
    r_id = part.relate_to(
        url,
        "http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink",
        is_external=True,
    )
    hl = OxmlElement("w:hyperlink")
    hl.set(qn("r:id"), r_id)
    run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")
    color = OxmlElement("w:color")
    color.set(qn("w:val"), "3370FF")
    rpr.append(color)
    fonts = OxmlElement("w:rFonts")
    fonts.set(qn("w:eastAsia"), BODY_FONT_CN)
    fonts.set(qn("w:ascii"), BODY_FONT_EN)
    rpr.append(fonts)
    sz = OxmlElement("w:sz")
    sz.set(qn("w:val"), str(int(size * 2)))
    rpr.append(sz)
    run.append(rpr)
    t = OxmlElement("w:t")
    t.text = text
    run.append(t)
    hl.append(run)
    paragraph._p.append(hl)
    return hl


# --------------------------------------------------------------- 表格
def cell_bg(cell, hex_color):
    tcpr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_color)
    tcpr.append(shd)


def table_borders(table, color=TABLE_BORDER, size=4):
    tbl = table._tbl
    tblpr = tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(size))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)
        borders.append(el)
    tblpr.append(borders)


def set_cell_margins(table, top=60, bottom=60, left=80, right=80):
    tblpr = table._tbl.tblPr
    mar = OxmlElement("w:tblCellMar")
    for name, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = OxmlElement(f"w:{name}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        mar.append(el)
    tblpr.append(mar)


def repeat_header(row):
    trpr = row._tr.get_or_add_trPr()
    el = OxmlElement("w:tblHeader")
    el.set(qn("w:val"), "true")
    trpr.append(el)


def fill_cell(cell, text, size=9, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT,
              color=None, line=1.15):
    cell.text = ""
    p = cell.paragraphs[0]
    lines = str(text).split("\n")
    for i, ln in enumerate(lines):
        if i:
            p = cell.add_paragraph()
        set_run(p.add_run(ln), size=size, bold=bold, color=color)
        p.paragraph_format.line_spacing = line
        p.paragraph_format.space_before = Pt(1)
        p.paragraph_format.space_after = Pt(1)
        p.paragraph_format.alignment = align
    cell.vertical_alignment = 1  # center


def make_table(doc, header, rows, widths, size=9, header_size=None, align_center_cols=()):
    # 总宽超过版心（15.4cm）时按比例压缩，避免表格溢出页面
    total = sum(widths)
    if total > 15.4:
        widths = [round(w * 15.4 / total, 2) for w in widths]
    ncol = len(widths)
    table = doc.add_table(rows=1, cols=ncol)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    table_borders(table)
    set_cell_margins(table)

    hdr = table.rows[0]
    for i, txt in enumerate(header):
        fill_cell(hdr.cells[i], txt, size=header_size or size, bold=True,
                  align=WD_ALIGN_PARAGRAPH.CENTER)
        cell_bg(hdr.cells[i], HEADER_FILL)
    repeat_header(hdr)

    for r in rows:
        cells = table.add_row().cells
        for i in range(ncol):
            val = r[i] if i < len(r) else ""
            al = WD_ALIGN_PARAGRAPH.CENTER if i in align_center_cols else WD_ALIGN_PARAGRAPH.LEFT
            fill_cell(cells[i], val, size=size, align=al)

    # 列宽必须同时写 tblGrid / tblW / 每个 cell，否则 Word 会按等宽重排
    for i, w in enumerate(widths):
        table.columns[i].width = Cm(w)
    total_twips = int(sum(widths) / 2.54 * 1440)
    tblpr = table._tbl.tblPr
    for old in tblpr.findall(qn("w:tblW")):
        tblpr.remove(old)
    tblw = OxmlElement("w:tblW")
    tblw.set(qn("w:w"), str(total_twips))
    tblw.set(qn("w:type"), "dxa")
    tblpr.append(tblw)
    for row in table.rows:
        for i, w in enumerate(widths):
            row.cells[i].width = Cm(w)
    return table


# --------------------------------------------------------------- 内容块
def block_paragraphs(doc, items, size=11):
    for t in items or []:
        if isinstance(t, dict):
            p = doc.add_paragraph()
            if t.get("lead"):
                set_run(p.add_run(t["lead"]), size=size, bold=True)
            set_run(p.add_run(t.get("text", "")), size=size)
        else:
            para(doc, t, size=size)


def section_titled_items(doc, items, title_style="bold"):
    """外部环境 / 部门介绍：小标题 + 段落。

    参考成品的做法：外部环境的小标题是 11pt 加粗正文；部门介绍的小标题是 15pt 加粗（H3）。
    """
    for it in items or []:
        title = it.get("title", "")
        style = it.get("title_style", title_style)
        if title:
            if style in ("h3", "heading"):
                h3(doc, title)
            else:
                para(doc, title, size=11, bold=True, before=8, after=4, keep_next=True)
        block_paragraphs(doc, it.get("paras", []))


def render_script(doc, script):
    if not script:
        return
    para(doc, script.get("heading", "情景演练脚本"), size=11, bold=True,
         before=12, after=4, keep_next=True)
    if script.get("intro"):
        block_paragraphs(doc, script["intro"])
    if script.get("roles"):
        rows = [[r.get("name", ""), r.get("brief", "")] for r in script["roles"]]
        make_table(doc, ["角色", "设定"], rows, [3.2, 12.0], size=9)
        para(doc, "", size=4, before=0, after=0)
    if script.get("beats"):
        beats = script["beats"]
        key = "stage" if "stage" in beats[0] else None
        cols = list(beats[0].keys())
        header_map = {"stage": "环节", "point": "要点", "line": "参考话术", "time": "时间"}
        header = [header_map.get(c, c) for c in cols]
        widths_map = {"stage": 2.4, "point": 6.0, "line": 7.0, "time": 1.8}
        widths = [widths_map.get(c, 5.0) for c in cols]
        scale = 15.2 / sum(widths)
        widths = [round(w * scale, 2) for w in widths]
        make_table(doc, header, [[b.get(c, "") for c in cols] for b in beats], widths, size=9)
    for note in script.get("notes", []) or []:
        p = doc.add_paragraph()
        set_run(p.add_run("提示："), size=9, bold=True, color=GREY)
        set_run(p.add_run(note), size=9, color=GREY)
        p.paragraph_format.space_before = Pt(2)
        p.paragraph_format.space_after = Pt(2)


def render_materials(doc, mat):
    if not mat:
        return
    para(doc, mat.get("heading", "材料"), size=11, bold=True,
         before=10, after=4, keep_next=True)
    block_paragraphs(doc, mat.get("paras", []))
    for item in mat.get("items", []) or []:
        if item.get("title"):
            para(doc, item["title"], size=11, bold=True, before=6, after=3, keep_next=True)
        block_paragraphs(doc, item.get("paras", []))
        tb = item.get("table")
        if tb:
            widths = tb.get("widths")
            if not widths:
                n = len(tb.get("header", []))
                widths = [round(15.2 / n, 2)] * n
            make_table(doc, tb.get("header", []), tb.get("rows", []), widths,
                       size=tb.get("size", 8.5))
            para(doc, "", size=4, before=0, after=0)
        if item.get("link"):
            p = doc.add_paragraph()
            if item.get("link_label"):
                set_run(p.add_run(item["link_label"]), size=11)
            add_hyperlink(p, item["link"], item.get("link_text", item["link"]))
    if mat.get("link"):
        p = doc.add_paragraph()
        if mat.get("link_label"):
            set_run(p.add_run(mat["link_label"]), size=11)
        add_hyperlink(p, mat["link"], mat.get("link_text", mat["link"]))


def render_tasks(doc, tasks):
    if not tasks:
        return
    para(doc, tasks.get("heading", "小组任务"), size=16, bold=True,
         before=16, after=6, keep_next=True)
    for i, t in enumerate(tasks.get("items", []), 1):
        text = t if isinstance(t, str) else t.get("text", "")
        p = doc.add_paragraph()
        set_run(p.add_run(f"{i}. "), size=11)
        if isinstance(t, dict) and t.get("bold_lead"):
            set_run(p.add_run(t["bold_lead"]), size=11, bold=True)
        set_run(p.add_run(text), size=11)
        p.paragraph_format.line_spacing = 1.2
        p.paragraph_format.space_before = Pt(3)
        p.paragraph_format.space_after = Pt(3)


def render_observation(doc, obs):
    if not obs:
        return
    if obs.get("title"):
        para(doc, obs["title"], size=11, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
             before=12, after=5, keep_next=True)
    header = obs.get("header") or ["序号", "观察维度", "正向行为（达标表现）",
                                   "4 分", "3 分", "2 分", "1 分",
                                   "反向行为（不达标 / 风险表现）"]
    widths = obs.get("widths") or [0.9, 2.8, 4.3, 0.9, 0.9, 0.9, 0.9, 3.8]
    rows = []
    for i, r in enumerate(obs.get("rows", []), 1):
        if isinstance(r, dict):
            rows.append([str(i), r.get("dim", ""), r.get("positive", ""), "", "", "", "",
                         r.get("negative", "")])
        else:
            rows.append(r)
    make_table(doc, header, rows, widths, size=8.5,
               align_center_cols=(0, 3, 4, 5, 6))


# --------------------------------------------------------------- 主流程
def build(spec, out_path):
    doc = Document()
    setup_document(doc)

    # 标题
    para(doc, spec.get("title", ""), size=26, bold=True, before=24, after=24)
    if spec.get("subtitle"):
        para(doc, spec["subtitle"], size=14, bold=False, before=0, after=12, color=GREY)

    # 背景介绍
    if spec.get("background"):
        h1(doc, "背景介绍")
        block_paragraphs(doc, spec["background"])

    # 公司简介
    if spec.get("company"):
        h1(doc, spec["company"].get("heading", "公司简介"))
        for it in spec["company"].get("items", []):
            p = doc.add_paragraph()
            if it.get("label"):
                set_run(p.add_run(f"{it['label']}："), size=11, bold=True)
            set_run(p.add_run(it.get("text", "")), size=11)

    # 组织架构
    if spec.get("org"):
        h1(doc, spec["org"].get("heading", "组织架构"))
        block_paragraphs(doc, spec["org"].get("paras", []))
        add_picture(doc, spec["org"].get("image"), spec["org"].get("width_cm", 15.4))
        if spec["org"].get("caption"):
            caption(doc, spec["org"]["caption"])

    # 外部环境
    if spec.get("environment"):
        h1(doc, spec.get("environment_heading", "外部环境"))
        section_titled_items(doc, spec["environment"])

    # 部门介绍
    if spec.get("departments"):
        h1(doc, spec.get("departments_heading", "部门介绍"))
        section_titled_items(doc, spec["departments"], title_style="h3")

    # 人物介绍
    if spec.get("characters"):
        h1(doc, spec.get("characters_heading", "人物介绍"))
        for i, ch in enumerate(spec["characters"], 1):
            name = ch.get("name", "")
            tag = ch.get("tag", "")
            h3(doc, f"{i}.{name}{tag}")
            add_picture(doc, ch.get("card") or ch.get("photo"),
                        ch.get("width_cm", 15.4))
            if ch.get("note"):
                caption(doc, ch["note"])

    # 模块
    for idx, m in enumerate(spec.get("modules", [])):
        no_cn = m.get("no_cn") or ["一", "二", "三", "四", "五", "六"][idx % 6]
        h1(doc, m.get("title") or f"模块{no_cn}：{m.get('name', '')}")
        if m.get("scenario"):
            h2(doc, m["scenario"])
        block_paragraphs(doc, m.get("story", []))
        render_materials(doc, m.get("materials"))
        render_tasks(doc, m.get("tasks"))
        render_script(doc, m.get("script"))
        render_observation(doc, m.get("observation"))

    os.makedirs(os.path.dirname(os.path.abspath(out_path)) or ".", exist_ok=True)
    doc.save(out_path)
    return out_path


REQUIRED_MODULE_KEYS = ("title", "scenario", "story")


def check(spec):
    """内容完整性检查，返回问题列表。"""
    problems = []
    if not spec.get("title"):
        problems.append("缺少 title")
    for k in ("background", "company", "org", "environment", "departments", "characters"):
        if not spec.get(k):
            problems.append(f"缺少 {k}（该章节会被跳过）")
    story_chars = 0
    for i, m in enumerate(spec.get("modules", []), 1):
        for k in REQUIRED_MODULE_KEYS:
            if not m.get(k):
                problems.append(f"模块{i} 缺少 {k}")
        n = sum(len(p) if isinstance(p, str) else len(p.get("text", "")) for p in m.get("story", []))
        story_chars += n
        if n and n < 1200:
            problems.append(f"模块{i} 情景正文仅 {n} 字，参考成品 1500~2500 字")
        if not m.get("tasks"):
            problems.append(f"模块{i} 缺少小组任务")
        obs = m.get("observation")
        if obs and not obs.get("rows"):
            problems.append(f"模块{i} 观察表没有行")
        for row in (obs or {}).get("rows", []):
            if isinstance(row, dict) and not row.get("negative"):
                problems.append(f"模块{i} 观察表有维度缺反向行为描述")
    print(f"  情节总字数：{story_chars}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("-o", "--out", default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    spec = json.load(open(args.spec, encoding="utf-8"))
    problems = check(spec)
    if problems:
        print("检查发现问题：")
        for p in problems:
            print("  -", p)
    if args.check:
        return
    out = args.out or os.path.join(os.path.dirname(args.spec), "case.docx")
    build(spec, out)
    print("saved", out)


if __name__ == "__main__":
    main()
