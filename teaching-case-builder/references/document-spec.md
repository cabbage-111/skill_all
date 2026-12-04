# 文档规格（骨架 + 排版 + JSON 字段）

一份教学案例 = **前置背景（6 章） + N 个教学模块（每个模块 5 件套）**。
所有内容写进一份 `case.json`，由 `scripts/build_case_docx.py` 渲染成 docx。
**不要在 Word 里手工排版**——排版全部由脚本按本文件规格写死。

## 一、页面与排版规格

| 元素 | 规格 |
|---|---|
| 页面 | A4 纵向，上下左右 2.54cm |
| 中文字体 | 等线；西文 Arial |
| 标题 | 26pt 加粗，段前 24pt / 段后 24pt，左对齐 |
| H1（章 / 模块） | 18pt 加粗，段前 19pt / 段后 7pt |
| H2（情景） | 16pt 加粗，段前 16pt / 段后 6pt |
| H3（部门 / 人物） | 15pt 加粗，段前 15pt / 段后 6pt |
| 正文 | 11pt，行距 1.20，段前 6pt / 段后 6pt，左对齐，**无首行缩进** |
| 加粗小节名（"候选人信息""情景演练脚本"） | 11pt 加粗 |
| 表格 | 表头 8.5~9pt 加粗、浅灰底 `F2F3F5`、居中；表体 8.5~9pt；细边框 `BFBFBF`；表头跨页重复 |
| 图片 | 居中，人物卡 14.5cm 宽，架构图 / 表格截图 15.4cm 宽；图注 9pt 灰色居中 |
| 链接 | 蓝色 `3370FF`，无下划线 |

## 二、文档骨架（顺序固定）

```
标题（教学案例｜XXX 训练营）
1  背景介绍           5~7 段，700~1100 字
2  公司简介           字段式：公司名称 / 公司定位 / 品牌定位 / 品牌特点（4 条要点）
3  组织架构           1 张架构图（+ 可选图注）
4  外部环境           2~3 条，每条「结论式小标题（11pt 加粗）+ 2~4 段」
5  部门介绍           5~8 个，每个 H3「序号.部门名」+ 1~2 段
6  人物介绍           5~7 张人物卡，每个 H3「序号.姓名（身份）」+ 卡片图
---
模块一：选人有方        H1
  情景一：巧妇难为无米炊  H2
  ├ 情景正文            1500~2500 字，纯叙事
  ├ 材料（可选）        候选人信息 / 数据表 / 客户记录
  ├ 小组任务            H2「小组任务」+ 2~3 条编号任务
  ├ 情景演练脚本（可选） 加粗小标题 + 角色卡表 + 分段时间轴表 + 提示
  └ 观察表（可选）      居中标题 + 8 列评分表
模块二：育人有术
模块三：用人有道
模块四：留汰有方
```

模块数量可变（常见 4 个），但**情景编号、标题句式、组件顺序保持一致**。
模块标题固定句式：`模块{汉字序号}：{四字动宾}`（选人有方 / 育人有术 / 用人有道 / 留汰有方）。
情景标题固定句式：`情景{汉字序号}：{一句俗语或成语改写}`（巧妇难为无米炊 / 强将手下无弱兵 / 用人如器取所长 / 无可奈何花落去）。

## 三、case.json 字段

完整骨架见 `assets/case.skeleton.json`，可直接复制后逐项填写。

### 顶层

| 字段 | 类型 | 说明 |
|---|---|---|
| `title` | str | 必填。`教学案例｜XXX训练营` |
| `subtitle` | str | 可选，标题下的说明行 |
| `background` | [str] | 背景介绍段落 |
| `company` | obj | `{heading?, items:[{label, text}]}` |
| `org` | obj | `{heading?, paras?, image, caption?, width_cm?}` |
| `environment_heading` | str | 默认「外部环境」 |
| `environment` | [obj] | `[{title, paras, title_style?}]`（title_style 默认 bold，即 11pt 加粗） |
| `departments_heading` | str | 默认「部门介绍」 |
| `departments` | [obj] | `[{title, paras}]`，小标题自动套 H3 |
| `characters_heading` | str | 默认「人物介绍」 |
| `characters` | [obj] | `[{name, tag, card, width_cm?, note?}]`，按顺序编号成「1.林澈（主人公）」 |
| `modules` | [obj] | 见下 |

段落可以写成纯字符串，也可以写成 `{"lead": "公司名称：", "text": "..."}` 让 lead 加粗。

### module

| 字段 | 类型 | 说明 |
|---|---|---|
| `title` | str | 必填，如 `模块一：选人有方` |
| `scenario` | str | 必填，如 `情景一：巧妇难为无米炊` |
| `story` | [str] | 必填，情景正文段落数组，一段一个"镜头" |
| `materials` | obj | 见下，可省略 |
| `tasks` | obj | `{heading?, items:[str]}`，items 会自动加 `1. 2. 3.` |
| `script` | obj | 见下，可省略 |
| `observation` | obj | 见下，可省略 |

### materials（材料）

```json
"materials": {
  "heading": "候选人信息",
  "paras": ["可选的总述段落"],
  "items": [
    {
      "title": "候选人 A｜陈嘉禾（29 岁）",
      "paras": ["可选的人物小传"],
      "table": {"header": ["维度", "表现"], "widths": [3.2, 12.0], "rows": [["业绩", "..."]]},
      "link": "https://...", "link_label": "完整简历：", "link_text": "候选人信息（飞书）"
    }
  ]
}
```

材料可以是：表格（简历对比、业绩数据、客户记录、能力-意愿盘点）、纯文字（对话记录、周报摘录）、或外链。
`widths` 省略时自动等分；总宽超过 15.4cm 会等比压缩。

### script（情景演练脚本）

```json
"script": {
  "heading": "情景演练脚本",
  "intro": ["说明：本脚本供扮演候选人的同学使用，店长不得提前阅读。"],
  "roles": [{"name": "店长（林澈）", "brief": "目标：..."},
            {"name": "候选人（陈嘉禾）", "brief": "背景：..."}],
  "beats": [{"stage": "开场（2 分钟）", "point": "要做的事", "line": "参考话术"}],
  "notes": ["观察员只记录行为事实，不评价人。"]
}
```

`beats` 的键名固定为 `stage` / `point` / `line`，渲染成「环节 / 要点 / 参考话术」三列表。

### observation（观察表）

```json
"observation": {
  "title": "模块一：行为面试观察表",
  "rows": [{"dim": "观察维度", "positive": "达标表现（正向行为）", "negative": "风险表现（反向行为）"}]
}
```

默认 8 列：序号 / 观察维度 / 正向行为 / 4 分 / 3 分 / 2 分 / 1 分 / 反向行为。
序号自动生成，4~1 分留空供打印打勾。如需自定义列，传 `header` + `rows`（二维数组）。

## 四、脚本命令

```bash
# 1. 生成架构图与人物卡（先图后文）
python3 scripts/make_org_chart.py org.json
python3 scripts/make_person_card.py --batch cards.json

# 2. 组装 docx（--check 只检查不生成）
python3 scripts/build_case_docx.py case.json -o out/案例.docx --check
python3 scripts/build_case_docx.py case.json -o out/案例.docx
```

脚本只依赖 `python-docx` 与 `Pillow`。缺库时：`python3 -m pip install python-docx Pillow`。

## 五、扩展新组件

需要正文里出现新块（如"参考答案""讲师提示""时间轴"）时：
在 `build_case_docx.py` 里加一个 `render_xxx(doc, data)`，在 `build()` 的模块循环里按位置调用，
并在本文件的骨架图里补上它的位置。**不要**为了一个块去手工改 docx。
