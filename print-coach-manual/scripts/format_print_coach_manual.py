#!/usr/bin/env python3
from __future__ import annotations

import argparse
import re
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "v": "urn:schemas-microsoft-com:vml",
    "o": "urn:schemas-microsoft-com:office:office",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "pic": "http://schemas.openxmlformats.org/drawingml/2006/picture",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
}


def qn(tag: str) -> str:
    prefix, local = tag.split(":")
    return f"{{{NS[prefix]}}}{local}"


def child(parent, tag: str, first: bool = False):
    node = parent.find(qn(tag))
    if node is None:
        node = etree.Element(qn(tag))
        if first:
            parent.insert(0, node)
        else:
            parent.append(node)
    return node


def text_of(el) -> str:
    return "".join(el.xpath(".//w:t/text()", namespaces=NS)).strip()


def has_drawing(p) -> bool:
    return bool(p.xpath(".//w:drawing", namespaces=NS))


def set_font(rpr, font: str, size_half_points: int | None = None, bold: bool | None = None, color: str | None = None):
    rfonts = child(rpr, "w:rFonts", first=True)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), font)
    if size_half_points:
        for tag in ("w:sz", "w:szCs"):
            sz = child(rpr, tag)
            sz.set(qn("w:val"), str(size_half_points))
    if bold is not None:
        for tag in ("w:b", "w:bCs"):
            b = rpr.find(qn(tag))
            if bold and b is None:
                etree.SubElement(rpr, qn(tag))
            elif not bold and b is not None:
                rpr.remove(b)
    if color:
        c = child(rpr, "w:color")
        c.set(qn("w:val"), color)


def set_spacing(ppr, line: int = 360, after_lines: int = 50, before_lines: int = 0):
    spacing = child(ppr, "w:spacing")
    spacing.attrib.pop(qn("w:before"), None)
    spacing.attrib.pop(qn("w:after"), None)
    spacing.set(qn("w:beforeLines"), str(before_lines))
    spacing.set(qn("w:afterLines"), str(after_lines))
    spacing.set(qn("w:line"), str(line))
    spacing.set(qn("w:lineRule"), "exact")


def set_auto_spacing(ppr, line: int = 240, after: int = 120, before: int = 0):
    spacing = child(ppr, "w:spacing")
    spacing.attrib.pop(qn("w:beforeLines"), None)
    spacing.attrib.pop(qn("w:afterLines"), None)
    spacing.set(qn("w:before"), str(before))
    spacing.set(qn("w:after"), str(after))
    spacing.set(qn("w:line"), str(line))
    spacing.set(qn("w:lineRule"), "auto")


def add_keep_next(p):
    ppr = child(p, "w:pPr", first=True)
    if ppr.find(qn("w:keepNext")) is None:
        ppr.insert(0, etree.Element(qn("w:keepNext")))


def add_keep_lines(p):
    ppr = child(p, "w:pPr", first=True)
    if ppr.find(qn("w:keepLines")) is None:
        ppr.insert(0, etree.Element(qn("w:keepLines")))


def remove_keep_next(p):
    ppr = p.find(qn("w:pPr"))
    if ppr is None:
        return
    for keep in ppr.findall(qn("w:keepNext")):
        ppr.remove(keep)


def role_for_text(txt: str) -> str:
    if not txt:
        return "body"
    if "学员手册" in txt or "Coach手册" in txt:
        return "title"
    if txt.startswith(("情景", "Tom剧本", "Alex剧本", "John剧本", "Kane剧本", "BO赋能模拟舱")):
        return "h1"
    if txt in {"公司概况", "组织结构图", "组织架构图", "外部环境与内部政策", "部门介绍", "核心人物画像与关系脉络"}:
        return "h2"
    if re.match(r"^(表\s*\d+|任务\s*\d+|案例故事|管理任务|关键决策数据)", txt):
        return "h3"
    if re.match(r"^\d+(\.\d+)?\s*[\u4e00-\u9fffA-Za-z]", txt):
        return "h3"
    return "body"


ROLE_STYLE = {
    "title": {"size": 32, "line": 560, "bold": True, "after": 80},
    "h1": {"size": 28, "line": 500, "bold": True, "after": 70},
    "h2": {"size": 26, "line": 460, "bold": True, "after": 60},
    "h3": {"size": 23, "line": 420, "bold": True, "after": 50},
    "body": {"size": 21, "line": 360, "bold": None, "after": 50},
}


def normalize_paragraphs(root, font: str):
    for p in root.xpath(".//w:p", namespaces=NS):
        ppr = child(p, "w:pPr", first=True)
        if has_drawing(p):
            set_auto_spacing(ppr)
            add_keep_lines(p)
            remove_keep_next(p)
            continue
        in_table = bool(p.xpath("ancestor::w:tbl", namespaces=NS))
        role = "body" if in_table else role_for_text(text_of(p))
        style = ROLE_STYLE[role]
        set_spacing(ppr, 330 if in_table else style["line"], 20 if in_table else style["after"])
        if role in {"title", "h1", "h2"}:
            add_keep_next(p)
        for r in p.findall(".//w:r", namespaces=NS):
            set_font(child(r, "w:rPr", first=True), font, 18 if in_table else style["size"], style["bold"])


def normalize_styles(temp: Path, font: str):
    path = temp / "word" / "styles.xml"
    if not path.exists():
        return
    tree = etree.parse(str(path))
    root = tree.getroot()
    defaults = child(root, "w:docDefaults", first=True)
    rpr = child(child(defaults, "w:rPrDefault"), "w:rPr")
    set_font(rpr, font)
    ppr = child(child(defaults, "w:pPrDefault"), "w:pPr")
    set_spacing(ppr)
    for style in root.findall("w:style", namespaces=NS):
        rpr = style.find("w:rPr", namespaces=NS)
        if rpr is not None:
            set_font(rpr, font)
        ppr = style.find("w:pPr", namespaces=NS)
        if ppr is not None:
            set_spacing(ppr)
    tree.write(str(path), xml_declaration=True, encoding="UTF-8", standalone=False)


def set_a4(root):
    for sect in root.xpath(".//w:sectPr", namespaces=NS):
        pg = child(sect, "w:pgSz", first=True)
        pg.set(qn("w:w"), "11906")
        pg.set(qn("w:h"), "16838")
        pg.attrib.pop(qn("w:orient"), None)
        mar = child(sect, "w:pgMar")
        mar.set(qn("w:top"), "964")
        mar.set(qn("w:right"), "1021")
        mar.set(qn("w:bottom"), "964")
        mar.set(qn("w:left"), "1021")
        mar.set(qn("w:header"), "454")
        mar.set(qn("w:footer"), "454")


def remove_watermarks(root) -> int:
    removed = 0
    xpath = ".//v:shape[contains(@id, 'Watermark') or contains(@id, 'watermark')]"
    for shape in list(root.xpath(xpath, namespaces=NS)):
        parent = shape.getparent()
        if parent is not None:
            parent.remove(shape)
            removed += 1
    return removed


def looks_like_numeric_slash_value(text: str) -> bool:
    stripped = text.strip()
    if not stripped or not stripped.startswith(("‘", "’", "'", "`", "´", "ʼ")):
        return False
    rest = stripped[1:].strip()
    return bool(rest) and all(ch.isdigit() or ch in " /.-" for ch in rest)


def clean_numeric_prefixes(root) -> int:
    count = 0
    for tc in root.xpath(".//w:tc", namespaces=NS):
        texts = tc.xpath(".//w:t", namespaces=NS)
        full = "".join(t.text or "" for t in texts)
        if not looks_like_numeric_slash_value(full):
            continue
        cleaned = full.strip()[1:].strip()
        texts[0].text = cleaned
        for t in texts[1:]:
            t.text = ""
        count += 1
    return count


def page_break_paragraph():
    p = etree.Element(qn("w:p"))
    ppr = etree.SubElement(p, qn("w:pPr"))
    set_spacing(ppr)
    r = etree.SubElement(p, qn("w:r"))
    br = etree.SubElement(r, qn("w:br"))
    br.set(qn("w:type"), "page")
    return p


def p_with_text(text: str, font: str, size: int = 18, bold: bool = False, align: str | None = None, color: str | None = None):
    p = etree.Element(qn("w:p"))
    ppr = etree.SubElement(p, qn("w:pPr"))
    set_spacing(ppr, 300, 0)
    if align:
        jc = etree.SubElement(ppr, qn("w:jc"))
        jc.set(qn("w:val"), align)
    r = etree.SubElement(p, qn("w:r"))
    rpr = etree.SubElement(r, qn("w:rPr"))
    set_font(rpr, font, size, bold, color)
    t = etree.SubElement(r, qn("w:t"))
    t.text = text
    return p


def field_run(instr: str, font: str):
    runs = []
    r1 = etree.Element(qn("w:r"))
    etree.SubElement(r1, qn("w:fldChar")).set(qn("w:fldCharType"), "begin")
    runs.append(r1)
    r2 = etree.Element(qn("w:r"))
    instr_el = etree.SubElement(r2, qn("w:instrText"))
    instr_el.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    instr_el.text = instr
    runs.append(r2)
    r3 = etree.Element(qn("w:r"))
    etree.SubElement(r3, qn("w:fldChar")).set(qn("w:fldCharType"), "separate")
    runs.append(r3)
    r4 = etree.Element(qn("w:r"))
    etree.SubElement(r4, qn("w:t")).text = "1"
    runs.append(r4)
    r5 = etree.Element(qn("w:r"))
    etree.SubElement(r5, qn("w:fldChar")).set(qn("w:fldCharType"), "end")
    runs.append(r5)
    for r in runs:
        set_font(child(r, "w:rPr", first=True), font, 18, False, "808080")
    return runs


def footer_page_para(font: str):
    p = etree.Element(qn("w:p"))
    ppr = etree.SubElement(p, qn("w:pPr"))
    set_spacing(ppr, 260, 0)
    jc = etree.SubElement(ppr, qn("w:jc"))
    jc.set(qn("w:val"), "center")
    for r in field_run(" PAGE ", font):
        p.append(r)
    slash = etree.SubElement(p, qn("w:r"))
    set_font(child(slash, "w:rPr", first=True), font, 18, False, "808080")
    etree.SubElement(slash, qn("w:t")).text = " / "
    for r in field_run(" NUMPAGES ", font):
        p.append(r)
    return p


def header_table(font: str, activity_title: str, logo_rel_id: str | None):
    tbl = etree.Element(qn("w:tbl"))
    tblpr = etree.SubElement(tbl, qn("w:tblPr"))
    tblw = etree.SubElement(tblpr, qn("w:tblW"))
    tblw.set(qn("w:w"), "9864")
    tblw.set(qn("w:type"), "dxa")
    borders = etree.SubElement(tblpr, qn("w:tblBorders"))
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        b = etree.SubElement(borders, qn(f"w:{edge}"))
        b.set(qn("w:val"), "nil")
    grid = etree.SubElement(tbl, qn("w:tblGrid"))
    for width in (3000, 3864, 3000):
        etree.SubElement(grid, qn("w:gridCol")).set(qn("w:w"), str(width))
    tr = etree.SubElement(tbl, qn("w:tr"))
    cells = []
    for width in (3000, 3864, 3000):
        tc = etree.SubElement(tr, qn("w:tc"))
        tcpr = etree.SubElement(tc, qn("w:tcPr"))
        tcw = etree.SubElement(tcpr, qn("w:tcW"))
        tcw.set(qn("w:w"), str(width))
        tcw.set(qn("w:type"), "dxa")
        cells.append(tc)
    if logo_rel_id:
        cells[0].append(logo_para(font, logo_rel_id))
    else:
        cells[0].append(p_with_text("NIO Academy", font, 20, True, "left", "062033"))
    cells[1].append(p_with_text(activity_title, font, 18, False, "center", "808080"))
    cells[2].append(p_with_text("", font, 18, False, "right"))
    return tbl


def logo_para(font: str, rel_id: str):
    cx, cy = 1371600, 228600
    p = etree.Element(qn("w:p"))
    ppr = etree.SubElement(p, qn("w:pPr"))
    set_spacing(ppr, 240, 0)
    r = etree.SubElement(p, qn("w:r"))
    set_font(child(r, "w:rPr", first=True), font, 18)
    drawing = etree.SubElement(r, qn("w:drawing"))
    inline = etree.SubElement(drawing, qn("wp:inline"))
    etree.SubElement(inline, qn("wp:extent")).set("cx", str(cx))
    inline.find(qn("wp:extent")).set("cy", str(cy))
    etree.SubElement(inline, qn("wp:effectExtent")).attrib.update({"l": "0", "t": "0", "r": "0", "b": "0"})
    docpr = etree.SubElement(inline, qn("wp:docPr"))
    docpr.set("id", "1")
    docpr.set("name", "NIO Academy")
    graphic = etree.SubElement(inline, qn("a:graphic"))
    graphic_data = etree.SubElement(graphic, qn("a:graphicData"))
    graphic_data.set("uri", "http://schemas.openxmlformats.org/drawingml/2006/picture")
    pic = etree.SubElement(graphic_data, qn("pic:pic"))
    nv = etree.SubElement(pic, qn("pic:nvPicPr"))
    cnv = etree.SubElement(nv, qn("pic:cNvPr"))
    cnv.set("id", "0")
    cnv.set("name", "nio_academy_logo.png")
    etree.SubElement(nv, qn("pic:cNvPicPr"))
    blip_fill = etree.SubElement(pic, qn("pic:blipFill"))
    blip = etree.SubElement(blip_fill, qn("a:blip"))
    blip.set(qn("r:embed"), rel_id)
    stretch = etree.SubElement(blip_fill, qn("a:stretch"))
    etree.SubElement(stretch, qn("a:fillRect"))
    sppr = etree.SubElement(pic, qn("pic:spPr"))
    xfrm = etree.SubElement(sppr, qn("a:xfrm"))
    etree.SubElement(xfrm, qn("a:off")).attrib.update({"x": "0", "y": "0"})
    etree.SubElement(xfrm, qn("a:ext")).attrib.update({"cx": str(cx), "cy": str(cy)})
    prst = etree.SubElement(sppr, qn("a:prstGeom"))
    prst.set("prst", "rect")
    etree.SubElement(prst, qn("a:avLst"))
    return p


def ensure_header_footer(temp: Path, root, font: str, activity_title: str, logo_path: Path | None):
    word = temp / "word"
    rels_path = word / "_rels" / "document.xml.rels"
    rels_tree = etree.parse(str(rels_path))
    rels = rels_tree.getroot()
    existing = {rel.get("Id") for rel in rels}
    n = 1
    while f"rIdPrint{n}" in existing:
        n += 1
    hdr_id = f"rIdPrint{n}"
    ftr_id = f"rIdPrint{n + 1}"
    for rid, target, typ in [
        (hdr_id, "header_print.xml", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/header"),
        (ftr_id, "footer_print.xml", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer"),
    ]:
        rel = etree.SubElement(rels, f"{{{NS['rel']}}}Relationship")
        rel.set("Id", rid)
        rel.set("Type", typ)
        rel.set("Target", target)
    rels_tree.write(str(rels_path), xml_declaration=True, encoding="UTF-8", standalone=False)

    content_types_path = temp / "[Content_Types].xml"
    ct_tree = etree.parse(str(content_types_path))
    ct_root = ct_tree.getroot()
    ct_ns = ct_root.nsmap.get(None, "http://schemas.openxmlformats.org/package/2006/content-types")
    existing_parts = {node.get("PartName") for node in ct_root.findall(f"{{{ct_ns}}}Override")}
    for part_name, content_type in [
        ("/word/header_print.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"),
        ("/word/footer_print.xml", "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"),
    ]:
        if part_name not in existing_parts:
            override = etree.SubElement(ct_root, f"{{{ct_ns}}}Override")
            override.set("PartName", part_name)
            override.set("ContentType", content_type)
    ct_tree.write(str(content_types_path), xml_declaration=True, encoding="UTF-8", standalone=False)

    logo_rel_id = None
    if logo_path and logo_path.exists():
        media_dir = word / "media"
        media_dir.mkdir(exist_ok=True)
        suffix = logo_path.suffix.lower() or ".png"
        logo_name = f"nio_academy_logo{suffix}"
        (media_dir / logo_name).write_bytes(logo_path.read_bytes())
        hdr_rels_dir = word / "_rels"
        hdr_rels_dir.mkdir(exist_ok=True)
        hdr_rels_path = hdr_rels_dir / "header_print.xml.rels"
        hdr_rels = etree.Element(f"{{{NS['rel']}}}Relationships")
        logo_rel_id = "rIdLogo1"
        rel = etree.SubElement(hdr_rels, f"{{{NS['rel']}}}Relationship")
        rel.set("Id", logo_rel_id)
        rel.set("Type", "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image")
        rel.set("Target", f"media/{logo_name}")
        etree.ElementTree(hdr_rels).write(str(hdr_rels_path), xml_declaration=True, encoding="UTF-8", standalone=False)

    hdr = etree.Element(qn("w:hdr"))
    hdr.append(header_table(font, activity_title, logo_rel_id))
    etree.ElementTree(hdr).write(str(word / "header_print.xml"), xml_declaration=True, encoding="UTF-8", standalone=False)
    ftr = etree.Element(qn("w:ftr"))
    ftr.append(footer_page_para(font))
    etree.ElementTree(ftr).write(str(word / "footer_print.xml"), xml_declaration=True, encoding="UTF-8", standalone=False)

    for sect in root.xpath(".//w:sectPr", namespaces=NS):
        for old in list(sect.findall("w:headerReference", namespaces=NS)) + list(sect.findall("w:footerReference", namespaces=NS)):
            sect.remove(old)
        hr = etree.Element(qn("w:headerReference"))
        hr.set(qn("w:type"), "default")
        hr.set(qn("r:id"), hdr_id)
        fr = etree.Element(qn("w:footerReference"))
        fr.set(qn("w:type"), "default")
        fr.set(qn("r:id"), ftr_id)
        sect.insert(0, fr)
        sect.insert(0, hr)


def is_page_break_paragraph(el) -> bool:
    return el.tag == qn("w:p") and bool(el.xpath("./w:r/w:br[@w:type='page']", namespaces=NS))


def remove_existing_page_breaks(body) -> int:
    removed = 0
    for el in list(body):
        if is_page_break_paragraph(el):
            body.remove(el)
            removed += 1
    return removed


def pagination_targets(body):
    story_count = 0
    targets = []
    for el in body:
        if el.tag != qn("w:p"):
            continue
        txt = text_of(el)
        if txt.startswith("案例故事（for全员）"):
            story_count += 1
            if story_count == 2:
                targets.append(el)
        if txt.startswith("情景一：") or txt.startswith("情景三："):
            targets.append(el)
        elif txt.startswith("Tom剧本（for 任务"):
            targets.append(el)
        elif txt.startswith(("Alex剧本", "John剧本", "Kane剧本")):
            targets.append(el)
        elif txt.startswith("BO赋能模拟舱 场景") and "Coach评分表" in txt:
            targets.append(el)
    return targets


def apply_pagination(body) -> int:
    remove_existing_page_breaks(body)
    inserted = 0
    for target in pagination_targets(body):
        idx = body.index(target)
        if idx > 0 and not is_page_break_paragraph(body[idx - 1]):
            body.insert(idx, page_break_paragraph())
            inserted += 1
    return inserted


def set_table_basics(root, aggressive_keep: bool):
    for tbl in root.xpath(".//w:tbl", namespaces=NS):
        tblpr = child(tbl, "w:tblPr", first=True)
        layout = child(tblpr, "w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        borders = child(tblpr, "w:tblBorders")
        for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
            b = child(borders, f"w:{edge}")
            b.set(qn("w:val"), "single")
            b.set(qn("w:sz"), "6")
            b.set(qn("w:color"), "1F2933")
        cell_mar = child(tblpr, "w:tblCellMar")
        for side in ("top", "left", "bottom", "right"):
            mar = child(cell_mar, f"w:{side}")
            mar.set(qn("w:w"), "90")
            mar.set(qn("w:type"), "dxa")
        rows = tbl.findall("w:tr", namespaces=NS)
        for i, row in enumerate(rows):
            trpr = child(row, "w:trPr", first=True)
            if trpr.find(qn("w:cantSplit")) is None:
                etree.SubElement(trpr, qn("w:cantSplit"))
            if i == 0 and len(rows) > 8 and trpr.find(qn("w:tblHeader")) is None:
                etree.SubElement(trpr, qn("w:tblHeader"))
            if i == 0:
                for tc in row.findall("w:tc", namespaces=NS):
                    tcpr = child(tc, "w:tcPr", first=True)
                    shd = child(tcpr, "w:shd")
                    shd.set(qn("w:fill"), "EAF0F8")
                    shd.set(qn("w:val"), "clear")
            for tc in row.findall("w:tc", namespaces=NS):
                v_align = child(child(tc, "w:tcPr", first=True), "w:vAlign")
                v_align.set(qn("w:val"), "center")
        if aggressive_keep and len(rows) <= 8:
            for row in rows[:-1]:
                for p in row.xpath(".//w:p", namespaces=NS):
                    ppr = child(p, "w:pPr", first=True)
                    if ppr.find(qn("w:keepNext")) is None:
                        etree.SubElement(ppr, qn("w:keepNext"))


def remove_low_readability_intro_images(body) -> int:
    removed = 0
    in_intro = True
    for el in list(body):
        txt = text_of(el)
        if txt.startswith("（以下为") or txt.startswith("公司概况"):
            in_intro = False
        if in_intro and el.xpath(".//w:drawing", namespaces=NS):
            body.remove(el)
            removed += 1
    return removed


def ensure_org_chart_title(body, font: str):
    for p in body.findall("w:p", namespaces=NS):
        has_drawing = bool(p.xpath(".//w:drawing", namespaces=NS))
        txt = text_of(p)
        if has_drawing and txt in {"组织结构图", "组织架构图"}:
            idx = body.index(p)
            for r in list(p.findall("w:r", namespaces=NS)):
                if r.find("w:drawing", namespaces=NS) is None:
                    p.remove(r)
            ppr = child(p, "w:pPr", first=True)
            set_spacing(ppr)
            jc = child(ppr, "w:jc")
            jc.set(qn("w:val"), "center")

            title = etree.Element(qn("w:p"))
            title_ppr = etree.SubElement(title, qn("w:pPr"))
            set_spacing(title_ppr)
            r = etree.SubElement(title, qn("w:r"))
            rpr = etree.SubElement(r, qn("w:rPr"))
            set_font(rpr, font, 32)
            t = etree.SubElement(r, qn("w:t"))
            t.text = "组织结构图"
            body.insert(idx, title)
            return


def keep_org_chart_with_image(body):
    paragraphs = body.findall("w:p", namespaces=NS)
    for idx, p in enumerate(paragraphs):
        if text_of(p) not in {"组织结构图", "组织架构图"}:
            continue
        add_keep_next(p)
        add_keep_lines(p)
        scan = idx + 1
        while scan < len(paragraphs) and not text_of(paragraphs[scan]) and not has_drawing(paragraphs[scan]):
            add_keep_next(paragraphs[scan])
            set_auto_spacing(child(paragraphs[scan], "w:pPr", first=True))
            scan += 1
        if scan < len(paragraphs) and has_drawing(paragraphs[scan]):
            set_auto_spacing(child(paragraphs[scan], "w:pPr", first=True))
            add_keep_lines(paragraphs[scan])
            remove_keep_next(paragraphs[scan])


def remove_click_prompts_and_empty_score_labels(body) -> dict[str, int]:
    stats = {"click_prompts_removed": 0, "standalone_score_labels_removed": 0}
    for p in list(body.findall("w:p", namespaces=NS)):
        txt = text_of(p)
        if "点击图片可查看完整电子表格" in txt:
            body.remove(p)
            stats["click_prompts_removed"] += 1
            continue
        if txt == "打分表":
            idx = body.index(p)
            body.remove(p)
            stats["standalone_score_labels_removed"] += 1
            if idx > 0 and body[idx - 1].tag == qn("w:p") and not text_of(body[idx - 1]) and not has_drawing(body[idx - 1]):
                body.remove(body[idx - 1])
    return stats


def collect_suspicious_punctuation(root):
    issues = []
    pattern = re.compile(r"[：:；;，,。！？!?]{2,}")
    for t in root.xpath(".//w:t/text()", namespaces=NS):
        if pattern.search(t):
            issues.append(t)
    return issues


def process_docx(
    input_path: Path,
    output_path: Path,
    font: str,
    activity_title: str,
    logo_path: Path | None,
    keep_ppt_images: bool,
    paginate: bool,
    aggressive_keep: bool,
):
    stats = {}
    with TemporaryDirectory() as td:
        temp = Path(td)
        with ZipFile(input_path) as z:
            z.extractall(temp)

        doc_xml = temp / "word" / "document.xml"
        tree = etree.parse(str(doc_xml))
        root = tree.getroot()
        body = root.find("w:body", namespaces=NS)

        set_a4(root)
        normalize_paragraphs(root, font)
        stats["watermarks_removed"] = remove_watermarks(root)
        if not keep_ppt_images:
            stats["intro_images_removed"] = remove_low_readability_intro_images(body)
        ensure_org_chart_title(body, font)
        keep_org_chart_with_image(body)
        stats.update(remove_click_prompts_and_empty_score_labels(body))
        set_table_basics(root, aggressive_keep)
        stats["numeric_prefixes_cleaned"] = clean_numeric_prefixes(root)
        if paginate:
            stats["page_breaks_inserted"] = apply_pagination(body)
        keep_org_chart_with_image(body)
        stats["suspicious_punctuation"] = collect_suspicious_punctuation(root)[:20]

        ensure_header_footer(temp, root, font, activity_title, logo_path)
        tree.write(str(doc_xml), xml_declaration=True, encoding="UTF-8", standalone=False)

        for part in list((temp / "word").glob("header*.xml")) + list((temp / "word").glob("footer*.xml")):
            part_tree = etree.parse(str(part))
            part_root = part_tree.getroot()
            normalize_paragraphs(part_root, font)
            stats["watermarks_removed"] += remove_watermarks(part_root)
            part_tree.write(str(part), xml_declaration=True, encoding="UTF-8", standalone=False)

        normalize_styles(temp, font)

        output_path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output_path, "w", ZIP_DEFLATED) as out:
            for file in temp.rglob("*"):
                if file.is_file():
                    out.write(file, file.relative_to(temp).as_posix())
    return stats


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--font", default="Blue Sky Noto Light")
    parser.add_argument("--activity-title", default="摇光计划-能源 BO 赋能模拟舱")
    parser.add_argument("--logo", type=Path)
    parser.add_argument("--keep-ppt-images", action="store_true")
    parser.add_argument("--no-pagination", action="store_true")
    parser.add_argument("--aggressive-table-keep", action="store_true")
    args = parser.parse_args()

    stats = process_docx(
        args.input,
        args.out,
        args.font,
        args.activity_title,
        args.logo,
        args.keep_ppt_images,
        not args.no_pagination,
        args.aggressive_table_keep,
    )
    print(f"wrote {args.out}")
    for key, value in stats.items():
        if key == "suspicious_punctuation" and value:
            print("suspicious_punctuation_found:")
            for item in value:
                print(f"- {item[:160]}")
        else:
            print(f"{key}={value}")


if __name__ == "__main__":
    main()
