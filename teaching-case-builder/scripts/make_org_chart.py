#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""组织架构图生成器。

按树形 JSON 画一张架构图（文字精确可控，不会出现 AI 生图的中文乱码）。

用法：
    python3 make_org_chart.py org.json

org.json：
{
  "out": "out/org.png",
  "root": "曜行新能源汽车集团",
  "children": [
    {"name": "生产集群"},
    {"name": "销售集群", "style": "solid", "children": [
        {"name": "销售事业部", "children": [ ... ]},
        {"name": "补能事业部"}
    ]},
    {"name": "职能集群", "style": "gray", "children": [ ... ]}
  ]
}

node.style: "light"（浅蓝，默认）/ "solid"（深蓝实心，强调主线）/ "gray"（灰色，辅助分支）
"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

NAVY = "#0B3B8C"
LIGHT_FILL = "#DCE7F8"
LIGHT_BORDER = "#2A57A8"
GRAY_FILL = "#F3F3F4"
GRAY_BORDER = "#8C8C8C"
INK = "#101010"

TARGET_W = 1600      # 输出画布宽度
MARGIN = 40
CHARS_PER_LINE = 5.0  # 每行大约字数上限（按字号换算），超出均衡换行
LEVEL_GAP = 78
H_GAP = 20

FONT_CANDIDATES = {
    True: [
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 1),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
        ("/System/Library/Fonts/PingFang.ttc", 4),
        ("C:/Windows/Fonts/msyhbd.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
    ],
    False: [
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
        ("C:/Windows/Fonts/msyh.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
    ],
}

_font_cache = {}


def font(size, bold=True):
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    for path, idx in FONT_CANDIDATES[bold]:
        if os.path.exists(path):
            try:
                f = ImageFont.truetype(path, size, index=idx)
                _font_cache[key] = f
                return f
            except Exception:
                continue
    f = ImageFont.load_default()
    _font_cache[key] = f
    return f


def balanced_lines(draw, text, f, max_w):
    """优先一行；一行放不下时按最均衡的字符位置分两行。"""
    if draw.textlength(text, font=f) <= max_w:
        return [text]
    best, best_w = None, 1e9
    for i in range(1, len(text)):
        a, b = text[:i], text[i:]
        if draw.textlength(a, font=f) > max_w or draw.textlength(b, font=f) > max_w:
            continue
        score = abs(draw.textlength(a, font=f) - draw.textlength(b, font=f))
        if len(a) < len(b):
            score += 4  # 同等宽度时让前一行略长，断行更自然
        if score < best_w:
            best, best_w = [a, b], score
    return best or [text]


def build_layout(node, depth, size, draw):
    f = font(size, True)
    # 根节点尽量一行；其余节点每行约 CHARS_PER_LINE 字，超出均衡折成两行
    max_text_w = 9999 if depth == 0 else max(110, int(size * CHARS_PER_LINE))
    lines = balanced_lines(draw, node["name"], f, max_text_w)
    tw = max(draw.textlength(l, font=f) for l in lines)
    nw = int(tw) + (72 if depth == 0 else 50)
    node["_lines"] = lines
    node["_w"] = max(nw, 132 if depth else 200)
    node["_h"] = max(60, int(len(lines) * size * 1.36) + 24)
    kids = node.get("children") or []
    if not kids:
        node["_sw"] = node["_w"]
        node["_kids"] = []
        return node["_sw"]
    for k in kids:
        build_layout(k, depth + 1, size, draw)
    total = sum(k["_sw"] for k in kids) + H_GAP * (len(kids) - 1)
    node["_sw"] = max(node["_w"], total)
    node["_kids"] = kids
    return node["_sw"]


depth_heights = []


def walk_depth(node, depth):
    while len(depth_heights) <= depth:
        depth_heights.append(0)
    depth_heights[depth] = max(depth_heights[depth], node.get("_h", 60))
    for k in (node.get("children") or []):
        walk_depth(k, depth + 1)


def place(node, left, depth, pos, edges):
    cx = left + node["_sw"] / 2
    y = 0 if depth == 0 else sum(depth_heights[:depth]) + LEVEL_GAP * depth
    h = depth_heights[depth]
    pos[id(node)] = {"cx": cx, "y": y, "w": node["_w"], "h": h}
    kids = node.get("_kids") or []
    if not kids:
        return
    total = sum(k["_sw"] for k in kids) + H_GAP * (len(kids) - 1)
    x = left + (node["_sw"] - total) / 2
    edges[id(node)] = []
    for k in kids:
        place(k, x, depth + 1, pos, edges)
        edges[id(node)].append(pos[id(k)]["cx"])
        x += k["_sw"] + H_GAP


def render(cfg):
    root = {"name": cfg["root"], "style": cfg.get("style", "solid"),
            "children": cfg.get("children", [])}

    depth_heights.clear()
    walk_depth(root, 0)

    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    text_size = 20
    for size in (30, 28, 26, 24, 22):
        build_layout(root, 0, size, probe)
        text_size = size
        if root["_sw"] + MARGIN * 2 <= TARGET_W + 40:
            break

    pos, edges = {}, {}
    place(root, 0, 0, pos, edges)

    max_depth = len(depth_heights) - 1
    content_w = root["_sw"]
    content_h = sum(depth_heights[:max_depth + 1]) + LEVEL_GAP * max_depth

    ss = 2
    W = max(TARGET_W, int(content_w) + MARGIN * 2)
    H = int(content_h) + MARGIN * 2
    img = Image.new("RGB", (W * ss, H * ss), "white")
    d = ImageDraw.Draw(img)
    pad_left = (W - content_w) / 2

    def box_style(node):
        s = node.get("style", "light")
        if s == "solid":
            return NAVY, NAVY, "white"
        if s == "gray":
            return GRAY_FILL, GRAY_BORDER, INK
        return LIGHT_FILL, LIGHT_BORDER, NAVY

    def walk(node):
        p = pos[id(node)]
        fill, border, fg = box_style(node)
        x0 = (pad_left + p["cx"] - p["w"] / 2 + MARGIN) * ss
        x1 = (pad_left + p["cx"] + p["w"] / 2 + MARGIN) * ss
        y0 = (p["y"] + MARGIN) * ss
        y1 = (p["y"] + p["h"] + MARGIN) * ss
        d.rounded_rectangle((x0, y0, x1, y1), radius=3 * ss, fill=fill,
                            outline=border, width=2 * ss)
        f = font(text_size * ss, True)
        lh = int(text_size * ss * 1.34)
        ty = (y0 + y1) / 2 - len(node["_lines"]) * lh / 2 + 2
        for i, ln in enumerate(node["_lines"]):
            tw = d.textlength(ln, font=f)
            d.text(((x0 + x1) / 2 - tw / 2, ty + i * lh), ln, font=f, fill=fg)

        kids = node.get("_kids") or []
        if kids:
            cx = (pad_left + p["cx"] + MARGIN) * ss
            bus_y = (p["y"] + p["h"] + LEVEL_GAP / 2 + MARGIN) * ss
            d.line((cx, y1, cx, bus_y), fill=border, width=2 * ss)
            xs = [(pad_left + x + MARGIN) * ss for x in edges[id(node)]]
            d.line((min(xs), bus_y, max(xs), bus_y), fill=border, width=2 * ss)
            for xx, k in zip(xs, kids):
                d.line((xx, bus_y, xx, (pos[id(k)]["y"] + MARGIN) * ss),
                       fill=border, width=2 * ss)
            for k in kids:
                walk(k)

    walk(root)
    img = img.resize((W, H), Image.LANCZOS)

    out = cfg.get("out")
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
        img.save(out, quality=95)
        print(f"saved {out}  ({W}x{H}, font {text_size}px, {max_depth + 1} levels)")
    return img, out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    cfg = json.load(open(sys.argv[1], encoding="utf-8"))
    render(cfg)


if __name__ == "__main__":
    main()
