# M4 正式实验与补充分析交接

正式运行 `m4_e1_formal_20261203_v1` 共 60 条对话、18,000 题、72,000 行四臂评价、252,000 行回放和 420 行对话指标。先在对话内平均算法种子，再按场景配对统计独立对话。正式登记状态为 `computed_pending_review`，机器核验通过，成员验收待完成。[实验报告（Word）](M4_Experiment_Results_Report_20261203.docx) · [正式登记](../../team_workspace/formal_runs.json)

| 场景 | 开发集预选固定臂 | LaplaceCTS − 固定臂 ΔU | 97.5% 校正区间 |
| --- | --- | ---: | --- |
| stable | `recent_short` | +0.04494 | [0.03749, 0.05266] |
| abrupt | `resolved_tfidf` | +0.05431 | [0.04709, 0.06197] |

stable 的效用增益主要来自正确率提升，abrupt 的增益主要来自平均输入缩短。RuleRouter 在两场景的平均效用最高。[主效应表](e1/primary_effects.csv) · [七方法指标](e1/method_summary.csv) · [效用分解](e1/effect_decomposition.csv)

| 分析 | 结果与入口 |
| --- | --- |
| E2 特征消融 | 在 E1 对话上回放两种 CTS 特征。完整模型逐行复现 E1 的 36,000 行 CTS 轨迹。完整减常量的效用差为 +0.05517 / +0.19318。[效应表](e2/variant_effects.csv) |
| E3 阶段与题型 | CTS 对固定臂的效用优势在 stable 后半程扩大 0.02822，在 abrupt 收窄 0.01525。abrupt 后半程仍有 +0.04668。[阶段效应](e3/phase_effects.csv) · [配对阶段差](e3/post_pre_effects.csv) |
| A1–A7 统计补充 | 对话配对、bootstrap、秩与 Holm 比较、事后最优差距，以及三种 A5 先验尺度。[统计表](a/) · [独立核验](verification/m4_e3_a_independent_verification_20261203.json) |
| E0、E4–E7（含 E5d） | 完整历史开发包共核对 33 个配置记录，每场景 3 条对话，包含复用的 E1。[开发结果](../../docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md) · [历史核验及 E2 环境对账](verification/m4_historical_development_verification_20261203.json) |

E2、E3 和 A1–A7 基于正式 E1 已归档对话做探索性补充。E1 的确认性比较族为两个场景的 CTS 对开发固定臂。正式运行使用归档后验收流程。[运行说明](../../docs/M4_FORMAL_WORKFLOW.md)

## 归档与复核

本目录收录精简统计表和验证记录。[结果索引](result_index.json)保存各文件 SHA-256、对应原始归档和运行时的 manifest SHA-256。文件名含 `normalized` 的元数据将执行机路径写为相对路径。原始归档按项目约定另行共享，索引列明三个 ZIP 的校验值及对应运行。

取得完整 E1 归档后运行以下只读命令。将输出的 `manifest_sha256` 与正式登记中的终止事件对照。

```powershell
python scripts/run_m4_formal.py verify --run outputs/formal/m4_e1_formal_20261203_v1
```

[正式核验记录](verification/m4_e1_formal_20261203_v1_verification.json) · [E2 独立核验](verification/m4_e2_formal_source_verification_20261203.json)
