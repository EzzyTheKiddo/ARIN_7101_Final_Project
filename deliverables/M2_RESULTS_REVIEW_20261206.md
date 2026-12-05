# M2 实验结果接收与复核｜2026 年 12 月 6 日

**M2 技术复核通过。** 正式 E1 与千问补充实验的两份四臂表均已从原始 ZIP 读回。千问 72,000 条原始回答已逐条重新评分，M5 回答分类图的计数、分母和比例全部对齐。A5 的费用数值对账通过，图上建议明确标为估算。正式 E1 登记仍为 `computed_pending_review`，各成员可据此核对自己的验收项目。[正式登记](../team_workspace/formal_runs.json)

## M3／M4 接收记录

| 运行和四臂数据 | 原始 ZIP SHA-256 | 四臂表 SHA-256 |
| --- | --- | --- |
| `m4_e1_formal_20261203_v1` 的 `tables/evaluation_outcomes.csv` | `dc181664ac9016d0bba5086d4d8e849b5b2a6e1291b1f6528abc0b91738cf0d5` | `4eca8a40a4e6d5d6f0ec9fba9483b638150081c1a57a469d66225fa8749566be` |
| `m4_qwen_full_20261204_v1` 的 `full/analysis/outcomes.csv.gz` | `58b737f3a9b5973dd1dfced6a9b6725a85b5de46276702ee50c699bdd9fd0302` | `a660ea0971afdfd77ca26fd9780bdd8cadfb729fc78e7d67234e2d6669839fdb` |

- E1 原始清单 SHA-256 为 `f8334a0b11118cf6a693a0f5227413779ae0d5f9dd594b11887178b03fc6ac1d`。E1 清单的 27 项文件与千问归档索引的 32 项文件均通过哈希核对。两份四臂表各覆盖 60 条对话、18,000 题、72,000 个唯一 `(scenario,seed,t,arm)` 键。每组的 252,000 行回放均按所选臂回连四臂表，`y`、`cost`、`utility`、`coverage`、`outdated` 与对应记录一致。两批对话种子无交集。[原始 ZIP 发布页](https://github.com/EzzyTheKiddo/ARIN_7101_Final_Project/releases/tag/m4-m5-experiment-archives-20261204) · [E1 索引](m4_experiment_results_20261203/result_index.json) · [千问索引](m4_qwen_experiment_20261204/result_index.json)
- 千问计划引用的 E1 冻结计划为 `b610ec287bff2931b0168c1a9ee552a6a96b5572c12dc56b148fd929e89a24e4`。两组工作本的 SHA-256 同为 `a8f7d7307827113a066b5701d3c443480e02acf9bb1537f838760fa996d44354`。千问 `full/plan.json` 的 SHA-256 为 `aa550bb5a7970f848cdc8e211d6744c5c2c4d59fa401c8bce66a81813a3ba63d`。冻结工作本的两种检索臂保留前 8 个候选。四臂 `recent_short`、`recent_long`、`tfidf`、`resolved_tfidf` 的正文预算依次为 128、512、256、256。效用为 `y − 0.5 × cost / 512`，算法种子为 17 和 37。E1 使用规则回答器，千问使用 `qwen3.7-flash-2026-07-15` 的存档响应。[E1 运行索引](m4_experiment_results_20261203/result_index.json) · [千问冻结计划](m4_qwen_experiment_20261204/full_plan.json)

## 千问重新评分

按请求 ID 将原始回答与导出的题目真值、旧值集合和已归档评分连结。对所有回答独立解析 JSON 并复算 `y` 和 `outdated`。实际计数为 **正确 40,072、过期 5,125、UNKNOWN 18,016、其他错误 8,787**，与发布表完全一致。原包中格式无效和非正常终止均为零。另用九个固定样例检查当前评分函数的正确、旧值、UNKNOWN、其他错误、非字符串、空答案、额外字段、非法 JSON 和截断分支。格式无效或截断都给 `y=0, outdated=0`。[发布分类表](m4_qwen_experiment_20261204/full_answer_status.csv) · [评分实现](../scripts/analyze_m4_qwen.py#L34)

| 场景和题目 | 臂 | 千问回答 | 真值 | 复核结果 |
| --- | --- | --- | --- | --- |
| stable `940000/0` | `recent_short` | `V940000000030` | `V940000000030` | 正确 |
| stable `940000/0` | `tfidf` | `V940000000006` | `V940000000030` | 命中该题旧值 |
| stable `940000/2` | `tfidf` | `UNKNOWN` | `V940000000020` | UNKNOWN |
| stable `940000/11` | `tfidf` | `V940000000006` | `V940000000024` | 其他错误，该值未列入此题旧值 |
| abrupt `940100/0` | `recent_short` | `V940100000031` | `V940100000031` | 正确 |
| abrupt `940100/0` | `recent_long` | `V940100000030` | `V940100000031` | 命中该题旧值 |
| abrupt `940100/5` | `tfidf` | `UNKNOWN` | `V940100000001` | UNKNOWN |
| abrupt `940100/7` | `recent_long` | `V940100000028` | `V940100000019` | 其他错误，该值未列入此题旧值 |

## 给 M5 的图注回执

- **A4 回答分类通过。** 复核的是 `M5_E1_Qwen_review_20261204.zip` 中的 `m5_results_20261204` 出图，清单绑定的 135 项文件全部通过。八个场景×臂组合的分母均为 **30 条对话 × 300 题 = 9,000 个响应**。四类互斥，未出现的类别按 0 补齐。图的 72,000 是终态响应数，三次额外重试计入调用账本。独立样本量在每场景为 30 条对话。[分类源表](m4_qwen_experiment_20261204/full_answer_status.csv) · [M5 选图记录](M5_RESULTS_HANDOFF_20261204.md)
- **F2 输入长度口径通过。** 从存档提示词正文重算 72,000 个 E1 正则长度代理，逐项等于四臂表的 `cost`，正文均在相应预算内。例如 `940000/0` 的 `recent_short` 为 84 个代理单位，服务商另报 161 个输入 token。完整阶段的服务商用量为 30,926,237 个输入 token 和 1,367,921 个输出 token。[千问分析摘要](m4_qwen_experiment_20261204/full_summary.json) · [成本字段与效用公式](../docs/M5_RESULTS_WORKFLOW.md)
- **A5 费用对账通过。** 从原 SQLite 账本复核，完整阶段按实验单价估算 ¥7.2795842，试跑为 ¥0.0199052，合计 ¥7.2994894。三次用量未知的重试预留 ¥0.0192768，计入后账本上界为 ¥7.3187662。左图是 50 道试跑题的四臂合计，右图是完整阶段加试跑。建议将纵轴 `Total recorded CNY` 改为 `Estimated API cost (CNY)`，图注补充“按记录的 token 用量和实验单价估算，最终费用以账户账单为准”。[完整账本摘要](m4_qwen_experiment_20261204/full_execution_summary.json) · [试跑逐题费用](m4_qwen_experiment_20261204/pilot_question_cost.csv)
