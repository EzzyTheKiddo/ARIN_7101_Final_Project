# 项目进度报告｜2026 年 11 月 30 日

**开发与 demo 链路已跑通，M1/M2 十题联审全部通过，M5 八张开发图已在成员分支复现。** 正式准备包技术预检通过。正式实验仍待 M3 统计确认、全员种子披露和版本批准，60 条正式对话尚未启动。[成员验收指南](deliverables/M4_MEMBER_ACCEPTANCE_20261130.md) · [正式准备包状态](deliverables/m4_formal_preparation_20261126/readiness.json) · [正式登记](team_workspace/formal_runs.json)

## 运行记录

主线验证基于 `66febdb`，使用 Python 3.11.7。运行 ID 以 `local_recheck_20261130_` 开头，产物由运行者保存在 `outputs/`。成员可用新的 run ID 复跑，具体命令见 [实验运行说明](docs/EXPERIMENT_EXECUTION.md) 和 [M4 工作流](docs/M4_FORMAL_WORKFLOW.md)。

| 验证项 | 结果 |
|---|---|
| Notebook 与接口 | Notebook 49 个单元通过结构检查，27 个代码单元按默认开发开关执行无报错。M1–M3 接入自检通过。M5 成员分支提供独立的读表、制图和导出脚本。 |
| 主线测试 | `unittest discover` 默认执行的 104 项通过，依赖历史 demo 的 5 项跳过。用重跑的 demo 补测时，3 项通过，2 项历史固定值检查因 stable 的小幅复现差异失败，待 M3/M4 对账。 |
| 完整开发 `local_recheck_20261130_development` | 六条对话、1,800 题、7,200 行四臂评价、25,200 行回放、42 行对话指标。与准备包的四臂评价逐值对齐，构造耗时单独记录。 |
| 完整 demo 和 E1 `local_recheck_20261130_demo` / `local_recheck_20261130_e1` | 12 条对话、14,400 行四臂评价、50,400 行回放。独立重建的 84 行对话指标与本次 E1 输出一致，最大绝对差为 `5.68e-14`。 |
| 阶段验证与完整 E2 `local_recheck_20261130_e2` | E0–E7、E5d 和 A 共 10 个小规模入口全部通过。完整 E2 的两种特征配置各有 25,200 行回放，按题型选臂比例独立复算通过。 |
| M5 开发出图 `local_recheck_20261130_m5` | 在 `m5-implementation`（`3c84750`）运行。29 项测试通过，八张开发图重绘通过，41 项输出哈希匹配。 |
| 正式准备包 | 十题联审为 10/10 `pass`，未签版本已刷新并通过技术预检，46 项文件哈希匹配。[联审表](deliverables/m4_formal_preparation_20261126/audit_review.csv) · [准备包清单](deliverables/m4_formal_preparation_20261126/package_manifest.json) |

## 归档与交接

- M3 已从历史 E1 demo 的 84 行对话指标复算主效应、区间和探索性比较。历史原始 ZIP 供 M3 从逐题回放独立重建指标，也供 M5 核对图表。[M3 统计复核记录](deliverables/m4_formal_preparation_20261126/M3_STATISTICS_REVIEW_20261129.md) · [历史 E1 demo 归档](deliverables/M4_archive_handoff_20261130.md)
- M4 已核对 M1 原包及 M2 四臂表的来源和题目键。五份成员验收包与两份完整运行包已登记，待分发和接收方回执。[技术接收记录](deliverables/M4_M1_acceptance_20261130.json) · [七包索引](deliverables/m4_member_handoffs_20261130/README.md)

## M1–M5 下一步

| 成员 | 待完成事项 |
|---|---|
| M1 | 确认原始开发包接收版本，并向 M5 确认背景页实例。[M1 开发包](deliverables/m1_development_20261109) |
| M2 | 与 M3/M4 核对四臂表、策略版本和十题联审回执。[成员验收指南](deliverables/M4_MEMBER_ACCEPTANCE_20261130.md) |
| M3 | 收到历史 demo 后按逐题回放独立重建对话指标，与 M4 完成归档对账及 `0.02` 效用阈值确认。[统计检查表](deliverables/m4_formal_preparation_20261126/statistics_review.json) |
| M4 | 分发历史原始包并收齐回执、统计确认及成员种子披露，刷新待签版本。全员批准后冻结、登记并运行。[人工确认清单](deliverables/m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) |
| M5 | 复核原始开发与 demo 归档，接入 E2 按题型选臂展示并合入主线。正式结果验收后完成最终图表、slides 和视频。[M5 分支交付](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/10) · [提交清单](deliverables/SUBMISSION_CHECKLIST.md) |
