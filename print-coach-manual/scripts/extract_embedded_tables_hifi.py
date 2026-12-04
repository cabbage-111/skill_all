#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree
from openpyxl import load_workbook
from openpyxl.cell.cell import MergedCell


FONT = "Blue Sky Noto Light"

NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "o": "urn:schemas-microsoft-com:office:office",
    "v": "urn:schemas-microsoft-com:vml",
}
for key, value in NS.items():
    etree.register_namespace(key, value)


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


def clean_value(value) -> str:
    if value is None or isinstance(value, MergedCell):
        return ""
    text = str(value).replace("\r", "\n")
    text = "\n".join(part.strip() for part in text.split("\n")).strip()
    if text in {"", "/", "／"}:
        return ""
    if text.startswith(("/", "／")) and text[1:].strip().isdigit():
        return text[1:].strip()
    return text


def extract_tables(docx_path: Path):
    tables = []
    with ZipFile(docx_path) as docx:
        names = [n for n in docx.namelist() if n.startswith("word/embeddings/") and n.endswith(".xlsx")]
        names.sort(key=lambda n: int(Path(n).stem.replace("Microsoft_Excel_Worksheet", "")))
        with TemporaryDirectory() as td:
            tmp = Path(td)
            for name in names:
                xlsx_path = tmp / Path(name).name
                xlsx_path.write_bytes(docx.read(name))
                wb = load_workbook(xlsx_path, data_only=True)
                ws = wb.active
                min_row = min_col = 10**9
                max_row = max_col = 0
                for row in ws.iter_rows():
                    for cell in row:
                        if clean_value(cell.value):
                            min_row = min(min_row, cell.row)
                            min_col = min(min_col, cell.column)
                            max_row = max(max_row, cell.row)
                            max_col = max(max_col, cell.column)
                if max_row == 0:
                    tables.append({"rows": [[""]], "merges": []})
                    continue
                rows = [
                    [clean_value(ws.cell(r, c).value) for c in range(min_col, max_col + 1)]
                    for r in range(min_row, max_row + 1)
                ]
                merges = []
                for merged in ws.merged_cells.ranges:
                    if (
                        merged.max_row < min_row
                        or merged.min_row > max_row
                        or merged.max_col < min_col
                        or merged.min_col > max_col
                    ):
                        continue
                    merges.append(
                        {
                            "r1": merged.min_row - min_row,
                            "c1": merged.min_col - min_col,
                            "r2": merged.max_row - min_row,
                            "c2": merged.max_col - min_col,
                        }
                    )
                tables.append({"rows": rows, "merges": merges})
    return tables


def set_run_font(rpr, size: int = 18, bold: bool = False):
    rfonts = child(rpr, "w:rFonts", first=True)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        rfonts.set(qn(attr), FONT)
    for tag in ("w:sz", "w:szCs"):
        child(rpr, tag).set(qn("w:val"), str(size))
    if bold:
        child(rpr, "w:b")
        child(rpr, "w:bCs")


def paragraph(text: str, align: str | None = None, bold: bool = False, size: int = 18):
    p = etree.Element(qn("w:p"))
    ppr = etree.SubElement(p, qn("w:pPr"))
    spacing = etree.SubElement(ppr, qn("w:spacing"))
    spacing.set(qn("w:beforeLines"), "0")
    spacing.set(qn("w:afterLines"), "20")
    spacing.set(qn("w:line"), "330")
    spacing.set(qn("w:lineRule"), "exact")
    if align:
        jc = etree.SubElement(ppr, qn("w:jc"))
        jc.set(qn("w:val"), align)
    r = etree.SubElement(p, qn("w:r"))
    set_run_font(etree.SubElement(r, qn("w:rPr")), size, bold)
    t = etree.SubElement(r, qn("w:t"))
    if text.startswith(" ") or text.endswith(" "):
        t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return p


def is_score_table(data) -> bool:
    joined = "\n".join("\t".join(row) for row in data["rows"])
    return "Leader：" in joined and "Coach：" in joined and ("积极行为" in joined or "综合能力测评" in joined)


def table_widths(data, total: int = 9864):
    cols = max(len(row) for row in data["rows"])
    if is_score_table(data) and cols == 8:
        return [420, 620, 3000, 520, 520, 520, 520, 3744]
    weights = []
    for col in range(cols):
        lengths = [len(row[col]) for row in data["rows"] if col < len(row)]
        max_len = max(lengths or [1])
        avg_len = sum(lengths or [1]) / max(1, len(lengths))
        weights.append(max(1, min(5.5, (max_len * 0.7 + avg_len * 0.3) / 7)))
    minimum = 650 if cols >= 7 else 900 if cols >= 4 else 1600
    widths = [max(minimum, int(total * weight / sum(weights))) for weight in weights]
    scale = total / sum(widths)
    widths = [max(420, int(width * scale)) for width in widths]
    widths[-1] += total - sum(widths)
    return widths


def merge_maps(data):
    starts = {}
    covered = {}
    for merge in data["merges"]:
        r1, c1, r2, c2 = merge["r1"], merge["c1"], merge["r2"], merge["c2"]
        starts[(r1, c1)] = (r2 - r1 + 1, c2 - c1 + 1)
        for row in range(r1, r2 + 1):
            for col in range(c1, c2 + 1):
                if (row, col) != (r1, c1):
                    covered[(row, col)] = (r1, c1)
    return starts, covered


def build_table(data):
    rows = data["rows"]
    cols = max(len(row) for row in rows)
    widths = table_widths(data)
    score = is_score_table(data)
    starts, covered = merge_maps(data)

    tbl = etree.Element(qn("w:tbl"))
    tblpr = etree.SubElement(tbl, qn("w:tblPr"))
    tblw = etree.SubElement(tblpr, qn("w:tblW"))
    tblw.set(qn("w:w"), str(sum(widths)))
    tblw.set(qn("w:type"), "dxa")
    etree.SubElement(tblpr, qn("w:tblLayout")).set(qn("w:type"), "fixed")
    etree.SubElement(tblpr, qn("w:jc")).set(qn("w:val"), "center")
    borders = etree.SubElement(tblpr, qn("w:tblBorders"))
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = etree.SubElement(borders, qn(f"w:{edge}"))
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "8" if score else "6")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), "111111" if score else "8E99A8")
    margins = etree.SubElement(tblpr, qn("w:tblCellMar"))
    for side, value in (("top", 100), ("left", 110), ("bottom", 100), ("right", 110)):
        margin = etree.SubElement(margins, qn(f"w:{side}"))
        margin.set(qn("w:w"), str(value))
        margin.set(qn("w:type"), "dxa")
    grid = etree.SubElement(tbl, qn("w:tblGrid"))
    for width in widths:
        etree.SubElement(grid, qn("w:gridCol")).set(qn("w:w"), str(width))

    for row_index, row in enumerate(rows):
        tr = etree.SubElement(tbl, qn("w:tr"))
        trpr = etree.SubElement(tr, qn("w:trPr"))
        etree.SubElement(trpr, qn("w:cantSplit"))
        if row_index == 0 and len(rows) > 8:
            etree.SubElement(trpr, qn("w:tblHeader"))
        col = 0
        while col < cols:
            if (row_index, col) in covered:
                start_row, start_col = covered[(row_index, col)]
                span_rows, span_cols = starts[(start_row, start_col)]
                if col == start_col and span_rows > 1:
                    tc = etree.SubElement(tr, qn("w:tc"))
                    tcpr = etree.SubElement(tc, qn("w:tcPr"))
                    tcw = etree.SubElement(tcpr, qn("w:tcW"))
                    tcw.set(qn("w:w"), str(sum(widths[col : col + span_cols])))
                    tcw.set(qn("w:type"), "dxa")
                    if span_cols > 1:
                        etree.SubElement(tcpr, qn("w:gridSpan")).set(qn("w:val"), str(span_cols))
                    etree.SubElement(tcpr, qn("w:vMerge"))
                    child(tcpr, "w:vAlign").set(qn("w:val"), "center")
                    tc.append(paragraph(""))
                    col += span_cols
                    continue
                col += 1
                continue

            span_rows, span_cols = starts.get((row_index, col), (1, 1))
            tc = etree.SubElement(tr, qn("w:tc"))
            tcpr = etree.SubElement(tc, qn("w:tcPr"))
            tcw = etree.SubElement(tcpr, qn("w:tcW"))
            tcw.set(qn("w:w"), str(sum(widths[col : col + span_cols])))
            tcw.set(qn("w:type"), "dxa")
            if span_cols > 1:
                etree.SubElement(tcpr, qn("w:gridSpan")).set(qn("w:val"), str(span_cols))
            if span_rows > 1:
                etree.SubElement(tcpr, qn("w:vMerge")).set(qn("w:val"), "restart")
            child(tcpr, "w:vAlign").set(qn("w:val"), "center")
            if score:
                if row_index <= 2:
                    child(tcpr, "w:shd").set(qn("w:fill"), "D7F0F2")
                elif col <= 1:
                    child(tcpr, "w:shd").set(qn("w:fill"), "9ED4D8")
            elif row_index == 0:
                child(tcpr, "w:shd").set(qn("w:fill"), "EAF0F8")
            value = row[col] if col < len(row) else ""
            align = "center" if score and (col <= 1 or 3 <= col <= 6) else ("center" if len(value) <= 12 else "left")
            tc.append(paragraph(value, align, bold=(row_index == 0), size=17 if score else 18))
            col += span_cols
    return tbl


def remove_watermarks(root) -> int:
    count = 0
    for shape in list(root.xpath(".//v:shape[contains(@id, 'Watermark') or contains(@id, 'watermark')]", namespaces=NS)):
        shape.getparent().remove(shape)
        count += 1
    return count


def replace_ole(root, relmap, data_tables) -> int:
    replaced = 0
    for obj in root.xpath(".//o:OLEObject", namespaces=NS):
        rid = obj.get(qn("r:id"))
        target = relmap.get(rid, "")
        if not target.startswith("embeddings/Microsoft_Excel_Worksheet"):
            continue
        index = int(Path(target).stem.replace("Microsoft_Excel_Worksheet", "")) - 1
        para = obj
        while para is not None and para.tag != qn("w:p"):
            para = para.getparent()
        if para is None:
            continue
        parent = para.getparent()
        position = parent.index(para)
        parent.insert(position, build_table(data_tables[index]))
        parent.remove(para)
        replaced += 1
    return replaced


def remove_click_paragraphs(root) -> int:
    removed = 0
    for para in list(root.xpath(".//w:body/w:p", namespaces=NS)):
        if "点击图片可查看完整电子表格" in "".join(para.xpath(".//w:t/text()", namespaces=NS)):
            para.getparent().remove(para)
            removed += 1
    return removed


def process(input_path: Path, output_path: Path):
    tables = extract_tables(input_path)
    with TemporaryDirectory() as td:
        temp = Path(td)
        with ZipFile(input_path) as docx:
            docx.extractall(temp)
        rels_tree = etree.parse(str(temp / "word" / "_rels" / "document.xml.rels"))
        relmap = {rel.get("Id"): rel.get("Target") for rel in rels_tree.getroot()}
        doc_path = temp / "word" / "document.xml"
        tree = etree.parse(str(doc_path))
        root = tree.getroot()
        replaced = replace_ole(root, relmap, tables)
        removed_click = remove_click_paragraphs(root)
        tree.write(str(doc_path), xml_declaration=True, encoding="UTF-8", standalone=False)
        removed_wm = 0
        for part in (temp / "word").glob("header*.xml"):
            part_tree = etree.parse(str(part))
            removed_wm += remove_watermarks(part_tree.getroot())
            part_tree.write(str(part), xml_declaration=True, encoding="UTF-8", standalone=False)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output_path, "w", ZIP_DEFLATED) as out:
            for file in temp.rglob("*"):
                if file.is_file():
                    out.write(file, file.relative_to(temp).as_posix())
    return {
        "embedded_tables_found": len(tables),
        "replaced_ole": replaced,
        "removed_click_paragraphs": removed_click,
        "removed_watermarks": removed_wm,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    stats = process(args.input, args.out)
    print(f"wrote {args.out}")
    for key, value in stats.items():
        print(f"{key}={value}")


if __name__ == "__main__":
    main()
