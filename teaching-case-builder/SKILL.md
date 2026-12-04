---
name: teaching-case-builder
description: 生成「教学案例 / 培训案例 / 管理情景案例」类 Word 文档（docx）。当用户要做店长/管理者训练营案例、领导力案例、情景演练案例，包含背景介绍、公司简介、组织架构、部门介绍、人物介绍、多模块情景故事、小组任务、情景演练脚本与观察表时使用。也用于在已有案例骨架上增删模块或替换人物。
agent_created: true
---

# 教学案例生成器

产出与「卓越店总训练营」同一套体例的教学案例 docx：
**6 章背景 + N 个模块（情景故事 / 材料 / 小组任务 / 演练脚本 / 观察表）**，
配人物信息图卡片与组织架构图。

工作方式是**先内容、后图片、最后一次性排版**：所有文字写进一份 `case.json`，
由脚本按固定规格渲染 docx。不要在 Word 里手工搭版式。

## 何时用

- "帮我写一份 XX 训练营的教学案例 / 管理案例 / 情景案例"
- "按这个格式再做一份，主题换成 XX"
- 已有案例要加模块、换行业、换人物、改观察表维度

不适用：纯理论教材、纯 PPT（走 `workbuddy-pptx`）、纯表格（走 `workbuddy-sheetagent`）。

## 流程

### 1. 摸清输入（一次问完，不要反复打断）

若用户给了参考成品：先解析它的骨架，只学结构不抄文字。

```bash
# 参考文档结构：转 HTML 看层级，解压看内嵌对象与配图
python3 <local-office-edit>/edsdk.py call open_file file_path=<参考.docx>
python3 <local-office-edit>/edsdk.py call doc_convert_to_html file_id=<参考.docx> output_path=/tmp/ref.html
unzip -o <参考.docx> -d /tmp/ref_pkg && ls /tmp/ref_pkg/word/media /tmp/ref_pkg/word/embeddings
```

若用户只给了主题，一次性问清这 5 项（用 AskUserQuestion，合并成一次）：

1. 行业与公司（虚构名还是真实企业）
2. 主角岗位与管理困境（如"新上任门店店长，上市期缺人"）
3. 要几个模块、分别对应什么能力（默认：选人 / 育人 / 用人 / 留汰）
4. 学员是谁、每组几人、每模块多长时间
5. 是否要配图（人物卡 + 架构图）、是否需要演练脚本与观察表

拿到答案后**先出大纲**（章节清单 + 每模块一句话情节 + 每模块启用哪几件套），让用户确认再写正文。
不要一次性甩一万字。

### 2. 写内容 → `case.json`

严格按 `references/document-spec.md` 的字段写；文字按 `references/writing-guide.md` 的要求写。
从 `assets/case.skeleton.json` 复制一份开始填，可参考 `assets/examples/` 下的完整样例。

关键约束（详见写作规范）：

- 每模块正文 1500~2500 字，镜头式分段，结尾停在决策门口
- 四人人物矩阵覆盖四个教学点：高能力低意愿（留）/ 低能力高意愿（育）/ 中等（用）/ 双低（汰）
- 观察表维度必须是可观察行为，正向与反向成对
- 全部数字、时间线、职级前后自洽

### 3. 出图

```bash
# 人物照片：ImageGen 逐张生成，提示词模板见 references/image-assets.md（禁止出现文字）
# 组织架构图
python3 scripts/make_org_chart.py org.json
# 人物卡片（可批量）
python3 scripts/make_person_card.py --batch cards.json
```

人像生成一次即复用，不要把同一角色生成两次，否则"换了张脸"。
卡片与架构图的文字由脚本绘制，不要用 AI 生图代替。

### 4. 组装 docx

```bash
python3 scripts/build_case_docx.py case.json -o out/案例.docx --check   # 先体检
python3 scripts/build_case_docx.py case.json -o out/案例.docx
```

`--check` 会报：缺字段、正文过短、模块缺任务、观察表维度缺反向行为。
**正文过短的警告必须处理**，不要交付 200 字的"情景"。

依赖：`python-docx` + `Pillow`（`python3 -m pip install python-docx Pillow`）。

### 5. 交付

用 `present_files` 打开生成的 docx，让用户直接看到成品；
同时说明：模块清单、每模块字数、缺哪些素材（如"人物照片为占位，需你提供或我再生成"）。

### 6. 局部修改

用户只改一句话/一个表：**不要重跑脚本重建整篇**，直接在该 docx 上编辑
（通过 `workbuddy-local-office-edit` 的 `doc_*` 工具）。
只有结构性改动（加模块、换人物、调整组件顺序）才回到 `case.json` 重新渲染。

## 资源

| 文件 | 用途 |
|---|---|
| `references/document-spec.md` | 骨架、排版规格、`case.json` 全字段说明、扩展方法 |
| `references/writing-guide.md` | 案例写法：六条硬规则、五段弧、人物矩阵、观察表设计、反例对照 |
| `references/image-assets.md` | 人像提示词模板、卡片字段规范、架构图配色规则 |
| `assets/case.skeleton.json` | 空白骨架，复制后填写 |
| `assets/examples/` | 已填好的最小样例（case / cards / org），可直接跑通 |
| `scripts/make_org_chart.py` | 树形 JSON → 架构图 PNG |
| `scripts/make_person_card.py` | 人像 + 字段 → 人物信息图 PNG |
| `scripts/build_case_docx.py` | `case.json` → docx（含检查模式） |

## 常见坑

- **把案例写成教材**：出现"本案例旨在""学员将学会"就是写错了，删掉直接进故事。
- **人物与模块错配**：四个模块要用四种不同的人，不要所有模块都围着同一个下属转。
- **观察表写成形容词**："沟通能力强"无法打分，改成"是否让小张先表达看法"。
- **数字前后打架**：4 月成交 0 台、5 月又"连续三个月不达标"，要能对上。
- **图片宽度**：人物卡 14.5cm、架构图 15.4cm，改宽度会让图文错位。
- **中文字体**：docx 里必须同时设 `w:eastAsia`，只设西文字体会回退成宋体。
