# 项目进度报告｜2026 年 12 月 3 日

## 当日实验完成后

正式 E1 已完成并通过归档核验。stable 和 abrupt 各 30 条对话，CTS 相对开发固定臂的效用差为 +0.04494 和 +0.05431。E2、E3、A1–A7 基于同一归档完成探索性补充，历史 E2 环境差异已复现。M3/M5 成员验收待完成。

[实验报告与核验](deliverables/m4_experiment_results_20261203/README.md) · [正式运行登记](team_workspace/formal_runs.json)

## 当日启动前的记录

以下保留发布 #17 后、正式 E1 启动前的记录。

**M3 已完成历史 E1 demo 的逐题统计复核，M5 已将 E1–E7、E2 按题型选臂及完整 demo 的制图入口接入主工作本。正式实验仍未冻结或启动。** 当前最先要解决的是工作本版本绑定：M5 接入后，正式准备包保存的旧工作本与当前源码哈希不同。12 月 3 日技术预检未通过，M4 需在最终工作本上重建或重新核验证据，再征集五人对同一版本的批准。[本次预检](deliverables/m4_formal_preparation_20261126/readiness.json) · [正式运行登记](team_workspace/formal_runs.json)

### 相比 11 月 30 日的变化

| 交付 | 仓库证据与本轮复核 |
|---|---|
| [#16 · M3 历史逐题复核](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/16) 已在远端合并 | M3 记录已接收历史 E1 demo ZIP，核对清单中 29 个文件，按所选臂核对 50,400 行回放，重建 84 行对话指标，最大绝对差为 5.68 × 10⁻¹⁴。主比较、区间和效用分解在 10⁻¹² 容差内复现。本轮回读的检查表为 `confirmed: true`，0.02 效用阈值仍待团队决定。[复核记录](deliverables/m4_formal_preparation_20261126/M3_STATISTICS_REVIEW_20261129.md) · [检查表](deliverables/m4_formal_preparation_20261126/statistics_review.json) |
| [#17 · M5 完整制图与 Notebook 接入](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/17) | 三个 M5 接口已接入主本，49 个单元通过结构检查，M1–M5 的占位接口均为零。本轮在本机修复了 demo 报告筛选最后一个时间点时的 pandas 错误，重跑 69 项 M5 测试，并通过命令行验证三组导出。[统一入口](scripts/m5_pipeline.py) · [复现命令](docs/M5_COMPLETE_WORKFLOW.md) |
| 正式准备包 | 11 月 30 日通过预检的工作本哈希以 `16cf1b9f` 开头，当前工作本为 `a8f7d730`。预检报告开发数据与代码绑定不一致；已同步预检结果和文件清单。成员披露与正式批准仍待完成，登记为 `[]`。[准备包清单](deliverables/m4_formal_preparation_20261126/package_manifest.json) · [冻结步骤](deliverables/m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) |

### 启动前的 M5 导出

| 输入 | 图数 | CSV 数 | 已复核的文件哈希数 |
|---|---:|---:|---:|
| 仓库发布的 E1–E7 开发汇总，每场景 3 条开发对话 | 15 | 44 | 92 |
| 11 月 30 日本地完整 E2 重跑，两种特征设置的按题型选臂比例 | 1 | 8 | 23 |
| 11 月 30 日本地完整 demo，每场景 6 条对话 | 6 | 41 | 67 |

三组共 **22 张图、93 份 CSV**。每张图的 PNG、SVG 和对应数据表均已核对，报告中的本地链接可解析。历史发布汇总与两份本地重跑使用各自的来源清单。formal 读取路径目前仅有测试证据，正式运行登记仍为空。[M5 交接说明](deliverables/M5_TECHNICAL_HANDOFF_20261202.md) · [11 月 30 日主线报告](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/40eb87f/project_progress_11.30.md)

### 启动前的各成员进度

| 成员 | 当前进度 | 后续工作与接收人 |
|---|---|---|
| **M1 · 原包与十题联审已完成** | 六条原始开发对话、1,800 题真值及分布表已归档，M4 已完成技术接收。M5 已将 `130000/t=0` 和 `t=2` 的近期题、历史题作为背景候选案例对账。 | 与 M2/M4 记录实际接收的原包版本；与 M5 确定背景页最终采用的例子，确认前缀、答案和证据位置。[原始包](deliverables/m1_development_20261109) · [技术接收](deliverables/M4_M1_acceptance_20261130.json) |
| **M2 · 四臂表与联审已完成** | 7,200 行评价可回连 1,800 道原题，40 条抽查策略已有重建证据。协作表和准备包均为 10/10 通过；开发候选数保留 8。 | 向 M3/M4 确认实际消费的四臂表、策略配置和终版联审表哈希，收取接收人回执，补齐个人种子披露。[联审表](deliverables/m4_formal_preparation_20261126/audit_review.csv) · [接口决策](team_workspace/interface_decisions.md) |
| **M3 · 历史逐题统计已确认** | 已用历史回放核对 12 条对话、七种方法及算法种子 17/37 的完整轨迹，确认先在轨迹内平均 300 题，再在对话内平均种子的统计口径。 | 与团队定案 0.02 阈值；与 M4/M5 区分历史归档复现和不同环境下的重跑差异。新版本冻结前核对待批方案，正式运行后复核正式效应表。[统计复核](deliverables/m4_formal_preparation_20261126/statistics_review.json) |
| **M4 · 需更新源码与证据绑定** | 已交付 E0–E7 开发结果、E1 demo 与 60 条正式对话草案。M3 已收到历史 E1 demo；五份成员包与两份原始归档已有索引。 | 优先按当前工作本核验或重生成开发证据，更新未签快照与批准请求，复跑预检。向 M5 交付历史开发原包，收齐回执、种子披露和全员同版批准后，再冻结、登记和运行。[交接包索引](deliverables/m4_member_handoffs_20261130/README.md) · [正式流程](docs/M4_FORMAL_WORKFLOW.md) |
| **M5 · 当前数据制图已接入主线** | 已从开发汇总生成 E1–E7 十五图，完成本地 E2 题型补充图与 demo 六图。发布记录中，本地 E2 与历史汇总对照有 10/140 项指标超过 10⁻⁹，均属默认 CTS。 | 接收 M4 历史原包后按逐题动作和执行快照定位差异，与 M3/M4 逐图确认统计及解释，完成成员签收。待正式归档后生成最终图表、slides 和视频。[E2 对账说明](docs/M5_E2_LOCAL_REPRODUCTION.md) · [提交清单](deliverables/SUBMISSION_CHECKLIST.md) |
