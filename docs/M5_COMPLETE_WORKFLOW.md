# M5 2026-12-02 技术交付：读取、制图与核验

负责人：Fang Ruiyu。历史记录日期：2026-12-02。

2026-12-04 更新：正式 E1 与千问结果已接入，最新运行入口见 [正式 E1/千问流程](M5_RESULTS_WORKFLOW.md)。以下内容保留 12 月 2 日的交付与当时状态。

M5 的三个 Notebook 接口已接入，当前可用数据的制图与核验已完成。交付包含开发汇总的 E1–E7 十五张图、本地 E2 题型补充图，以及本地完整 demo 的六张图。历史来源、本地复现和 demo 分别保存；它们没有合并计算样本量。正式实验和人工验收仍待上游与成员完成。

## 查看本次结果

打开 `outputs/development/m5_review_20261202/index.html` 可进入三组结果。每组都包含 PNG、SVG、CSV、Markdown 解释和来源清单。

| 结果组 | 输出目录 | 来源与样本 |
|---|---|---|
| E1–E7，15 图 | `outputs/development/m5_e1_e7_reviewed` | `deliverables/M4_full_development_20261126`；每场景 3 条已见开发对话 |
| E2 题型，1 图 | `outputs/development/m5_e2_query` | 本地完整 E2；每场景 3 条开发对话，两个特征设置 |
| 完整 demo，6 图 | `outputs/demo/m5_demo_reviewed` | 本地 `m5_local_demo_20261202`；每场景 6 条 demo 对话 |

旧 v1/v2/v3、旧总览及 ZIP 已按用户要求清理。用户随后自行重画三组结果；本轮检查补齐 E3 支持表、更新旧说明并补充 demo 逐图解释，修正版使用上表目录。用户生成的 `m5_e1_e7` 和 `m5_demo` 保留作对照，未重新运行实验。详细证据见 [生成内容检查](M5_GENERATED_REVIEW_20261202.md)。

## 统一入口

在仓库根目录、项目 Python 环境中运行。以下输出 ID 是示例，每次须换成尚不存在的名字。

```powershell
& .\.venv\Scripts\python.exe -X utf8 scripts/m5_pipeline.py --source-run deliverables/M4_full_development_20261126 --render-id m5_published_new

& .\.venv\Scripts\python.exe -X utf8 scripts/m5_pipeline.py --source-run outputs/demo/m5_local_demo_20261202 --render-id m5_demo_new

& .\.venv\Scripts\python.exe -X utf8 scripts/m5_pipeline.py --source-run outputs/development/m5_local_e2_20261202 --render-id m5_e2_new
```

只画图不需要重新生成实验数据。要重建本地 demo，先执行 `python scripts/run_m4_demo.py --run-id m5_local_demo_new`，再把其路径传给统一入口。完整 E2 的生成命令及历史差异见 [E2 本地复现说明](M5_E2_LOCAL_REPRODUCTION.md)。原 `m5_query_selection.py` 仍可用于生成带历史指标对照的 E2 补充报告。

```python
from scripts.m5_pipeline import load_verified_run, build_figures, export_visual_evidence
import matplotlib.pyplot as plt

source = "deliverables/M4_full_development_20261126"
results = load_verified_run(source)
figures, tables = build_figures(results, results["config"])
try:
    output = export_visual_evidence(figures, tables, source, "m5_new_id")
finally:
    for figure in figures.values():
        plt.close(figure)
```

读取与导出都核验明确指定的来源。输出按来源模式写入 `outputs/development`、`outputs/demo` 或 `outputs/formal`，拒绝覆盖已有目录。formal 读取只核验已存在的归档，不生成对话、不冻结计划、不登记正式运行。

## 在 Notebook 中使用

1. 打开 release Notebook，选择项目 `.venv` 内核并重新启动内核。
2. 运行共享环境检查单元 `shared-environment-check`，然后运行 M5 接口单元 `m5-visualization-skeleton`。无需运行 M1–M4。
3. 在 `m5-checks-workspace` 设置 `M5_SOURCE_RUN`、新的 `M5_RENDER_ID` 和 `M5_RENDER = True`，执行该单元。
4. 查看打印的输出目录。提交工作本前恢复开关、清空输出，再运行结构检查。

工作本默认 `M5_RENDER = False`，防止运行全部单元时重复生成文件。2026-12-02 已在新 Jupyter 内核中仅运行共享环境及两个 M5 代码单元，成功导出十五张图。仓库工作本保持无输出；执行副本仅保存在本次技术证据中。

## 各图回答的问题

原 E1–E4 八图的定义见 [原制图说明](M5_VISUAL_WORKFLOW.md)。新增部分如下。

| 图 ID | 内容与解释边界 |
|---|---|
| E5_effects | 候选数、组件、算法种子数、预算的效用变化；CTS 与 resolved_tfidf 分别展示；统一为变体减默认 |
| E5_aliases | 别名归一化在两种题型及问题/证据措辞组合中的作用；方向为完整减无归一化 |
| E5_randomness | 对话内算法种子效用标准差；增加算法种子不增加独立对话数 |
| E6_effects | 先验精度、重拟合间隔分别变化的效用差；不推断参数联合设置的效果 |
| E6_refits | 拟合次数与效用的取舍；次数不等于真实运行时延 |
| E7_effects | 十种环境变化相对默认的效用差；同 seed 不保证生成的历史相同 |
| E7_relative | 同一环境中 CTS 对固定参照、TS、RuleRouter 的均值差；无置信区间 |
| E2_query_selection | 本地 E2 的近期/历史题选臂比例；有效对话等权，零比例与缺失题型分开 |
| Raw_overview / Raw_effects | 完整归档的七方法五指标、三个配对效用比较 |
| Raw_decomposition | 准确率分量与成本分量；二者组成均值效用差，不能拆解区间端点 |
| Raw_selection / Raw_temporal / Raw_groups | 题型选臂、累计差、阶段与题型分层；均保留探索性限定 |

`audit/cases.json` 另提供可追踪的 demo 成功/失败实例。在相应结果存在时，按场景和题型选排序后的首个 CTS 成功和失败；记录 seed、题号、选臂、题目、gold、证据位置及公开前缀。这是例子选择规则，不是典型性或成功率估计。

## 核验范围

发布汇总：核对 46 个绑定文件、E1–E7 配置和来源、对话数、算法种子数、配对差、均值、比例与方向。E5–E7 区间沿用发布值；子组表仅核对哈希、网格、计数、方向和区间格式，未从历史原始数据独立重算。

完整开发/demo：验证逐文件哈希、执行快照、种子、逐题元数据、四臂与七方法回放网格、效用公式。独立重建对话指标及固定参照，按归档配置复算主比较与 TS 对固定参照的 bootstrap 区间，并与存在的归档区间表对账。对 CTS–TS/RuleRouter、过程和子组分析复用项目统计函数，没有执行归档中的代码。

formal：对归档内的冻结计划、代码、六项证据和技术检查快照做只读核验，支持迁移后的目录。新版运行在归档后进入成员验收。读取历史归档时校验该版本保存的审批快照。

## 实际验证

```powershell
& .\.venv\Scripts\python.exe -m unittest discover -s scripts -p "test_m5*.py"
& .\.venv\Scripts\python.exe -X utf8 scripts/validate_release.py
```

2026-12-02：69 项 M5 测试通过（原 29 项、E2 的 17 项、统一读取与扩展 23 项，包含本轮新增的发布导出依赖检查）。49 个 Notebook 单元通过结构/语法/空输出检查；M5 未实现接口为 0。新内核独立运行通过。本地 demo 完整核验 12 条对话、14,400 行四臂结果、50,400 行回放和 84 行对话指标。图像已检查标签、图例、区间、负值和来源说明。

测试使用临时合成输入或已跟踪的发布汇总，不依赖被忽略的本地实验输出。结构检查不证明算法或研究结论正确。当前结果的代码快照和文件哈希保存在各输出目录，本轮核对记录保存在总览页 audit 目录。此前新内核运行证据是历史检查记录，未在本轮重复执行。

## 版本、共享和待办

本次仅修改三个 M5 Notebook 单元，M1–M4 和共享单元未改。工作本整体哈希已经改变，M4 需要在最终版本确定后刷新正式准备材料的绑定；旧批准对象不能用于批准新版本。变动已写入接口决策表，接收人确认待完成。

`outputs/` 仍被 Git 忽略。代码和说明可正常提交；共享当前结果时需另行打包。此前的 `M5_technical_delivery_20261202.zip` 已按清理要求删除，本次未重建。制图命令只生成各自的结果目录，不会自动生成 ZIP 或检查总览，也不能替代 M4 的历史原始 ZIP。

剩余工作需要实际材料或成员参与：历史原包逐题差异核对、正式结果到达后的读取与制图、Fang Ruiyu 对统计口径和解释的复核、组员签收及版本批准。slides、视频和最终提交材料不在本次制作范围。

代码、测试及文字初稿由 Codex 协助生成；研究解释按 academic-humanizer 审阅，保留数值、公式、来源与 AI 辅助声明。
