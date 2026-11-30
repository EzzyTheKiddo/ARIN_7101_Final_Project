# M4 原始归档交接｜2026 年 11 月 30 日

M3 在 PR #12 提交的 E1 对话级复核已查阅。以下两份归档已逐项读回和校验，待确认分发渠道。收到后按原始清单验收，并在交接 PR 记录实际接收和复核结果。[归档索引](m4_member_handoffs_20261130/README.md) · [M3 PR #12](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/12)

| 交付 | 归档 | ZIP SHA-256 |
|---|---|---|
| M3 复核逐题聚合，M5 可复用同一份 demo 证据 | `M4_E1_demo_20261126.zip`，1,347,652 字节，30 个文件 | `db7d5462f5b16029d49ec5400055735b545ca65fc0cfbbb7f4c132df5aab0a50` |
| M3/M5 复核 E0–E7 开发结果，M5 获取 E2 按题型的输入 | `M4_full_development_20261126.zip`，15,439,766 字节，1,379 个文件 | `54fe222e2662cced9e2fe00374fbf5b869284763ca5dc989a9acc6ce267452df` |

## M3 · E1 demo 独立核验

解压 demo ZIP 后，根目录为 `m4_e1_demo_20261126/`。保留原始 `manifest.json`，其中 29 项文件哈希与归档内容一致。清单 SHA-256 与上游发布摘要匹配，值为 `90a6fd33a1771ee4aed84c8d646fa023892249b07d5dcf64c3de1b3e109e8bf2`。源清单记录的代码基准为 `ca90813`，执行时工作区有改动，归档保留了实际代码快照。[上游发布摘要](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/de3394d50c227a5012b656dd6e742b51e8a75132/deliverables/M4_E1_m4_e1_demo_20261126.json)

| 归档内路径 | 核验用途 | SHA-256 |
|---|---|---|
| `tables/replay.csv` | 50,400 行逐题回放，覆盖 12 对话 × 7 方法 × 2 算法种子 × 300 题 | `6272538849feffd6e964cc4167c3180c72be79e8037f7c76f068acd5860eb4a1` |
| `tables/evaluation_outcomes.csv` | 14,400 行四臂结果，用于按 `(scenario, seed, t, arm)` 复核所选臂反馈 | `dd0f3ff8909e09868a151cc950d04d68346b2177f8fe04cd37442a1225adac14` |
| `tables/episode_metrics.csv` | 84 行对话级参考表，和准备包的对应文件字节一致 | `3352290c1dac05aca5af908020845c82b6f32d23f7dabd825007170acbdb59a7` |

先按 `(scenario, seed, method, alg_seed)` 对每组 300 题平均 `y`、`cost`、`utility`、`coverage`、`outdated`，再在每个 `(scenario, seed, method)` 内等权平均算法种子 17 和 37。两场景各有 6 条独立对话。M4 侧已核对完整键和选中臂反馈，并重建全部 84 行。逐值核验的最大绝对差低于 `1e-12`。M3 可记录独立复算结果与未解决项，再据实更新本人复核。[准备包参考表](m4_formal_preparation_20261126/validation_tables/episode_metrics.csv)

## M5 · E2 按题型选臂

开发 ZIP 中的 E2 路径为 `outputs/development/m4_full_e2_development_20261126/`。`variants/default/` 和 `variants/constant_features/` 分别保存完整特征和常量特征的同场景对照。各变体的 `tables/replay.csv` 保留逐题所选 `arm`，`tables/evaluation_outcomes.csv` 保留 `qtype`。按 `(scenario, seed, t, arm)` 对齐选中行，然后按题型计算各算法种子的选臂比例，在对话内平均种子，再在场景内等权平均有该题型的对话。已有 `temporal/arm_choice_by_query.csv` 和 `temporal/arm_choice_by_query_summary.csv` 可用于逐图对账。开发样本为每场景 3 条已见对话。[开发结果与范围](../docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md)

## 正式预检

本轮重新执行 `prepare_m4_formal.py preflight`，技术检查通过，状态为 `prepared_pending_human_confirmation`。十题的联合判定仍全部为 `pending`，M3 最终确认、全员种子披露与批准仍待实际签认，正式运行登记为 `[]`。[人工确认清单](m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) · [正式登记](../team_workspace/formal_runs.json)
