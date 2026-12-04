#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validate_design.py — 教学形式设计的编排校验器 + 教学设计表生成器

纯标准库实现，无需安装依赖。

用法:
    python validate_design.py design.json
    python validate_design.py design.json --emit-table
    python validate_design.py design.json --lang en
    python validate_design.py --schema      # 打印输入 JSON 结构
    python validate_design.py --formats     # 打印内置形式登记表

退出码: 0 = 无 error（可有 warning）; 1 = 存在 error; 2 = 输入/解析失败

输入 JSON 结构:
{
  "course": {
    "title": "课程名",
    "course_type": "leadership",     // general | leadership | rnd
    "total_minutes": 120,            // 承诺总时长（含休息）
    "buffer_minutes": 10             // 可选：机动时间
  },
  "blocks": [
    {
      "id": "M1",
      "title": "开场：一个真实困境",
      "minutes": 10,
      "formats": [ {"id": "E6", "minutes": 6}, {"id": "H1", "minutes": 4} ],
      // formats 也接受字符串: "E6(6)+H1(4)" 或 ["E6","H1"]（未标注时长则按剩余时长均分）
      "objective_level": "态度",       // L1..L6 / 记忆 / 理解 / 应用 / 分析 / 评价 / 创造 / 态度
      "output": "现场投票分布",         // 产出物；休息块可为 "-"
      "type": "content",               // content | break
      "start": "00:00"                 // 可选；给了就校验时间连续性
    }
  ]
}
"""

import argparse
import json
import re
import sys

# ---------------------------------------------------------------- 形式登记表
# id: (名称, 族, 建议最短分钟, 建议最长分钟)
REGISTRY = {
    "A1": ("精讲 Mini-Lecture", "A", 5, 15),
    "A2": ("视频 / 微课", "A", 3, None),
    "A3": ("演示示范 Demo", "A", 10, None),
    "A4": ("嘉宾分享", "A", 15, None),
    "A5": ("故事叙事", "A", 5, None),
    "A6": ("翻转预习 / 导读", "A", 5, None),
    "B1": ("个人反思书写", "B", 3, None),
    "B2": ("静默阅读 + 标注", "B", 8, None),
    "B3": ("自我测评", "B", 5, None),
    "B4": ("苏格拉底追问", "B", 5, None),
    "B5": ("学习日志", "B", 3, None),
    "C1": ("小组讨论", "C", 8, None),
    "C2": ("鱼缸讨论 Fishbowl", "C", 20, None),
    "C3": ("世界咖啡 World Café", "C", 40, None),
    "C4": ("默写式头脑风暴 Brainwriting", "C", 12, None),
    "C5": ("六顶思考帽", "C", 30, None),
    "C6": ("立场辩论 / 立场互换", "C", 25, None),
    "C7": ("同伴访谈", "C", 10, None),
    "D1": ("案例研讨", "D", 25, None),
    "D2": ("两难困境决策", "D", 25, None),
    "D3": ("视频案例分析", "D", 20, None),
    "D4": ("失败案例复盘", "D", 30, None),
    "D5": ("情境判断测验 SJT", "D", 15, None),
    "E1": ("角色扮演", "E", 25, None),
    "E2": ("情境模拟", "E", 40, None),
    "E3": ("沙盘 / 商业模拟", "E", 90, None),
    "E4": ("游戏化竞赛", "E", 15, None),
    "E5": ("即兴剧场", "E", 20, None),
    "E6": ("破冰 / 能量活动", "E", 5, None),
    "F1": ("三步演练（讲–示–练）", "F", 20, None),
    "F2": ("三人小组轮转演练", "F", 30, None),
    "F3": ("实战任务 / 现场实操", "F", 45, None),
    "F4": ("微练习 Micro-practice", "F", 3, None),
    "F5": ("相互教练 Peer Coaching", "F", 30, None),
    "G1": ("结构化工作坊", "G", 50, None),
    "G2": ("行动学习 Action Learning", "G", 90, None),
    "G3": ("共识工作坊（收敛式）", "G", 45, None),
    "G4": ("KJ 法 / 亲和图归并", "G", 20, None),
    "G5": ("个人行动计划", "G", 10, None),
    "G6": ("学习契约 / 搭档承诺", "G", 10, None),
    "G7": ("复盘 AAR", "G", 20, None),
    "H1": ("实时投票 / Quiz", "H", 3, None),
    "H2": ("闯关测验", "H", 10, None),
    "H3": ("角色模拟考核", "H", 15, None),
    "H4": ("360 / 反馈解读", "H", 30, None),
}

FAMILY_NAME = {
    "A": "传递", "B": "思考", "C": "对话", "D": "案例",
    "E": "体验", "F": "演练", "G": "共创迁移", "H": "测评",
}

# 非互动族（学员处于接收状态）
NON_INTERACTIVE = {"A"}

LEVEL_ALIAS = {
    "记忆": "L1", "理解": "L2", "应用": "L3", "分析": "L4", "评价": "L5", "创造": "L6",
    "态度": "ATT", "情感": "ATT",
}
HIGH_LEVELS = {"L4", "L5", "L6"}
LOW_LEVELS = {"L1", "L2"}
CLOSING_FORMATS = {"G5", "G6", "G7"}

# 课程类型基线（讲授上限占比、互动下限占比）
TYPE_BASELINE = {
    "general":    {"lecture_max": 0.40, "interaction_min": 0.60, "label": "通用企业内训"},
    "leadership": {"lecture_max": 0.20, "interaction_min": 0.70, "label": "管理 / 领导力类"},
    "rnd":        {"lecture_max": 0.25, "interaction_min": 0.70, "label": "产研 / 业务素养类"},
}

MAX_SINGLE_LECTURE = 15      # 单段讲授上限（分钟）
MAX_SILENT_RUN = 20          # 连续无学员动作上限（分钟）
SOLO_BLOCK_MAX_RATIO = 0.15  # 单一模块占全课时长上限（开场过长判据用）
BREAK_TRIGGER = 90           # 超过多少分钟必须安排休息


# ---------------------------------------------------------------- 工具函数
def parse_segment(seg):
    """解析 'A1 精讲(12)' → {'id':'A1','minutes':12}；无时长返回 None。"""
    seg = seg.strip()
    m = re.search(r"([A-Ha-h]\d{1,2})", seg)
    if not m:
        return None
    fid = m.group(1).upper()
    mm = re.search(r"[（(]\s*(\d+)\s*[）)]", seg)
    return {"id": fid, "minutes": int(mm.group(1)) if mm else None}


def normalize_formats(raw, block_minutes):
    """把多种写法统一成 [{'id','minutes'}]，并按块时长补齐缺失的分钟数。"""
    items = []
    if raw is None:
        return items
    if isinstance(raw, (str, dict)):
        raw = [raw]
    for it in raw:
        if isinstance(it, str):
            for part in re.split(r"[+＋]", it):
                if part.strip():
                    p = parse_segment(part)
                    if p:
                        items.append(p)
        elif isinstance(it, dict):
            fid = str(it.get("id", "")).strip().upper()
            if not fid:
                continue
            mins = it.get("minutes")
            try:
                mins = int(mins) if mins is not None else None
            except (TypeError, ValueError):
                mins = None
            items.append({"id": fid, "minutes": mins})

    known = sum(i["minutes"] for i in items if i["minutes"])
    missing = [i for i in items if not i["minutes"]]
    if missing:
        remaining = block_minutes - known
        if remaining <= 0:
            remaining = block_minutes
        share = remaining / len(missing)
        for i in missing:
            i["minutes"] = share
    return items


def norm_level(raw):
    s = str(raw or "").strip()
    m = re.search(r"\bL([1-6])\b", s, re.IGNORECASE)
    if m:
        return "L" + m.group(1)
    for k, v in LEVEL_ALIAS.items():
        if k in s:
            return v
    return ""


def fmt_hhmm(total_minutes):
    total_minutes = int(round(total_minutes))
    return "%02d:%02d" % (total_minutes // 60, total_minutes % 60)


def pct(x):
    return "%.0f%%" % (x * 100)


class Report:
    def __init__(self):
        self.errors = []
        self.warnings = []
        self.infos = []

    def error(self, code, msg):
        self.errors.append((code, msg))

    def warn(self, code, msg):
        self.warnings.append((code, msg))

    def info(self, code, msg):
        self.infos.append((code, msg))


# ---------------------------------------------------------------- 校验主体
def validate(data, lang="zh"):
    rep = Report()
    course = data.get("course") or {}
    raw_blocks = data.get("blocks") or []

    if not raw_blocks:
        rep.error("E000", "blocks 为空，没有可校验的模块。")
        return rep, None

    total = course.get("total_minutes")
    try:
        total = float(total)
    except (TypeError, ValueError):
        rep.error("E001", "course.total_minutes 缺失或不是数字。")
        return rep, None

    ctype = str(course.get("course_type") or "general").strip().lower()
    if ctype not in TYPE_BASELINE:
        rep.warn("W001", "course_type '%s' 未知，按 general 处理。" % ctype)
        ctype = "general"
    baseline = TYPE_BASELINE[ctype]

    # ---- 逐块规范化
    blocks = []
    for idx, b in enumerate(raw_blocks, 1):
        if not isinstance(b, dict):
            rep.error("E010", "第 %d 个 block 不是对象，已跳过。" % idx)
            continue
        bid = str(b.get("id") or ("M%d" % idx)).strip()
        title = str(b.get("title") or "").strip()
        try:
            minutes = float(b.get("minutes") or 0)
        except (TypeError, ValueError):
            minutes = 0
        btype = str(b.get("type") or "").strip().lower()
        if not btype:
            btype = "break" if re.search(r"休息|茶歇|午休|break", title, re.I) else "content"

        blk = {
            "id": bid, "title": title, "minutes": minutes, "type": btype,
            "objective_level": norm_level(b.get("objective_level")),
            "raw_level": b.get("objective_level"),
            "output": str(b.get("output") or "").strip(),
            "start_raw": b.get("start"),
            "formats": [],
        }
        if btype == "content":
            blk["formats"] = normalize_formats(b.get("formats"), minutes)
        blk["families"] = sorted({REGISTRY[f["id"]][1] for f in blk["formats"] if f["id"] in REGISTRY})
        blocks.append(blk)

    if not blocks:
        rep.error("E011", "没有任何有效模块。")
        return rep, None

    # ---- 未知形式编号
    for b in blocks:
        for f in b["formats"]:
            if f["id"] not in REGISTRY:
                rep.error("E020", "模块 %s 使用了未登记的形式编号 '%s'。" % (b["id"], f["id"]))

    # ---- 模块粒度
    for b in blocks:
        if b["minutes"] <= 0:
            rep.error("E030", "模块 %s 的时长缺失或为 0。" % b["id"])
        elif abs(b["minutes"] / 5 - round(b["minutes"] / 5)) > 1e-6:
            rep.warn("W030", "模块 %s 时长 %.0f min 不是 5 的倍数，现场不便执行。" % (b["id"], b["minutes"]))

    # ---- 字段完整性
    for b in blocks:
        if b["type"] != "content":
            continue
        if not b["formats"]:
            rep.error("E040", "模块 %s 未指定教学形式。" % b["id"])
        if not b["objective_level"]:
            rep.warn("W040", "模块 %s 未标注学习目标层级，无法判断形式与目标是否匹配。" % b["id"])
        if not b["output"] or b["output"] in ("-", "—", "－", "无", "なし"):
            rep.error("E041", "模块 %s 没有产出物。没有可见产出的活动等于聊天。" % b["id"])
        if not b["title"]:
            rep.warn("W041", "模块 %s 缺少模块名。" % b["id"])

    # ---- 时间合计（机动时间属于总时长的一部分）
    actual = sum(b["minutes"] for b in blocks)
    buf = course.get("buffer_minutes") or 0
    try:
        buf = float(buf)
    except (TypeError, ValueError):
        rep.warn("W152", "course.buffer_minutes 不是数字，已忽略。")
        buf = 0.0
    allocated = actual + buf
    diff = allocated - total
    tolerance = max(5.0, total * 0.05)
    if abs(diff) > tolerance:
        rep.error("E050", "已排 %.0f min + 机动 %.0f min = %.0f min，与承诺时长 %.0f min 相差 %.0f min，"
                  "超出容差（±%.0f min）。" % (actual, buf, allocated, total, diff, tolerance))
    elif abs(diff) > 0:
        rep.info("I050", "已排 %.0f min + 机动 %.0f min，与承诺时长相差 %.0f min。" % (actual, buf, diff))

    # ---- 时间连续性（给了 start 才校验）
    if all(b["start_raw"] for b in blocks):
        clock = 0.0
        for b in blocks:
            want = fmt_hhmm(clock)
            got = str(b["start_raw"]).strip()
            if got != want:
                rep.warn("W051", "模块 %s 的 start '%s' 与推算值 '%s' 不一致。" % (b["id"], got, want))
            clock += b["minutes"]

    # ---- 休息
    breaks = [b for b in blocks if b["type"] == "break"]
    if total > BREAK_TRIGGER and not breaks:
        rep.warn("W060", "课程 %.0f min 超过 %d min 却未安排正式休息（写在时间表里的那种）。" % (total, BREAK_TRIGGER))
    run = 0.0
    for b in blocks:
        if b["type"] == "break":
            run = 0.0
            continue
        run += b["minutes"]
        if run > BREAK_TRIGGER:
            rep.error("E061", "模块 %s 之前已连续授课超过 %d min 未安排休息。" % (b["id"], BREAK_TRIGGER))
            run = 0.0

    # ---- 讲授占比
    segs = []
    for b in blocks:
        for f in b["formats"]:
            fam = REGISTRY.get(f["id"], ("", "?"))[1]
            segs.append({"block": b["id"], "id": f["id"], "minutes": float(f["minutes"] or 0), "family": fam})

    lecture = sum(s["minutes"] for s in segs if s["family"] in NON_INTERACTIVE)
    ratio = lecture / total if total else 0
    if ratio > baseline["lecture_max"]:
        rep.error("E070", "讲授占比 %s 超过 %s（%s）上限 %s。"
                  % (pct(ratio), baseline["label"], ctype, pct(baseline["lecture_max"])))
    interaction = sum(s["minutes"] for s in segs if s["family"] not in NON_INTERACTIVE and s["family"] != "?")
    iratio = interaction / total if total else 0
    if iratio < baseline["interaction_min"] and not any(c == "E070" for c, _ in rep.errors):
        rep.warn("W071", "互动+演练占比 %s 低于 %s 的基线下限 %s。"
                 % (pct(iratio), baseline["label"], pct(baseline["interaction_min"])))

    # ---- 单段讲授上限
    for s in segs:
        if s["family"] == "A" and s["minutes"] > MAX_SINGLE_LECTURE:
            rep.error("E080", "模块 %s 的 %s 单段讲授 %.0f min 超过 %d min 上限，学员注意力会断崖。"
                      % (s["block"], s["id"], s["minutes"], MAX_SINGLE_LECTURE))

    # ---- 连续无学员动作
    silent = 0.0
    worst = None
    since = None
    for s in segs:
        if s["family"] in NON_INTERACTIVE:
            if silent == 0:
                since = s["block"]
            silent += s["minutes"]
            if silent > MAX_SILENT_RUN:
                worst = (since, silent)
        else:
            silent = 0.0
            since = None
    if worst:
        rep.error("E090", "从模块 %s 起连续 %.0f min 没有学员动作，超过 %d min 上限。"
                  % (worst[0], worst[1], MAX_SILENT_RUN))

    # ---- 形式多样性
    ids = {s["id"] for s in segs}
    fams = {s["family"] for s in segs}
    if len(ids) < 5:
        rep.warn("W100", "全课只用了 %d 种教学形式（建议 ≥ 5 种）：%s。" % (len(ids), "、".join(sorted(ids))))
    if len(fams) < 4:
        rep.warn("W101", "全课只覆盖 %d 个形式族（建议 ≥ 4 族）：%s。"
                 % (len(fams), "、".join(FAMILY_NAME.get(x, x) for x in sorted(fams))))

    # ---- 连续同形式 / 连续同族
    content_blocks = [b for b in blocks if b["type"] == "content"]
    run_ids = []
    run_fams = []
    for b in content_blocks:
        key = tuple(sorted({f["id"] for f in b["formats"]}))
        if run_ids and run_ids[-1]["key"] == key:
            run_ids[-1]["n"] += 1
            run_ids[-1]["blocks"].append(b["id"])
        else:
            run_ids.append({"key": key, "n": 1, "blocks": [b["id"]]})
        famkey = tuple(b["families"])
        if run_fams and run_fams[-1]["key"] == famkey:
            run_fams[-1]["n"] += 1
            run_fams[-1]["blocks"].append(b["id"])
        else:
            run_fams.append({"key": famkey, "n": 1, "blocks": [b["id"]]})

    for r in run_ids:
        if r["n"] >= 3:
            rep.warn("W110", "模块 %s 连续 %d 次使用同一形式组合，学员会疲劳。"
                     % ("、".join(r["blocks"]), r["n"]))
    for r in run_fams:
        if r["n"] >= 3:
            rep.warn("W111", "模块 %s 连续 %d 个模块属于同一形式族（%s）。"
                     % ("、".join(r["blocks"]), r["n"],
                        "、".join(FAMILY_NAME.get(x, x) for x in r["key"])))

    # ---- 活动时长下限
    for s in segs:
        info = REGISTRY.get(s["id"])
        if not info:
            continue
        lo = info[2]
        if s["minutes"] + 1e-6 < lo:
            rep.warn("W120", "模块 %s 的 %s（%s）只有 %.0f min，低于该形式的有效下限 %d min。"
                     % (s["block"], s["id"], info[0], s["minutes"], lo))

    # ---- 目标层级与形式匹配
    for b in content_blocks:
        lv = b["objective_level"]
        if not lv or not b["families"]:
            continue
        if lv in HIGH_LEVELS and set(b["families"]) <= {"A"}:
            rep.warn("W130", "模块 %s 的目标层级是 %s（分析/评价/创造），却只用了讲授类形式，属于典型错配。"
                     % (b["id"], lv))
        if lv in LOW_LEVELS and set(b["families"]) <= {"E", "G"}:
            rep.warn("W131", "模块 %s 的目标层级只是 %s，却使用重体验/重共创形式，投入产出比可能偏低。"
                     % (b["id"], lv))

    # ---- 开场与收尾
    if content_blocks:
        first = content_blocks[0]
        if first["minutes"] > total * SOLO_BLOCK_MAX_RATIO:
            rep.warn("W140", "开场模块 %s 用掉 %.0f min（全课 %.0f%%），开场应控制在 15%% 以内。"
                     % (first["id"], first["minutes"], first["minutes"] / total * 100))
        last_two = content_blocks[-2:]
        has_closing = any(CLOSING_FORMATS & {f["id"] for f in b["formats"]} for b in last_two)
        if not has_closing:
            rep.warn("W141", "最后两个模块未包含 G5/G6/G7（行动计划 / 学习契约 / 复盘），缺少行动转化环节。")

    # ---- 缓冲
    if buf > 0:
        bratio = buf / total if total else 0
        if bratio > 0.12:
            rep.warn("W150", "机动时间占比 %s 偏高（建议 8–12%%），时间表排得过松。" % pct(bratio))
        elif bratio < 0.08:
            rep.warn("W151", "机动时间占比 %s 偏低（建议 8–12%%），现场一旦超时就会砍掉互动环节。" % pct(bratio))

    stats = {
        "blocks": blocks, "segs": segs, "total": total, "actual": actual,
        "buffer": buf, "allocated": allocated,
        "lecture_ratio": ratio, "interaction_ratio": iratio,
        "format_count": len(ids), "family_count": len(fams),
        "longest_lecture": max([s["minutes"] for s in segs if s["family"] == "A"] or [0]),
        "baseline": baseline, "ctype": ctype,
        "course": course,
    }
    return rep, stats


# ---------------------------------------------------------------- 输出
def emit_table(stats):
    course = stats["course"]
    lines = []
    lines.append("## 课程信息\n")
    lines.append("| 项 | 内容 |")
    lines.append("|---|---|")
    lines.append("| 课程名称 | %s |" % (course.get("title") or ""))
    lines.append("| 课程类型 | %s |" % stats["baseline"]["label"])
    lines.append("| 总时长 | %.0f min |" % stats["total"])
    lines.append("")
    lines.append("## 主表\n")
    lines.append("| 序号 | 时段 | 时长 | 模块名 | 教学形式 | 目标层级 | 产出物 |")
    lines.append("|---|---|---|---|---|---|---|")
    clock = 0.0
    for b in stats["blocks"]:
        if b["type"] == "break":
            forms = "—"
            level = "—"
            out = "—"
        else:
            forms = " + ".join("%s %s(%.0f)" % (f["id"], REGISTRY.get(f["id"], ("",))[0], f["minutes"])
                               for f in b["formats"])
            level = b["objective_level"] or "—"
            out = b["output"] or "—"
        lines.append("| %s | %s | %.0f min | %s | %s | %s | %s |"
                     % (b["id"], fmt_hhmm(clock), b["minutes"], b["title"], forms, level, out))
        clock += b["minutes"]
    lines.append("")
    lines.append("## 统计\n")
    lines.append("```")
    lines.append("讲授占比：%s（上限 %s）" % (pct(stats["lecture_ratio"]), pct(stats["baseline"]["lecture_max"])))
    lines.append("互动+演练占比：%s（下限 %s）" % (pct(stats["interaction_ratio"]), pct(stats["baseline"]["interaction_min"])))
    lines.append("形式覆盖：%d 种 / %d 个族" % (stats["format_count"], stats["family_count"]))
    lines.append("最长单段讲授：%.0f min（上限 %d）" % (stats["longest_lecture"], MAX_SINGLE_LECTURE))
    lines.append("时间合计：已排 %.0f min + 机动 %.0f min = %.0f min / 承诺 %.0f min"
                 % (stats["actual"], stats["buffer"], stats["allocated"], stats["total"]))
    lines.append("```")
    return "\n".join(lines)


def print_report(rep, stats):
    print("=" * 62)
    print("教学设计编排校验报告")
    if stats:
        print("课程：%s ｜ 类型：%s ｜ 承诺时长：%.0f min"
              % (stats["course"].get("title") or "(未命名)", stats["baseline"]["label"], stats["total"]))
    print("=" * 62)

    if stats:
        print("\n[统计]")
        print("  时间合计        已排 %.0f min + 机动 %.0f min = %.0f min / 承诺 %.0f min"
              % (stats["actual"], stats["buffer"], stats["allocated"], stats["total"]))
        print("  讲授占比        %s（上限 %s）" % (pct(stats["lecture_ratio"]), pct(stats["baseline"]["lecture_max"])))
        print("  互动+演练占比   %s（下限 %s）" % (pct(stats["interaction_ratio"]), pct(stats["baseline"]["interaction_min"])))
        print("  形式覆盖        %d 种 / %d 个族" % (stats["format_count"], stats["family_count"]))
        print("  最长单段讲授    %.0f min（上限 %d）" % (stats["longest_lecture"], MAX_SINGLE_LECTURE))

    for label, items, mark in (("错误", rep.errors, "✗"), ("警告", rep.warnings, "⚠"), ("提示", rep.infos, "·")):
        if items:
            print("\n[%s] %d 条" % (label, len(items)))
            for code, msg in items:
                print("  %s [%s] %s" % (mark, code, msg))

    print("\n" + "-" * 62)
    if rep.errors:
        print("结论：不通过 —— %d 条 error 必须修改后重跑。" % len(rep.errors))
    elif rep.warnings:
        print("结论：通过（有 %d 条 warning，需逐条判断或说明保留理由）。" % len(rep.warnings))
    else:
        print("结论：通过，未发现问题。")
    print("-" * 62)


def print_schema():
    print(__doc__)


def print_formats():
    print("内置形式登记表（%d 种）\n" % len(REGISTRY))
    print("%-4s %-28s %-6s %-6s %s" % ("ID", "名称", "族", "短限", "长限"))
    print("-" * 62)
    for fid in sorted(REGISTRY, key=lambda x: (x[0], int(x[1:]))):
        name, fam, lo, hi = REGISTRY[fid]
        print("%-4s %-28s %-6s %-6s %s" % (fid, name, fam, lo, hi if hi else "-"))
    print("\n族对照：" + "  ".join("%s=%s" % (k, v) for k, v in FAMILY_NAME.items()))


def main():
    ap = argparse.ArgumentParser(
        description="教学形式设计的编排校验器 + 教学设计表生成器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    ap.add_argument("design", nargs="?", help="设计方案的 JSON 文件路径")
    ap.add_argument("--emit-table", action="store_true", help="校验后额外输出 Markdown 教学设计表")
    ap.add_argument("--schema", action="store_true", help="打印输入 JSON 结构说明")
    ap.add_argument("--formats", action="store_true", help="打印内置形式登记表")
    args = ap.parse_args()

    if args.schema:
        print_schema()
        return 0
    if args.formats:
        print_formats()
        return 0
    if not args.design:
        ap.print_help()
        return 2

    try:
        with open(args.design, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except FileNotFoundError:
        print("找不到文件：%s" % args.design, file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print("JSON 解析失败：%s" % exc, file=sys.stderr)
        return 2

    rep, stats = validate(data)
    print_report(rep, stats)

    if args.emit_table and stats:
        print("\n" + "=" * 62)
        print(emit_table(stats))

    return 1 if rep.errors else 0


if __name__ == "__main__":
    sys.exit(main())
