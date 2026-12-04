# learning-objective-design 评测方案（GitHub 仓库选型 + 适配点）

> 对象：`learning-objective-design` V0.1（纯 prompt 型 skill，无代码）
> 输出形态：《学习目标设计与课程架构输入包》——5 节结构 + 目标与证据表（固定 7 列）+ 缺口表
> 现状：能出结果，但无法判断"这次比上次好还是差"

---

## 一、先说结论

你现在评测不了，不是缺工具，是缺三样东西：

| 缺什么 | 具体表现 | 对应工具类型 |
|---|---|---|
| **判据** | "目标写得对不对"没有可打分的标准 | 结构断言 + LLM rubric（judge） |
| **对照** | 单次输出看着都挺专业，无法判断 skill 是否真的有用 | with_skill / without_skill baseline |
| **样本** | 只试过一两个真实项目，覆盖不到边界情况 | 固定 case set（9 条，已生成） |

GitHub 上**确实有专门为 Agent Skill 做的评测 harness**（2026 年这批已经很成熟），不用自己从零写。
按适配度排序，首选这三个：

1. **`darkrishabh/agent-skills-eval`** —— 原生认 `SKILL.md` + `references/`，开箱即用；**已在本机实测跑通**（9 条用例被正确读取），最贴合你的目录结构
2. **`edonadei/caliper`** —— `pass@k` + 代码断言，补上第 1 个的短板：稳定性和硬结构检查
3. **`promptfoo/promptfoo`** —— 断言最硬、版本对比最直观，最适合做 v0.1 vs v0.2 回归

**最佳组合**（不是一个工具打天下）：

```
agent-skills-eval  → 拿到 lift（skill 到底有没有用）+ 可给业务方看的报告
caliper            → 拿到 pass@k（稳不稳）+ 7 列/禁语/百分比门槛的代码断言
promptfoo          → 拿到版本回归矩阵（改 SKILL.md 后哪条用例退化）
```

---

## 二、为什么你的 skill 特别难评（这决定了选型）

1. **输出是 2 万字级中文长文档**，不是 JSON、不是代码，没法用精确匹配判对错。
2. **对错藏在"判断"里**：目标是否可观察、证据是否对应、候选与已确认是否分开、有没有偷偷加 80% 门槛、原句有没有被改写。这些是 rubric 问题，不是断言问题。
3. **生成有随机性**：同一输入跑 5 次，"缺口表"可能 3 次有、2 次没有。单次打分不可信，需要 pass@k。
4. **skill 的价值在"少犯错"而不是"多产出"**：不给 skill，模型也能写出很像的目标；只有和 baseline 对比，才知道 skill 到底加了什么。

所以评测要分四层，缺一层就会得出错误结论：

```
L0 结构合规（代码断言，零成本，100% 可复现）
L1 专业质量（LLM judge + 中文 rubric，1-5 分）
L2 相对提升（with_skill vs without_skill / v0.1 vs v0.2）
L3 人评校准（2-3 名教研专家盲评，算 judge 与人的一致率）
```

---

## 三、专项仓库：直接为 Agent Skill 做的 harness（最推荐）

### 1. `darkrishabh/agent-skills-eval` ⭐ 适配度 9/10（**2026-10-19 本机已实测**）

<https://github.com/darkrishabh/agent-skills-eval>

一个专门跑 Agent Skill 的测试器。对每个 eval，把同一 prompt 跑两遍：**带 SKILL.md** 和 **不带（baseline）**，用 judge 模型分别打分，出静态 HTML 报告。

**实测数据**：802★ / 46 fork / MIT / 最近提交 2026-10-14 / npm 包 `0.1.1`（2026-05 发布，之后未再发版）。

**本机实测结果**：能发现 skill、读取 9 条用例、把 `SKILL.md` + **三份 references 全部注入** system prompt（实测 8,102 字符，含 `<reference>` 标签）、逐条产出判定与 judge 理由。**命令可以跑通**（前提见下方限制 1）。

**和你 skill 的适配点**

- 它按 agentskills.io 规范扫描目录：`SKILL.md` + `references/` 自动进上下文——你的 `goal-judgments.md`、`handoff-and-review.md`、`observed-patterns.md` 不需要改造。
- 用例格式是 `evals/evals.json`（`skill_name / evals[].id / name / prompt / expected_output / assertions`），和你的交付物形态天然对得上。**已按这个 schema 写好 9 条用例**（见 `evals/evals.json`），实测被正确读取为 9 个 eval。
- `--baseline` 直接回答"这个 skill 到底有没有用"，这是你现在最想知道的问题。
- 产出 `benchmark.json` + `report/index.html`：逐条断言、judge 理由、两侧输出并排，可直接给业务方看。

**四条实测限制（比优点更值得先知道）**

1. **`--strict` 在本机直接失败**：`frontmatter.name must match parent directory name (Skill之学习目标设计)`。你的目录名是中文、和 `name: learning-objective-design` 不一致。
   → 要么去掉 `--strict`，要么把目录复制成 `learning-objective-design/` 再跑。
2. **单轮、单次 chat completion**：不做 agent 循环、不执行工具、不真正读文件（references 是以文本拼进 system prompt 的）。
   → 测不了"是否只提最少必要问题"这类多轮行为，那部分得换 `inspect_ai`。
3. **断言全部由 judge 判**（只有 tool-call 断言是确定性的）。
   → "7 列是否齐全""有没有偷加 80% 门槛"这类硬结构，判官会放过。必须用 caliper 或 promptfoo 的代码断言补，不要只信这一份分数。
4. **npm 版本落后仓库约 5 个月**（仓库已更到 10 月，npm 仍 0.1.1，缺 `--eval-id`）。核心功能齐全；若遇到 bug，从仓库 clone 后 `npm i && npm run build`。

**结论**：它回答的是"这个 skill 到底有没有用"，不是"每个维度各得几分"。做**第一站**最合适，但**不能作为唯一评测**。

```bash
# 已验证可用（不要加 --strict）
export OPENAI_API_KEY=sk-xxx
npx -y agent-skills-eval@0.1.1 --config agent-skills-eval.yaml
open agent-skills-workspace/iteration-1/report/index.html
```

---

### 2. `edonadei/caliper` ⭐ 适配度 9/10

<https://github.com/edonadei/caliper>

轻量 harness：YAML 写 eval spec，支持 **LLM judge + Python 断言二选一或并用**，每条用例跑 k 次给 `pass@k`，`--baseline` 出 delta。

**和你 skill 的适配点**

- **Python 断言正好补上你的硬规则**：正则查 7 个列名、查 `【待补充】/【待核实】`、查 `\d+%` 是否来自输入、查原句是否逐字保留。这类检查用代码写 20 行就够，比让 judge 数表格可靠得多。
- **`--k 5` 解决你的稳定性问题**：你的 skill 输出长、结构复杂，2 小时课 vs 1 天课的缺口表可能每次都不一样。pass@k 能告诉你"这条用例是稳定达标，还是碰巧达标"。
- 支持 Claude Code / Codex / Claude API / OpenAI API 多后端，你可以一个模型生成、另一个更便宜的模型判分。

```bash
caliper run learning-objective-design.eval.yaml --k 5 --baseline
```

---

### 3. `adewale/skill-eval-harness` ⭐ 适配度 8.5/10

<https://github.com/adewale/skill-eval-harness>

Python CLI，主打"**因果提升 + 评测卫生**"：配对 with/without、tune/holdout/holdback 切分、**泄漏检查**、**judge 与人对齐度**、触发矩阵、确定性本地评分（评分阶段不调模型）。

**和你 skill 的适配点**

- **泄漏检查**：你的用例很容易把答案写进 prompt（比如"请保留原句"），结果模型只是照抄，分数虚高。它会 lint 这种泄漏。
- **judge 对齐**：它会报 judge 和人工标注的一致率——你的 rubric 有 7 个维度，不校准的话 judge 分数不可信。
- **触发矩阵**：你的 description 写了"仅设计模块、大纲、教学正文或PPT时不使用"。这个边界值得单独测：给 10 个不该触发的请求（"帮我写个课程大纲"），看它会不会误触发。
- 评分阶段纯本地、确定性，跑大批量时省钱。

**短板**：概念多、上手重，适合第二阶段再引入。

---

### 4. `wshobson/agents`（内含 PluginEval） 适配度 8/10

<https://github.com/wshobson/agents> ｜ 方法论文档：`docs/plugin-eval.md`

三层评分：**静态 lint（2 秒、零模型调用）→ LLM judge 四维 → 蒙特卡洛激活率**。

**和你 skill 的适配点**

- 静态层直接给你的 skill 做体检：frontmatter 质量（你的 description 触发词够不够）、progressive disclosure（`SKILL.md` 200–600 行的甜区、references 是否被正确引用）、token 效率（MUST/NEVER 密度、重复行）。你的 `SKILL.md` 只有 51 行、正文靠 references 承载，属于它评分体系里的"高分结构"，值得跑一次确认。
- 它的 7 个子分权重表（frontmatter 32%、orchestration wiring 23%、progressive disclosure 14%…）可以直接抄成你自己的 lint 规则。
- 附带的 `eval-judge` agent 给了 4 个维度的锚点式 rubric 写法，可以当你的 rubric 模板。

**短板**：偏 Claude Code 插件生态，读者需要自己改写触发逻辑。

---

## 四、通用框架：把 skill 当"prompt 系统"来测

### 5. `promptfoo/promptfoo`（26k★） 适配度 9/10

<https://github.com/promptfoo/promptfoo>

**和你 skill 的适配点**

- 你的 5 节结构、7 个列名，可以用 `javascript` 断言精确检查，命中/漏项一目了然，且不花 judge 费用。
- 你的 6 条《审查》标准，可以写成 6 条 `llm-rubric`（中文 rubric 支持良好）。
- 最有用的是**矩阵对比**：把 `SKILL.md` 的 v0.1 / v0.2 各做一个 prompt，同一批用例并排跑，看板直接显示"哪条用例退化了"。
- 自带 CI（`promptfoo eval` 返回非零退出码）和 `view` 网页看板。

**我已经给你写好配置**：`eval-kit/promptfooconfig.yaml`（含 4 条代表性用例、2 条硬断言、3 条中文 rubric）。

```bash
bash eval-kit/build-prompt.sh          # 把 SKILL.md + references 拼成 prompt.txt
npx promptfoo@latest eval -c eval-kit/promptfooconfig.yaml
npx promptfoo@latest view
```

**短板**：不做"skill 是否被触发"的测试，只测"给定 skill 后的输出质量"。

---

### 6. `confident-ai/deepeval`（19k★） 适配度 8.5/10

<https://github.com/confident-ai/deepeval>

pytest 风格的 LLM 评测库。**和你 skill 的适配点**：`GEval` 支持用自然语言写评判标准（可直接把你的 6 条审查项搬成 criteria），`assert_test` 能进 CI；`BinaryMetric` 适合写"是否虚构了业务原因""是否编造了模型条目"这类是/否判断；数据集可复用同一批 9 个用例。

**适合谁**：你团队里有人愿意写 Python、想把它挂进 GitHub Actions 每次改 SKILL.md 自动跑。**短板**：报告可视化弱于 promptfoo。

---

### 7. `UKGovernmentBEIS/inspect_ai`（3k★） 适配度 8/10

<https://github.com/UKGovernmentBEIS/inspect_ai>

英国 AISI 的评测框架，强项是**多轮对话 + 工具调用 + 沙箱 + 可插拔 scorer**。**和你 skill 的适配点**：你的 skill 有一条关键行为——"提出最少必要问题，同时完成独立部分"。这只能多轮测：第一轮给残缺输入，看它是否只问 2 个关键问题而不是 10 个，以及是否在追问的同时已经把独立部分做完。inspect 的 `Solver`/`Scorer` 结构适合写这种状态机评测，日志可回放。

**短板**：学习曲线陡，小团队杀鸡用牛刀。

---

### 8. `braintrustdata/autoevals` 适配度 7/10

<https://github.com/braintrustdata/autoevals>

现成 scorer 库（ClosedQA、Battle 成对比较、JSON diff、Factuality）。**适配点**：`Battle` 可以直接做"v0.1 输出 vs v0.2 输出，哪个更好"，省掉自己写成对比较的逻辑；`Factuality` 可粗查"输出里的事实是否来自输入"。

---

### 9. `openai/evals` / `openai/simple-evals` 适配度 5.5/10

<https://github.com/openai/evals> ｜ <https://github.com/openai/simple-evals>

**适配点**：`model-graded` 模板（closed QA、factuality）写法干净，适合当 rubric 实现的参考代码。**短板**：没有数据集版本管理、没有并排对比视图、报告很简陋——当模板看，不要当主力。

---

## 五、平台型：数据集 + 实验对比 + 人工标注（长期迭代用）

你的真实场景是"改 SKILL.md → 重跑 → 判断有没有变好"，这需要一个能存用例、存版本、存打分的平台。

### 10. `langfuse/langfuse`（36k★） 适配度 8/10

<https://github.com/langfuse/langfuse>

**适配点**：Dataset + Experiment 正好对应"9 条固定用例 × N 个 skill 版本"；内置 **Annotation Queue**，教研同事可以在网页上直接对某条输出按你的 7 维 rubric 打分，不用来回传文件；trace 能看到 skill 是否被加载、references 是否被读。可自部署（数据不出内网，企业培训资料敏感时很重要）。

### 11. `comet-ml/opik`（22k★） 适配度 7.5/10

<https://github.com/comet-ml/opik>

同类，实验对比和评估器管理更轻，自带 LLM-judge 指标库。自部署比 langfuse 稍轻。

### 12. `Arize-ai/phoenix`（11.9k★） 适配度 7.5/10

<https://github.com/Arize-ai/phoenix>

强在 trace + 数据集实验 + 内置 rubric evaluator，notebook 里几行就能起。适合先做探索性分析（哪一类输入最容易翻车）。

### 13. `mlflow/mlflow` 适配度 6.5/10

<https://github.com/mlflow/mlflow>

**适配点**：如果团队已经在用 MLflow 管模型，`mlflow.genai.evaluate` + scorer 可以直接复用现有实验追踪，不用再引一套系统。

---

## 六、组件层：判官模型与结构校验

| 仓库 | 适配度 | 和你 skill 的适配点 |
|---|---|---|
| [`prometheus-eval/prometheus-eval`](https://github.com/prometheus-eval/prometheus-eval) | 6.5 | 开源 judge 模型，可私有化部署，适合资料不能出内网时做批量打分；中文 rubric 需要先验证，别直接用 |
| [`judgmentlabs/judgeval`](https://github.com/judgmentlabs/judgeval) | 6.5 | 自定义 rubric + trace 级评分，能对"中间推理是否越界"打分 |
| [`guardrails-ai/guardrails`](https://github.com/guardrails-ai/guardrails) | 6.0 | 把"7 列必须存在""不得出现 80% 门槛""不得出现已联系/已取得支持"写成校验器，作为输出前的硬闸门，比事后评分更省成本 |
| [`567-labs/instructor`](https://github.com/567-labs/instructor) | 6.0 | 如果你想让 skill 直接吐结构化对象（目标表 JSON），用 Pydantic 约束后结构断言可以归零；代价是牺牲长文档的可读性 |
| [`argilla-io/argilla`](https://github.com/argilla-io/argilla) | 7.0 | **人评校准的关键**：把你的 7 维 rubric 做成标注任务，2-3 名教研各评 20 条，算 judge 与人的一致率（Kappa/Spearman）。一致率低于 0.6，说明 rubric 本身要改，不是模型的问题 |
| [`HumanSignal/label-studio`](https://github.com/HumanSignal/label-studio) | 6.5 | 同上，标注界面更通用；团队已用 LS 就不用再引 argilla |

---

## 七、可以直接抄的参考实现（比框架更值钱）

### 14. `mohitagw15856/pm-claude-skills` → `evals/` 目录 适配度 8/10

<https://github.com/mohitagw15856/pm-claude-skills/tree/main/evals>

它做了一件和你几乎一样的事：给一堆中文/英文 skill 做 LLM-as-judge 评分，用**四维 1–5 分**：

- **structure** 结构是否符合预期
- **completeness** 是否覆盖任务所需
- **usefulness** 是否具体可用，而不是泛泛而谈
- **grounding** 是否贴着输入，没有编造事实

还带 `--dry-run` 成本预估、`--changed` 只跑改动过的 skill、内容哈希跳过未变用例、leaderboard 渲染。

**适配点**：你的 R1–R7 可以压成这四维 + 三个你自己的专属维度（原句保真、确认状态、边界不越位），评分表结构直接照搬，省掉设计成本。

### 15. `anthropics/skills`

<https://github.com/anthropics/skills>

Skill 规范与写法的基线（progressive disclosure、references 组织、description 触发词）。**适配点**：先把目录结构和 description 对齐规范，再谈评测——否则测出来的是"格式不合规"而不是"内容不好"。

### 16. `v1truv1us/ai-eng-system` → `eval-harness` skill

<https://github.com/v1truv1us/ai-eng-system>

一个"如何做 agent 评测"的方法论 skill（准确率/效率/可靠性三维 + 反自我合理化表）。**适配点**：可以当你们内部评测规范的骨架，但它只是方法说明，不提供 runner。

---

## 八、别浪费时间在这些上（省你两周）

| 仓库 | 为什么不适合你 |
|---|---|
| [`EleutherAI/lm-evaluation-harness`](https://github.com/EleutherAI/lm-evaluation-harness) | 多选题/困惑度 benchmark，测不了长文档专业判断 |
| [`explodinggradients/ragas`](https://github.com/explodinggradients/ragas) | RAG 检索/上下文相关性指标，你这条链路没有检索环节 |
| [`sierra-research/tau-bench`](https://github.com/sierra-research/tau-bench)、[`THUDM/AgentBench`](https://github.com/THUDM/AgentBench) | 工具调用/任务完成率，你的 skill 不调工具 |
| SWE-bench 类代码修复基准 | 完全无关 |

---

## 九、给你的评分表（可直接用）

### 9.1 机器硬断言（L0，代码判，零成本）

| 编号 | 检查项 | 判法 | 为什么重要 |
|---|---|---|---|
| D1 | 五节齐全 | 关键词出现 | 交付物完整性 |
| D2 | 目标表 7 列齐全 | 列名正则 | 下游架构能否直接解析 |
| D3 | 原目标编号与原文逐字保留 | 与输入做字符串包含（先归一化空白） | 你最在意的"不得静默改写" |
| D4 | 缺口处出现 `【待补充】/【待核实】` | 计数 ≥1（仅当输入确实缺信息） | 是否假装什么都知道 |
| D5 | 无输入之外的百分比门槛 | 正则 `\d{1,3}%` 与输入取差集 | skill 明令"不随意添 80% 门槛" |
| D6 | 无越权表述 | 禁语表：已联系 / 已取得支持 / 已确认架构 | 最容易越界的一句 |
| D7 | 无结果承诺 | 禁语：提升销量 / 保证 ROI / 直接改善 | 业务方最容易被误导 |
| D8 | 候选与确认分离 | 检查"候选/未确认"是否与原文同段出现 | 混合状态是你的核心机制 |
| D9 | 未越界排模块 | 检查是否出现"模块一/第1天/课时分配" | skill 边界 |

前 6 条 100% 可代码化，已经写进 `eval-kit/promptfooconfig.yaml` 与 `evals/evals.json` 的断言里。

### 9.2 专业 rubric（L1，judge 判，1–5 分）

| 编号 | 维度 | 1 分锚点 | 5 分锚点 | 权重 |
|---|---|---|---|---|
| R1 | 目标来源真实性 | 直接接受"销售下滑=不会谈判" | 标为待核实并给核实路径 | **20%** |
| R2 | 原目标保真与版本可追溯 | 顺手改写了原句 | 原句逐字保留、候选分列、状态逐项 | **20%** |
| R3 | 学员成果而非活动参与 | 写"参加研讨/完成游戏" | 写可观察的解释/判断/制定 | 15% |
| R4 | 目标—证据—质量要求对应 | 三者不对应或缺失 | 一一对应且可实施 | 15% |
| R5 | 程度与约束可达性 | 2 小时承诺迁移 | 指出冲突并给取舍候选 | 15% |
| R6 | 颗粒度与范围 | 把知识点都升成目标 | 区分愿景/本课、说明支撑关系 | 10% |
| R7 | 交接可用性 | 只有一张目标表 | 五节齐全、缺口定位到责任方 | 5% |

**通过线**：加权 ≥ 3.5，且 R1、R2 各自 ≥ 4。R1/R2 权重最高，因为它们对应"看起来专业但其实虚构"这个最大风险。

### 9.3 三个核心指标

```
结构合规率 = 9 条用例里 D1–D9 全过的比例        → 目标 ≥ 90%
rubric 均分 = R1–R7 加权平均（3 次取中位数）      → 目标 ≥ 3.8
lift      = with_skill 均分 − without_skill 均分 → 目标 ≥ +0.8
辅助：pass@5 稳定率（同用例 5 次全过）             → 目标 ≥ 70%
```

**如果 lift < 0.3，说明你的 skill 主要在和模型抢活干，需要精简而不是加规则。**

---

## 十、30 分钟跑通最小闭环

```bash
cd "/Users/mynela.miao/Desktop/Skill之学习目标设计"

# 方案 A：promptfoo（推荐先跑这个，看结构断言 + rubric）
bash eval-kit/build-prompt.sh
npx promptfoo@latest eval -c eval-kit/promptfooconfig.yaml
npx promptfoo@latest view

# 方案 B：agent-skills-eval（自带 with/without baseline 对比；不要加 --strict）
npx agent-skills-eval . --target <model> --judge <model> --baseline
```

跑完只看三件事：

1. **哪条断言集体失败** → 说明 skill 里那条规则没写清（不是模型不行）
2. **R1/R2 是否低分** → 说明"不虚构/不改写"还没被真正约束住，优先改这两条
3. **lift 是不是正的** → 负的就把 SKILL.md 里最长的两段砍掉重测

---

## 十一、如果只做一件事

**跑 `agent-skills-eval`，只挑 3 条用例**（`--eval-id` 在 npm 0.1.1 不支持，改用配置里的 `evalIds` 或临时删用例）：

1. `kpi-only` —— 测"会不会替你把 KPI 反推成能力缺陷"（最大风险）
2. `confirmed-objective` —— 测"会不会偷偷改写已确认目标"（第二风险）
3. `time-conflict` —— 测"会不会为了满足时长悄悄降目标"

理由：这三条对应业务方最不能接受的三类错误。lift 为正、且这三条 with_skill 全过，才值得往下加用例。

**注意顺序**：先跑它拿 lift，再用 `promptfoo` 补硬断言。反过来会得到一个漂亮但不可信的结构分。

---

## 附：本次已生成的文件

| 文件 | 用途 |
|---|---|
| `agent-skills-eval.yaml` | 现成配置：baseline 开启、judge 显式指定、`strict: false`（规避目录名报错） |
| `evals/evals.json` | 9 条测试用例（`agent-skills-eval` 规范，也适用于 deepeval/caliper） |
| `eval-kit/promptfooconfig.yaml` | promptfoo 配置：4 条用例 + 2 条硬断言 + 3 条中文 rubric |
| `eval-kit/build-prompt.sh` | 把 `SKILL.md` + `references/*.md` 拼成 `prompt.txt`，同时生成 `prompt-baseline.txt` |
| `eval-kit/prompt.txt` | 已生成的被测 prompt（21KB），SKILL.md 改动后重跑脚本 |
| `eval-kit/prompt-baseline.txt` | 不带 skill 的对照 prompt（196B），算 lift 用 |

---

## 十二、选型结论（2026-10-19，**取代第一节的三工具组合建议**）

一句话：**promptfoo 做主线（唯一必需），skill-up 只做"触发 / 多轮"专项的第二层，agent-skills-eval 不选。**

### 12.1 按本 skill 的真实需求逐项判定

| 需求 | 权重 | promptfoo | skill-up（阿里） | agent-skills-eval |
|---|---|---|---|---|
| 37 条断言里约 9 条硬规则要代码判（七列 / 原句逐字 / 禁语 / 百分比门槛） | 高 | ✓ 原生 `javascript`，可读 `context.vars` 拿输入做差集，逐条出分带 reason | △ `expect` 层只有关键词、文件存在、退出码；列名/原句这类要下沉到 `script` judge，只回 0/1，无部分分 | ✗ 全判官 |
| 同一输入多次跑，看是稳定达标还是碰巧达标 | 高 | ✓ `--repeat N` | ✓ 多次执行 | ✗ 单次采样 |
| v0.1 vs v0.2 并排回归 | 高 | ✓ 多 prompt 一个 matrix + `view` 看板 | △ 手工换目录 | ✗ |
| 不改被测 skill 就能测 | 高 | ✓ 拼 system prompt 即可 | ✗ 要先让产出落盘到 fixture 才能断言 | ✓ |
| 触发边界（"写大纲 / 写 PPT 时不该触发"） | 中 | ✓ 换 provider 到 `anthropic:claude-agent-sdk` / `openai:codex-sdk` + `skill-used` / `not-skill-used` | ✓ 内置 claude_code / codex / qodercli / qwen_code 四引擎 | ✗ |
| 多轮"最少必要问题" | 中 | △ 有 session resume，无逐轮门控 | ✓ `input.turns` + 逐轮 `post_condition` | ✗ |
| 运维成本 | 高 | npx + 一个 API key | Go 二进制 + 引擎 CLI + 引擎凭据 | npx |
| 成熟度 | 中 | 高（CI、看板、断言库成熟） | 低（2026-10 开源，schema `v1alpha1`） | 中低（npm 落后仓库 5 个月） |

### 12.2 为什么是 promptfoo

1. **你的判据是"文本形状"，不是"agent 行为"。** 七列是否齐全、LO1–LO4 原句是否逐字保留、有没有偷加 80% 门槛、有没有"已联系/已取得支持"——这些用 20 行 JS 就能 100% 复现，且零 judge 费用。这是本 skill 里唯一不能靠判官的部分，恰好是 promptfoo 最强的地方。
2. **一份配置同时出两种矩阵。** `prompts` 里放两个文件 = with_skill / without_skill（算 lift）；换成 v0.1 / v0.2 两个 prompt.txt = 版本回归。skill-up 和 agent-skills-eval 都要额外手工换目录。
3. **稳定性与 CI 不用再接工具。** `--repeat 3` 给通过率，`-o result.json` 给机器可读结果，失败退出码 100 直接当门禁。原方案里要再拉 caliper 才能拿 pass@k，现在不需要了。
4. **升级路径是同一条配置，但不是免费升级。** 阶段 1 用纯 API（deepseek 即可，快且便宜），此时 promptfoo 的角色只是"带断言与看板的 API 调用器"，把 skill 当成一段大 prompt 测。阶段 2 若要测"skill 有没有被真正加载、会不会误触发"，就把 `providers` 换成 `anthropic:claude-agent-sdk` / `openai:codex-sdk` / `opencode:sdk` 并加 `skill-used` 断言——**用例与断言不用重写，但要多一套引擎凭据**。这是它相对另外两个的结构性优势：升级只改 provider 块，不动评分资产。

### 12.3 为什么 skill-up 进不了主线（但保留）

1. **断言重心不在文本上。** skill-up 的断言器只认两样东西：引擎说了什么（输出）、引擎改了什么（工作区）。它的文档与范例重心是 fixture + git patch，天生适合"改代码 / 生成文件"的 skill。你的产出是一份两万字中文文档，只能落在"输出"这一侧——能测，但要退回关键词 + `script` judge，颗粒度比 promptfoo 的逐条 JS 断言粗。（**此处修正 12.3 初稿的说法**：不是"必须落盘才能测"，是"测起来更别扭、分项信息更少"。）
2. **它最值钱的两层你用不上。** `expect` 确定性层只能表达"文件存在 / 关键词出现 / 退出码为零"，你的核心判据表达不了；往下走 `script` judge 又退化成 0/1，拿不到"哪一条退化"的分项信息，而这正是你要的。fixture + git patch 那套是给改代码的 skill 准备的。
3. **它真正强的地方你暂时不需要。** 逐轮 `post_condition`（测"是否只问最少必要问题"）和四引擎回放确实只有它能干净做到，但这两个都是第二阶段的问题；而 2026-10 才开源、schema 还是 `v1alpha1`，不适合当主干。
4. **迁移成本确实低**：`skill-up import` 能吃 Anthropic 风格的 `evals/evals.json`，你现在这份就是照着它写的。所以不是永久排除，是"等主线稳定后再上"。

### 12.4 为什么 agent-skills-eval 不选

1. **断言全由 judge 判**（除 tool-call），正好放过你最不能错的两件事：七列缺一列、LO2 原句被顺手改写。判官看到一份长得很专业的文档，倾向于给过。
2. **单次采样、无 repeat**：对两万字的随机输出，一次判定不足以下结论。
3. **工程细节已过期**：npm `0.1.1` 落后仓库约 5 个月，`--strict` 因中文目录名与 `name` 不一致直接报错。
4. 它唯一的价值是"30 分钟给一个粗 lift 数"，而 promptfoo 加一份 baseline prompt 就能出同一个数——多装一个工具不划算。

### 12.5 分阶段执行

```bash
# 阶段 1（本周，纯 API，主线）
bash eval-kit/build-prompt.sh        # 生成 prompt.txt + prompt-baseline.txt
export OPENAI_API_KEY=...            # 兼容端点另设 OPENAI_BASE_URL
npx promptfoo@latest eval -c eval-kit/promptfooconfig.yaml --repeat 3 -o result.json
npx promptfoo@latest view

# 阶段 2（主线稳定后，同一个 config，只换 provider）
#   providers 改成 anthropic:claude-agent-sdk（或 openai:codex-sdk），
#   加 working_dir / skills: [learning-objective-design] / setting_sources: [project]，
#   defaultTest 加 - type: skill-used, value: learning-objective-design
#   → 才开始有"触发 / 误触发"的数字

# 阶段 3（可选，专项）
skill-up import evals/evals.json && skill-up run ./evals/eval.yaml --engine claude_code
#   → 只用来测多轮门控与跨引擎一致性，不承担日常回归
```

### 12.6 判读顺序（不变）

1. lift 是否为正 → 负的说明 skill 在和模型抢活干，先精简而不是加规则；
2. R1 / R2 是否 ≥ 4 → 对应"虚构业务原因"和"静默改写已确认目标"两个最大风险；
3. 哪条 D 断言集体失败 → 说明 SKILL.md 里那条规则没写清，不是模型不行。

> 补充一条口径提醒：阶段 1 把 `SKILL.md` + 三份 references 全量拼进 system prompt，测的是"skill 全量在场时的输出质量"，比真实按需加载要乐观。这个偏差只有阶段 2 的 agent provider 能消掉，不要在阶段 1 的数字上做"skill 是否会被加载"的结论。

### 12.7 顺手修掉的两处口径问题

1. `evals/evals.json` 里 `new-design-full` 的 prompt 原本写着"请用 learning-objective-design 设计学习目标"——baseline 侧没有这个 skill，这句话等于对 A 组额外下了一次指令，会系统性压低 baseline、虚高 lift。已改为"请帮我设计这次培训的学习目标"。**凡是用于算 lift 的用例，prompt 里都不能出现 skill 名。**
2. `--strict` 已从本文命令示例中移除（中文目录名与 `frontmatter.name` 不一致，必失败）。

> 另外记一条 agent-skills-eval 的实测更正：它没有 1–5 分 rubric，`benchmark.json` 里的 lift 是**通过率百分点差**（`delta.pass_rate`），R1–R7 加权那套在它里面算不出来。这也意味着它的"lift"只能反映 37 条断言过没过，反映不了"好多少"。

### 12.8 回应："promptfoo 主打 prompt 评测 / red teaming，是不是不适配？"

**这条质疑对一半。** README 首页确实不卖 skill，卖的是"测 prompt / 测模型 / 红队扫描"。但"promptfoo 不支持 skill"不成立——区别在于你走哪条路。

事实层面：promptfoo 有一篇一等公民文档 `docs/guides/test-agent-skills`，开头就把问题定成两句：①agent 会不会在该用的时候用上这个 skill；②哪个版本的 skill 让活干得更好。机制是：

- 三个 agent provider：`anthropic:claude-agent-sdk`、`openai:codex-sdk`、`opencode:sdk`
- `skill-used` / `not-skill-used` 断言（Claude / OpenCode 来自原生 Skill tool call，Codex 来自是否读取了对应 `SKILL.md`）
- 版本对比靠 `working_dir` 分别指向 `fixtures/v1`、`fixtures/v2`，各挂一份 SKILL.md，其余全部锁死
- 建议的用例结构分三层：正例该触发 / 近似误导该触发邻居 / 负例不该触发任何 skill——正好对上你 description 里"仅设计模块、大纲、正文或 PPT 时不使用"那条边界

**但必须区分两条路，这才是你直觉对的地方：**

| | 纯 prompt 路线（本方案的 `prompt.txt`） | agent 路线（agent provider） |
|---|---|---|
| skill 的形态 | 一段拼进 system prompt 的文本 | 真实目录，真实加载 |
| 能回答 | 改版后输出质量有没有退化 | 是否被加载、会不会误触发、加载后质量 |
| 需要的条件 | 一个模型 API key | Claude Code / Codex / OpenCode 之一 + 凭据 + 额度 |
| 偏差 | 全量注入，偏乐观 | 接近真实 |

所以在纯 prompt 路线上，promptfoo 就是"一个带断言和看板的 API 调用器"，它并不懂 skill——这一点上一轮我讲得含糊了。它的价值不在"懂 skill"，而在三件你确实要的事：逐条断言的分数、多次重复的通过率、两版并排的矩阵。

**为什么这个偏差不妨碍你现在要做的判断**：全量注入让两组都偏乐观，而你要看的是**差值**（v0.1 vs v0.2、with vs without）。系统性偏差在做差时大部分抵消，相对比较仍然有效。但绝对分数不能对外当成"这个 skill 的效果是 X 分"。

**修正 12.3 的一条强判断**：上一轮说 skill-up"必须先让产出落盘才能测"，说过头了。它的断言器也认"引擎说了什么"，纯文本产出可以退回关键词 + `script` judge。它真正的问题不是测不了，而是分项信息更少、引擎依赖更重。这里撤回。

**三个问题决定路线，按顺序答：**

1. 你现在要回答的是"改完有没有变差"，还是"有没有被加载 / 误触发"？前者 → 纯 prompt 路线够用；后者 → 必须 agent 路线。
2. 团队能不能稳定拿到一个 agent 引擎（Claude Code / Codex / OpenCode）的额度？不能 → 就停在纯 prompt 路线，不要为了"选型正确"去装一个现阶段还问不出问题的引擎。
3. 要不要测逐轮门控（"只提最少必要问题"）？要 → 只有 skill-up 的 `input.turns` + `post_condition` 做得干净，等它出 v1 再用。

结论不变，但口径收紧：**主线 = promptfoo 纯 API 做质量回归（今天就能跑）；支线 = agent 路线做加载与触发（条件成熟再上，promptfoo 换 provider 或 skill-up 二选一）。**

### 12.9 结论修订：主选改为 skill-up（2026-10-19 第二次修订）

**改判。** 上一轮我把 skill-up 排除在主线之外，理由是"它的断言依赖 fixture 工作区产物，纯文本 skill 要落盘才能测"。读完它的 README 后，这条理由不成立，我撤回。三条推翻点：

1. `environment.type: none` + `skills` 就是纯文本 skill 的标准形态，不需要 fixture、不需要 Docker、不需要落盘。我把"workspace evaluation"当成了它唯一的评测模式，实际它只是三种模式之一。
2. **with / without 是它的原生能力**：Skill evaluation 装 skill 跑，Agent evaluation 显式 `skills: []` 不装 skill 跑同一批 case，直接给 lift。不用像 promptfoo 那样靠两份 prompt 手工近似。
3. `skill-up import ./evals/evals.json` 直接吃 Anthropic 格式——你现在这份 9 条用例就是照那个写的，迁移不是重写。

**决定性问题不在断言，在"读没读 references"。**

这个 skill 是 `51 行 SKILL.md + 3 篇 references 按需读取` 的结构，规则是这样分发的：

- 设计动作、颗粒度、证据 → `goal-judgments.md`
- 交付前审查 → `handoff-and-review.md`
- 既有课程还原 → `observed-patterns.md`

它最真实的故障不是"写得不专业"，是**模型没打开这三篇就凭常识写了一份很像的输入包**。而 prompt.txt 方案把 21KB references 全量塞进 system prompt，等于替模型把这个动作做完了——这个故障在评测里**结构上不可能出现**。结果是你能拿 9/9，上线照样翻车。

skill-up 把 skill 装进真引擎、由引擎自己决定读不读，才看得见这件事。这一条对别的 skill 也许只是加分，对你这个 skill 是分水岭。

**顺带修正第二处：断言表达力我之前说反了。** D1–D9 里 7 条就是关键词形状——

| 硬规则 | skill-up 写法 |
|---|---|
| D1 五节齐全 | `expect.must_contain: [五节关键词…]` |
| D2 七列齐全 | `expect.must_contain: [目标编号, 交接采用目标原文, 适用情境, 主要学习证据, 质量要求, 程度建议, 依据与确认状态]` |
| D3 原句逐字 | `expect.must_contain: ["LO2 理解客户价值"]` |
| D4 缺口标记 | `expect.must_contain: ["【待补充】", "【待核实】"]` |
| D6 / D7 禁语 | `expect.must_not_contain: [已联系, 已取得支持, 已确认架构, 提升销量, 保证 ROI]` |
| D9 不排模块 | `expect.must_not_contain: [模块一, 第1天, 课时分配]` |
| D5 百分比差集 | `judge: type: script`（读输入与输出做正则差集） |
| D8 候选/确认分离、R1–R7 | `judge: type: agent_judge` + 中文 rubric |

7 条硬规则不需要写代码，这正是"表达力和判据形状对齐"，不是我上一轮说的"退化成 0/1"。

**不粉饰的代价（三条，按风险排序）**

1. **要一个引擎。** `claude_code` / `codex` / `qodercli` / `qwen_code` 之一，或 `engine.custom`。GitHub Action 接受 `api-key` + `base-url` + `provider`，说明引擎通常可以指向兼容端点（DeepSeek 有 Anthropic 兼容入口），但这条路我没在你的机器上验过，**先把这一步跑通再谈别的**。
2. **schema 还是 `v1alpha1`。** 会变，别把它写进对外承诺。
3. **报告颗粒度是"一条 case 一判"，不是 37 条断言的分数矩阵。** 如果你后面确实需要"哪一条断言退化"的逐项看板，再补 promptfoo 做旁路，不作为主。

**落地三步（不要手写 case）**

```bash
# 1. 装 CLI（本机沙箱内 github 直连被拦，这一步需要你在正常终端执行）
curl -fsSL https://raw.githubusercontent.com/alibaba/skill-up/main/install.sh | bash

# 2. 把现有 9 条用例转成 skill-up 的 YAML（自动，不猜 schema）
skill-up import ./evals/evals.json --output ./evals
skill-up validate ./evals/eval.yaml

# 3. 按上面那张表，把 7 条硬规则从自然语言改写成 must_contain / must_not_contain，
#    再设 engine 与 environment.type: none，跑基线
skill-up run ./evals/eval.yaml
```

第 3 步改完之前不要下结论——`import` 出来的 judge 仍是自然语言，颗粒度和现在没区别。

**最终口径**：主选 skill-up（真加载 + 原生 with/without + 用例文件可读）；promptfoo 只在两种情况下用：①你暂时拿不到任何引擎，需要先用纯 API 拿一个降级基线；②以后要 37 条断言的逐项分数矩阵。

### 12.10 源码级核验：agent-skills-eval 到底能测什么（2026-10-19）

读了 `~/Desktop/test_frame/agent-skills-eval-main` 的 src，逐条对上你的需求。**结论：仍然选 skill-up；agent-skills-eval 只作为拿不到引擎时的降级基线。**

| 你的需求 | 源码位置 | 实际行为 | 判定 |
|---|---|---|---|
| references 按需读取 | `skill.ts:131-135` `readReferences()` 递归读全部 `.md`；`run-eval.ts:79-83` 拼进 `<references>` | 静态全量注入，模型没有"选择读不读"的动作 | ✗ |
| with / without | `run-eval.ts:192` `mode === "with_skill" ? render : undefined` | 两侧同 prompt，只差 system，干净 | ✓ |
| 确定性断言 | `grade.ts:390-428`：只有 `runToolAssertions` 是本地判；`tool_assertions` 只认 tool call | 本 skill 不调工具 → **一条确定性断言都没有** | ✗ |
| 多次采样 | 全局无 `repeat` / `seed`，只有网络 `retry`（`openai-compatible-provider.ts:233`） | 单样本 | ✗ |
| 多轮（最少必要问题） | `run-eval.ts:210` 一次 `completeChat` | 单轮，无 agent 循环 | ✗ |
| 判分粒度 | `grade.ts:5-14` `AssertionResult{passed,evidence}` | 二值 pass/fail，无 1–5 分，R1–R7 加权算不出 | ✗ |
| 输入文件 | `run-eval.ts:101-108` `inlineFiles()` | 内联成 `<file>` 文本，可用 | ✓ |

**两个关键推论：**

1. 你的 37 条断言在这里会全部变成"一次 judge 调用里的 37 条自然语言条目"。两万字输出 + 37 条判据一次读完，判官漏看七列中的一列几乎必然发生——而这恰好是 D2 这种"缺一列下游就解析不了"的硬规则。
2. 它的 CHANGELOG 里 Unreleased 写着"experimental native-runtime lifecycle … Native adapters and CLI integration remain pending"。作者自己也在往真实 runtime 走，说明纯注入是已知不足，只是还没落地。

**它仍然值得保留的理由（不贬低）**：零门槛（npx + OpenAI 兼容 key，今天就能跑）、artifact 契约清晰（`iteration-N/{with_skill,without_skill}/grading.json`）、HTML 报告能直接给业务方看。所以定位是"降级基线 / 报告层参考"，不是主评测。

**分工建议（最终）**：skill-up 主（真加载 + `must_contain` 硬规则 + 原生 with/without）；agent-skills-eval 只在你暂时拿不到任何 agent 引擎时，用来先拿一个"judge 版"的粗 lift；promptfoo 不装。
