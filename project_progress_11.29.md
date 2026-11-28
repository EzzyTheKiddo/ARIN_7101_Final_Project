# 项目进度报告｜2026 年 11 月 29 日

**M1 原始开发数据已进入主线，M5 已在成员分支实现 E1–E4 开发图表。正式实验仍在冻结前。** 本轮准备包技术预检通过，但 M1/M2 的十题联合判定仍全部为 `pending`，M3 统计复核、五人已用种子披露和版本批准仍待完成。`formal_runs.json` 为 `[]`，预留的 60 条正式对话尚未运行。[正式准备包](deliverables/m4_formal_preparation_20261126) · [正式登记](team_workspace/formal_runs.json)

## 相比 11 月 27 日的变化

| 交付 | 本轮核对结果 |
|---|---|
| [#11 · M1 原始开发包](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/11) 合入 `main` | 已从 Git 内的 gzip 读回 stable 的 130000–130002 和 abrupt 的 130100–130102，每条 300 题。主线生成器重生成的六条对话逐条相同，独立真值核查的 1,800 条逐题结果及按场景、状态汇总的分布表均与归档匹配。[原始归档](deliverables/m1_development_20261109) |
| M1→M2/M4 数据交接 | 准备包开发表中的 7,200 行四臂记录均可按 `(seed,t)` 匹配原题；问题文本、场景、题型和状态一致。以 130000 的第 2 题（从 0 计）为例，在截至消息 42 的公开前缀中，消息 21 给出 P4 的语言值 `V130000000022`；最近三条消息没有这条事实。M2/M4 可用同一题完成接收复核。[M1 交接说明](deliverables/M1_notes.md) |
| [#10 · M5 开发可视化](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/10) 已合入 `m5-implementation` | 分支记录交付 E1–E4 八张开发图、配套数据表和解读。此次在该分支提交 `3c84750` 的独立检出内容上重跑 29 项 M5 测试，全部通过。主线结构检查仍显示三个 M5 占位接口；生成的原始图包本轮未逐图验收。[分支交付记录](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/3c84750/deliverables/M5_notes.md) |

主线工作本的 49 个单元通过结构检查，M1–M3 小型接口测试全部通过。M4 的完整开发实验和 E1 demo 沿用 11 月 27 日已核验的结果。本轮没有重跑参数网格或完整 demo；完整开发轨迹 ZIP 和原始 demo 的接收仍待 M3/M5 确认。[11 月 27 日报告](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/ccb54a0/project_progress_11.27.md) · [开发结果与适用范围](docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md)

## M1–M5 当前进度与下一步

| 成员 | 当前进度 | 下一次交付及接收人 |
|---|---|---|
| **M1 · 待复核** | 已归档原始对话、数据字典、真值审计、分布表及环境记录；已提供近期题、历史题、同值复述三例。 | 本人确认贡献与逐题意见，和 M2 逐题定案；请 M2/M4 记录对原包的接收结果，请 M5 确认背景页采用哪些实例。[交接记录](deliverables/M1_notes.md) |
| **M2 · 待复核** | 六条开发对话的四臂表已与 M1 原包对齐。40 条抽查策略记录已有重建证据；8/9/12 个检索候选的比较已完成，开发默认保留 8。 | 与 M1 在十题协作表上逐项记录联合结论；向 M3/M4 确认开发表、策略配置及审查表版本，由 M4 将终版绑定进准备包。[审查表](team_workspace/m2_handoff/audit_review.csv) · [接口决策](team_workspace/interface_decisions.md) |
| **M3 · 待统计复核** | 七种方法已接入回放；方法检查、E1 对话级差值和效用分解已交付。 | 冻结前向 M4 确认对话内算法种子平均方式、两个场景的主比较、95% 与 97.5% 区间及探索性比较。正式运行后再复核同一归档的效应表。[方法检查](deliverables/m4_formal_preparation_20261126/method_checks.json) · [验证表](deliverables/m4_formal_preparation_20261126/validation_tables) |
| **M4 · 正式实验待冻结** | E0–E7、A1–A7 的开发结果和 12 条对话的 E1 demo 分析已交付。正式准备包预留每场景 30 条对话；本轮预检显示尚未冻结、尚未批准执行。 | 向 M3/M5 共享原始归档及校验和；收齐联合判定、统计复核和全员种子披露。核验最终代码和证据、取得五人批准后，登记并运行正式实验，再将同一归档交 M3/M5。[冻结清单](deliverables/m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) |
| **M5 · 分支开发图已实现，主线待集成** | 独立脚本已覆盖开发证据读取、制图和导出；分支有八图的生成流程、测试和解读记录。正式图表、全组 slides 和视频仍待交付。 | 请对应成员复核开发图与支持表，接收 M1 背景实例、M4 完整轨迹后补 E2 按题型选臂分析；向主线提交可视化实现。若改动已绑定的工作本，与 M4 重新核验准备包。正式归档就绪后生成最终图表与汇报。[M5 分支工作流](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/3c84750/docs/M5_VISUAL_WORKFLOW.md) · [提交清单](deliverables/SUBMISSION_CHECKLIST.md) |
