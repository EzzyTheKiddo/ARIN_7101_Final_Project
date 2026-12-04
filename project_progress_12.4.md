# 项目进度报告｜2026 年 12 月 4 日

**正式 E1 已完成计算，登记状态为 `computed_pending_review`。** 相比 12 月 3 日，新增了千问真实 API 补充实验及 M4 给 M5 的结果交接。可以开始准备正式图表。接下来需要 M3 独立复核正式统计、M5 提交选图与补分析意见，以及各接收人记录实际验收的归档版本。[12 月 3 日报告](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/de4d6d1cc4091554b5d53b7f976210c01d947d9b/project_progress_12.3.md) · [PR #18](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/18) · [正式运行登记](team_workspace/formal_runs.json)

## 两组实验各自回答什么问题

两组实验都比较七种方法，每组有 60 条对话，stable 和 abrupt 各 30 条，每条含 300 题。下表的效用差为 LaplaceCTS 减去该行参照。每个场景先在对话内平均两枚算法种子，再对 30 条对话的配对差重采样。区间在各自实验内对两项主比较作了校正。[E1 主效应表](deliverables/m4_experiment_results_20261203/e1/primary_effects.csv) · [千问配对效应表](deliverables/m4_qwen_experiment_20261204/full_effects.csv)

| 实验 | 场景 | 预先指定的参照 | 平均效用差 | 97.5% 校正区间 |
| --- | --- | --- | ---: | --- |
| 正式 E1，规则回答器 | stable | `recent_short` | +0.04494 | [0.03749, 0.05266] |
| 正式 E1，规则回答器 | abrupt | `resolved_tfidf` | +0.05431 | [0.04709, 0.06197] |
| 千问补充实验 | stable | RuleRouter | −0.03147 | [−0.03466, −0.02826] |
| 千问补充实验 | abrupt | RuleRouter | −0.02500 | [−0.03172, −0.01774] |

E1 中，LaplaceCTS 相对预选固定臂的收益，在 stable 主要来自正确率提高，在 abrupt 主要来自输入缩短。RuleRouter 在两组实验的两个场景中平均效用均居首。千问实验使用另一批对话种子，回答器也发生了变化，因此无法从两组差值单独估计更换回答器的影响。千问完整阶段取得 72,000 个四臂响应，含 3 次重试共调用 72,003 次。加上 200 次试跑，按已知用量估算共 ¥7.29949，实际费用以账户账单为准。[E1 效用分解](deliverables/m4_experiment_results_20261203/e1/effect_decomposition.csv) · [千问运行与用量](deliverables/m4_qwen_experiment_20261204/README.md)

E2 特征消融、E3 阶段与题型分析、A1–A7 统计补充复用了正式 E1 的 60 条对话，属于探索性分析。E0、E4–E7 仍来自每场景 3 条对话的开发实验。M4 已在相同代码、种子和四臂结果下复现历史 E2 的环境差异，默认 CTS 有 280 个逐题选臂不同。报告和图注应注明使用的归档与环境。[正式及探索性结果索引](deliverables/m4_experiment_results_20261203/README.md) · [历史 E2 对账](deliverables/m4_experiment_results_20261203/verification/m4_historical_development_verification_20261203.json)

## M1–M5 进度与下一步

| 成员 | 已完成及依据 | 下一项可交付工作 |
| --- | --- | --- |
| **M1 · 对话与真值** | 已归档 6 条开发对话、1,800 题真值与分布，完成与 M2 的十题联审。正式 E1 与千问实验分别使用两批新对话。[M1 原包](deliverables/m1_development_20261109) · [技术接收记录](deliverables/M4_M1_acceptance_20261130.json) | 与 M2/M4 对齐接收的生成器与数据版本。给 M5 确认一个可用于背景页的近期题或历史题，附公开前缀、真值及证据位置。 |
| **M2 · 四臂策略与评价** | 开发四臂表含 7,200 行，已有 40 条策略抽查和十题联审记录。正式 E1 与千问各有 72,000 条四臂结果。[联审表](deliverables/m4_formal_preparation_20261126/audit_review.csv) · [千问回答状态](deliverables/m4_qwen_experiment_20261204/full_answer_status.csv) | 与 M3/M4 记录实际接收的四臂表及配置版本。抽查千问回答的正确、过期与无效判定，并向 M5 说明效用中的输入长度、API token 和人民币费用各用哪个字段。 |
| **M3 · 回放与统计** | 已独立确认历史 demo 的 50,400 行回放与 84 行对话指标。正式 E1 已发布 252,000 行回放的核验记录和 420 行对话指标，本次审查已复算主效应。[历史复核](deliverables/m4_formal_preparation_20261126/statistics_review.json) · [正式对话指标](deliverables/m4_experiment_results_20261203/e1/episode_metrics.csv) | 从正式原始归档按所选臂回连，验证逐题回放到对话指标的聚合，核对两项校正区间并回执 M4。与 M5 确认图中参照、样本单位与实际意义阈值 0.02 的解释。 |
| **M4 · 正式运行与交接** | E1 已按先冻结、登记、运行，再归档验收的流程完成。正式登记与结果索引中的计划及原始清单哈希一致。E2/E3、A1–A7 和千问补充已交付。[运行流程](docs/M4_FORMAL_WORKFLOW.md) · [M4 至 M5 交接](deliverables/m4_m5_experiment_handoff_20261204/README.md) | 将索引对应的 E1 和千问完整 ZIP 交给需要逐题复核的成员，记录版本、哈希与接收回执。收齐 M3 统计意见和 M5 选图反馈后更新验收状态。 |
| **M5 · 可视化与汇报** | 开发及 demo 制图入口已接入工作本，已有 22 张历史图。M4 已提供正式 E1 与千问候选图、源表和回执模板。[既有图表交付](deliverables/M5_TECHNICAL_HANDOFF_20261202.md) · [选图交接](deliverables/m4_m5_experiment_handoff_20261204/M5_experiment_update.md) | 区分正文和附录用图，逐图写明问题、实验、源表、参照、单位与区间。反馈现有结果是否足够、是否需从归档补算或另做实验；与 M3 核图后交付 PNG、SVG、原精度 CSV 和图注，完成 slides 与视频。 |

## 本次审查核实到哪一步

- 已逐文件核对 E1 及补充分析索引中的 61 项 SHA-256，以及千问索引中的 17 项。正式登记先记录 `started`，再记录 `computed_pending_review`，对应同一运行。当前工作流将成员验收安排在归档后，12 月 3 日报告里的启动前清单是当时的记录。[E1 索引](deliverables/m4_experiment_results_20261203/result_index.json) · [千问索引](deliverables/m4_qwen_experiment_20261204/result_index.json)
- 已从两份各 420 行的对话指标表独立重算上表四项效用差和校正区间，并核对七种方法的平均效用排序。完整逐题归档按项目约定另行共享；本次复核从 Git 内的对话表开始，逐题数据仍以成员取得 ZIP 后的核验和回执为准。[E1 对话表](deliverables/m4_experiment_results_20261203/e1/episode_metrics.csv) · [千问对话表](deliverables/m4_qwen_experiment_20261204/full_dialogues.csv)
- 工作本 49 个单元通过结构检查，M1–M5 均无占位接口。M1–M3 的小样本接口自检全部通过。离线回归记录为 `Ran 197 tests`、`OK (skipped=1)`。跳过的是依赖 11 月 23 日指定 demo 原始归档的测试类。
