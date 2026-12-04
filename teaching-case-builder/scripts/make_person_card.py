#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""人物信息图卡片生成器。

把「一张人像 + 一组描述字段」合成为教学案例里的人物卡片（左图右卡片版式）。

用法：
    python3 make_person_card.py card.json
    python3 make_person_card.py --batch cards.json      # {"cards": [card, card, ...]}

card.json 字段：
{
  "out": "out/char_linche.png",
  "photo": "assets/linche.png",          # 可选；缺省时照片位留浅色占位框
  "name": "林澈",
  "tag": "（主人公）",                    # 可选，姓名后的浅灰小字
  "fields": [["年龄", "35 岁"], ["角色", "一线店长"], ["工作地点", "上海星河中心店"]],
  "org": "销售集群—销售事业部—区域销售管理部—华东一区—上海星河中心店",
  "position": "星河中心店店长",
  "style": ["一线冲出来的店长，执行力强，目标感强", "..."],
  "challenge": ["客户卡在哪一步、竞品强在哪一点、订单为什么推进不下去？", "...", "..."],
  "accent": "#C4562A"                    # 可选，默认暖橙
}
"""

import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- 画布与配色
W, H = 1600, 1067
M = 40                       # 外边距
PHOTO_BOX = (M, M, 600, 760)  # 照片区 (left, top, right, bottom)
COL_X0, COL_X1 = 660, 1560

CREAM = "#FBF6F0"
INK = "#1B1B1B"
GREY = "#6E6E6E"
LINE = "#E7DED3"
BORDER = "#EADFD4"

FONT_CANDIDATES = {
    True: [
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 1),
        ("/System/Library/Fonts/STHeiti Medium.ttc", 0),
        ("/System/Library/Fonts/PingFang.ttc", 4),
        ("C:/Windows/Fonts/msyhbd.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ],
    False: [
        ("/System/Library/Fonts/Hiragino Sans GB.ttc", 0),
        ("/System/Library/Fonts/PingFang.ttc", 2),
        ("C:/Windows/Fonts/msyh.ttc", 0),
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc", 0),
        ("/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc", 0),
    ],
}

_font_cache = {}


def font(size, bold=False):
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


def hexrgb(c, alpha=255):
    c = c.lstrip("#")
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), alpha)


def tint(c, ratio):
    """把颜色按 ratio 向白色靠拢，得到浅色底。"""
    r, g, b, _ = hexrgb(c)
    return (int(r + (255 - r) * ratio), int(g + (255 - g) * ratio), int(b + (255 - b) * ratio))


def measure(draw, text, size, max_w, line_gap=1.5):
    f = font(size)
    return len(wrap(draw, text, f, max_w)) * int(size * line_gap)


def rounded(draw, box, radius, fill=None, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def text_w(draw, s, f):
    return draw.textlength(s, font=f)


def wrap(draw, text, f, max_w):
    """按字宽换行，中文按字符、英文按词。"""
    lines, cur = [], ""
    for ch in text:
        if ch == "\n":
            lines.append(cur)
            cur = ""
            continue
        trial = cur + ch
        if text_w(draw, trial, f) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def draw_block(draw, text, box, size, bold=False, color=INK, align="left",
               line_gap=1.55, max_lines=None, min_size=13):
    """在 box 内自动换行绘制文本，超出高度时逐级缩字号。"""
    x, y, w, h = box
    s = size
    while True:
        f = font(s, bold)
        lh = int(s * line_gap)
        lines = wrap(draw, text, f, w)
        if (len(lines) * lh <= h or s <= min_size):
            break
        s -= 1
    if max_lines:
        lines = lines[:max_lines]
    for i, ln in enumerate(lines):
        tw = text_w(draw, ln, f)
        tx = x if align == "left" else (x + (w - tw) / 2 if align == "center" else x + w - tw)
        draw.text((tx, y + i * lh), ln, font=f, fill=color)
    return y + len(lines) * lh


def cover_crop(src, box_w, box_h, upscale=1.0):
    iw, ih = src.size
    target_ratio = box_w / box_h
    src_ratio = iw / ih
    if src_ratio > target_ratio:
        nh = ih
        nw = int(ih * target_ratio)
        src = src.crop(((iw - nw) // 2, 0, (iw + nw) // 2, nh))
    else:
        nw = iw
        nh = int(iw / target_ratio)
        top = int((ih - nh) * 0.35)  # 略微偏上，保留头部
        src = src.crop((0, top, nw, top + nh))
    return src.resize((int(box_w * upscale), int(box_h * upscale)), Image.LANCZOS)


def pill(draw, xy, text, accent, size=21, padx=22, h=46):
    x, y = xy
    f = font(size, True)
    w = int(text_w(draw, text, f)) + padx * 2
    rounded(draw, (x, y, x + w, y + h), 10, fill=accent)
    draw.text((x + padx, y + (h - size) / 2 - 3), text, font=f, fill="white")
    return x + w


def make_card(cfg):
    accent = cfg.get("accent", "#C4562A")
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)

    # ---- 左侧人像 -------------------------------------------------
    bx0, by0, bx1, by1 = PHOTO_BOX
    box_w, box_h = bx1 - bx0, by1 - by0
    photo_path = cfg.get("photo")
    if photo_path and os.path.exists(photo_path):
        src = Image.open(photo_path).convert("RGB")
        photo = cover_crop(src, box_w, box_h, upscale=2).resize((box_w, box_h), Image.LANCZOS)
    else:
        photo = Image.new("RGB", (box_w, box_h), "#EFE9E2")
        pd = ImageDraw.Draw(photo)
        pd.text((box_w // 2 - 60, box_h // 2 - 16), "人物照片", font=font(28, True), fill="#B9AC9E")
    mask = Image.new("L", (box_w, box_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, box_w - 1, box_h - 1), radius=24, fill=255)
    img.paste(photo, (bx0, by0), mask)

    # 姓名 + 标签
    name = cfg.get("name", "")
    name_f = font(46, True)
    d.text((bx0, 792), name, font=name_f, fill=INK)
    nw = text_w(d, name, name_f)
    if cfg.get("tag"):
        d.text((bx0 + nw + 12, 806), cfg["tag"], font=font(24), fill=GREY)

    d.line((bx0, 866, bx1, 866), fill=LINE, width=2)

    # 所属部门 / 岗位
    y = 884
    if cfg.get("org"):
        d.text((bx0, y), "所属部门", font=font(17), fill=GREY)
        y = draw_block(d, cfg["org"], (bx0, y + 26, box_w, 62), 19, color=INK, line_gap=1.5) + 8
    if cfg.get("position"):
        d.text((bx0, y), "岗位", font=font(17), fill=GREY)
        draw_block(d, cfg["position"], (bx0, y + 26, box_w, 34), 19, color=INK)

    # ---- 右中：个人风格 -------------------------------------------
    style_items = cfg.get("style", [])
    inner_w = COL_X1 - COL_X0 - 90
    body_h = sum(measure(d, s, 21, inner_w) + 18 for s in style_items)

    # ---- 右下：当前挑战（先算高度，再统一排版）----------------------
    ch = cfg.get("challenge", [])
    n_ch = len(ch)
    gap_ch = 44
    bw = (COL_X1 - COL_X0 - 48 - gap_ch * (n_ch - 1)) / n_ch if n_ch else 0
    text_h = max([measure(d, t, 19, bw - 36) for t in ch], default=0)
    bh = max(150, text_h + 92)

    s1_h = 210
    s2_h = 104 + body_h + 24
    s3_h = 100 + bh + 30
    available = (H - M) - 40
    leftover = available - (s1_h + s2_h + s3_h)
    gap_v = max(18, min(34, leftover / 2 if leftover > 0 else 18))

    t1 = 40
    t2 = t1 + s1_h + gap_v
    t3 = t2 + s2_h + gap_v

    # 个人信息
    rounded(d, (COL_X0, t1, COL_X1, t1 + s1_h), 20, fill=CREAM)
    pill(d, (COL_X0 + 24, t1 + 24), "个人信息", accent)

    fields = cfg.get("fields", [])[:3]
    if fields:
        n = len(fields)
        span = (COL_X1 - COL_X0 - 48) / n
        for i, (label, value) in enumerate(fields):
            fx = COL_X0 + 24 + i * span
            d.text((fx, t1 + 92), label, font=font(18), fill=GREY)
            draw_block(d, value, (fx, t1 + 126, span - 34, 62), 25, bold=True, color=INK,
                       line_gap=1.35, min_size=16)
            if i:
                d.line((fx - 18, t1 + 98, fx - 18, t1 + s1_h - 34), fill=LINE, width=2)

    # 个人风格
    rounded(d, (COL_X0, t2, COL_X1, t2 + s2_h), 20, fill=CREAM)
    pill(d, (COL_X0 + 24, t2 + 24), "个人风格", accent)
    y = t2 + 104
    for item in style_items:
        d.ellipse((COL_X0 + 30, y + 12, COL_X0 + 38, y + 20), fill=accent)
        y = draw_block(d, item, (COL_X0 + 54, y, inner_w, 120), 21,
                       color=INK, line_gap=1.5) + 18

    # 当前挑战
    if ch:
        rounded(d, (COL_X0, t3, COL_X1, t3 + s3_h), 20, fill=CREAM)
        pill(d, (COL_X0 + 24, t3 + 24), "当前挑战", accent)
        for i, txt in enumerate(ch):
            x0 = COL_X0 + 24 + i * (bw + gap_ch)
            rounded(d, (x0, t3 + 100, x0 + bw, t3 + 100 + bh), 14, fill="white", outline=BORDER, width=2)
            # 序号角标
            d.ellipse((x0 + 18, t3 + 118, x0 + 48, t3 + 148), fill=tint(accent, 0.78))
            d.text((x0 + 28, t3 + 124), str(i + 1), font=font(19, True), fill=accent)
            draw_block(d, txt, (x0 + 20, t3 + 168, bw - 40, bh - 84), 19,
                       color=INK, align="left", line_gap=1.55, min_size=14)
            if i < n_ch - 1:
                ax = x0 + bw + 8
                ay = t3 + 100 + bh / 2
                d.line((ax, ay, ax + gap_ch - 22, ay), fill="#B9B0A6", width=3)
                d.polygon([(ax + gap_ch - 22, ay - 7), (ax + gap_ch - 10, ay), (ax + gap_ch - 22, ay + 7)],
                          fill="#B9B0A6")

    out = cfg.get("out")
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
        img.save(out, quality=95)
    return img, out


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    if args[0] == "--batch":
        data = json.load(open(args[1], encoding="utf-8"))
        for c in data.get("cards", []):
            _, out = make_card(c)
            print("saved", out)
        return
    cfg = json.load(open(args[0], encoding="utf-8"))
    _, out = make_card(cfg)
    print("saved", out)


if __name__ == "__main__":
    main()
