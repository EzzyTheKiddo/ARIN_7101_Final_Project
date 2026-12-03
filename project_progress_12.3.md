# 项目进度报告｜2026 年 11 月 30 日

**开发与 demo 链路已跑通，M1/M2 十题联审全部通过，M5 的 E1–E4 八张开发图已可从主线生成。** 正式准备包技术预检通过。正式实验仍待 M3 统计确认、全员种子披露和版本批准，60 条正式对话尚未启动。[成员验收指南](deliverables/M4_MEMBER_ACCEPTANCE_20261130.md) · [正式准备包状态](deliverables/m4_formal_preparation_20261126/readiness.json) · [正式登记](team_workspace/formal_runs.json)

## 运行记录

下表保留了此前基于 `66febdb` 的完整重跑记录，使用 Python 3.11.7。运行 ID 以 `local_recheck_20261130_` 开头，产物由运行者保存在 `outputs/`。成员可用新的 run ID 复跑，具体命令见 [实验运行说明](docs/EXPERIMENT_EXECUTION.md) 和 [M4 工作流](docs/M4_FORMAL_WORKFLOW.md)。

| 验证项 | 结果 |
|---|---|
| Notebook 与接口 | Notebook 49 个单元通过结构检查，27 个代码单元按默认开发开关执行无报错。M1–M3 接入自检通过。合入 #15 后，主线独立脚本提供读表、制图和导出三个接口；准备包绑定的 Notebook 仍有三个 M5 占位函数。 |
| 主线测试 | `unittest discover` 默认执行的 104 项通过，依赖历史 demo 的 5 项跳过。用重跑的 demo 补测时，3 项通过，2 项历史固定值检查因 stable 的小幅复现差异失败，待 M3/M4 对账。 |
| 完整开发 `local_recheck_20261130_development` | 六条对话、1,800 题、7,200 行四臂评价、25,200 行回放、42 行对话指标。与准备包的四臂评价逐值对齐，构造耗时单独记录。 |
| 完整 demo 和 E1 `local_recheck_20261130_demo` / `local_recheck_20261130_e1` | 12 条对话、14,400 行四臂评价、50,400 行回放。独立重建的 84 行对话指标与本次 E1 输出一致，最大绝对差为 `5.68e-14`。 |
| 阶段验证与完整 E2 `local_recheck_20261130_e2` | E0–E7、E5d 和 A 共 10 个小规模入口全部通过。完整 E2 的两种特征配置各有 25,200 行回放，按题型选臂比例独立复算通过。 |
| M5 开发出图 `local_recheck_20261130_m5` | 在 `m5-implementation`（`3c84750`）运行。29 项测试通过，八张开发图重绘通过，41 项输出哈希匹配。 |
| 正式准备包 | 十题联审为 10/10 `pass`，未签版本已刷新并通过技术预检，46 项文件哈希匹配。[联审表](deliverables/m4_formal_preparation_20261126/audit_review.csv) · [准备包清单](deliverables/m4_formal_preparation_20261126/package_manifest.json) |

**本轮 PR 复核。** 在合并提交 `03b3d61` 上运行 M5 的 29 项测试，全部通过。通过命令行读取发布包的 46 个源文件，生成八张开发图；每张均有 PNG、SVG 和对应 CSV，导出清单中 41 项文件的 SHA-256 全部匹配。图的输入是每场景三条对话的开发汇总数据。完整 demo 和 formal 原始归档仍需单独读档验收。[PR #15](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/15) · [主线制图入口与复现命令](docs/M5_VISUAL_WORKFLOW.md)

## 归档与交接

- M3 已从历史 E1 demo 的 84 行对话指标复算主效应、区间和探索性比较。历史原始 ZIP 供 M3 从逐题回放独立重建指标，也供 M5 核对图表。[M3 统计复核记录](deliverables/m4_formal_preparation_20261126/M3_STATISTICS_REVIEW_20261129.md) · [历史 E1 demo 归档](deliverables/M4_archive_handoff_20261130.md)
- M4 已核对 M1 原包及 M2 四臂表的来源和题目键。五份成员验收包与两份完整运行包已登记，待分发和接收方回执。[技术接收记录](deliverables/M4_M1_acceptance_20261130.json) · [七包索引](deliverables/m4_member_handoffs_20261130/README.md)

## M1–M5 进度和下一次交付

| 成员 | 已完成及验证范围 | 下一步与接收人 |
|---|---|---|
| **M1 · 原包已交付** | 六条原始对话、1,800 题及真值核查已归档，M4 已完成技术接收核验。与 M2 的十题联审均已通过。 | 与 M2/M4 记录实际使用的归档版本；向 M5 确认近期题、历史题和同值复述中哪些用于背景页。[原始包](deliverables/m1_development_20261109) · [接收证据](deliverables/M4_M1_acceptance_20261130.json) |
| **M2 · 十题联审完成** | 7,200 行四臂评价已与 M1 原题对齐，40 条抽查策略记录可重建。协作表与准备包均记录 10/10 通过，开发检索候选数保留 8。 | 向 M3/M4 确认使用的四臂表、策略配置与终版联审表哈希，收取实际版本回执。[最终联审表](deliverables/m4_formal_preparation_20261126/audit_review.csv) · [接口决策](team_workspace/interface_decisions.md) |
| **M3 · 对话级复核完成** | 历史 E1 demo 的 84 行对话指标已用于复算效应及区间。完整重跑的逐题聚合可复现本次输出；stable 主效应在历史包为 +0.049741，在重跑包为 +0.049672，abrupt 两者均为 +0.062056。 | 接收历史 demo 的 50,400 行回放后独立重建 84 行指标，与 M4 定位 stable 的两项历史固定值测试差异；确认 0.02 效用阈值后更新统计检查表。[M3 复核记录](deliverables/m4_formal_preparation_20261126/M3_STATISTICS_REVIEW_20261129.md) · [待确认项](deliverables/m4_formal_preparation_20261126/statistics_review.json) |
| **M4 · 正式实验待冻结** | E0–E7 开发结果、12 条对话的 E1 demo 和七份交接 ZIP 的索引已交付。本轮准备包技术预检通过，正式登记为空。 | 分发历史归档并收取 M3/M5 的回执；收齐统计确认、全员已用种子披露和同一版本的批准后，冻结、登记并运行 60 条正式对话。[交接包索引](deliverables/m4_member_handoffs_20261130/README.md) · [确认清单](deliverables/m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) |
| **M5 · 开发制图已入主线** | Fang Ruiyu 提交的脚本可从已发布的开发汇总包生成 E1–E4 八张图、支持表和解读。本地完整 E2 重跑也已复算按题型选臂比例，当前八图展示总体选臂比例。 | 与 M3/M4 逐图核对支持表、区间和解释；取得原始归档后复核并接入 E2 按题型选臂展示，补齐 demo/formal 读档。正式结果验收后生成最终图表、slides 和视频。[主线制图说明](docs/M5_VISUAL_WORKFLOW.md) · [提交清单](deliverables/SUBMISSION_CHECKLIST.md) |
