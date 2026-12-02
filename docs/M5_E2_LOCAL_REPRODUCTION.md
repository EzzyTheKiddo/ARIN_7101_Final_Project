# M5：本地 E2 复现与题型分析

> 当前文件状态（2026-12-02 检查后）：旧本地 ZIP 已按用户要求删除，未重新打包；当前 E2 图在 `outputs/development/m5_e2_query/`。以下运行与测试描述保留其批次范围，后续 demo 和统一接口进展见 [当前使用说明](M5_COMPLETE_WORKFLOW.md)。

负责人：Fang Ruiyu。运行日期：2026-12-02。状态：开发分析已生成，研究解释与人工验收待复核。

本次从当前代码生成完整开发基准，再运行 E2 的完整特征和常量特征设置，用于继续 M5 开发。沿用已见的开发种子，不增加独立样本。原始 `M4_full_development_20261126.zip` 和 `M4_E1_demo_20261126.zip` 尚未收到；本次没有重建历史 ZIP，也没有运行完整 demo 或 E0–E7。

## 运行与结果位置

执行基线为 `40eb87f23a3d5e6835b3c7bdab4ae17f54aa07d1`，运行基准时工作区干净。环境为 Python 3.12.16、NumPy 2.5.5、pandas 2.3.3、SciPy 1.18.1、scikit-learn 1.9.1；实际运行快照和环境记录保存在归档中。

| 目录（相对仓库根目录） | 内容 |
|---|---|
| `outputs/development/m5_local_baseline_20261202/` | 完整开发基准：6 条对话、1,800 题、7,200 行四臂结果、25,200 行回放、42 行对话指标 |
| `outputs/development/m5_local_e2_20261202/` | E2 两个设置，每个设置各有 7,200 行四臂结果、25,200 行回放 |
| `outputs/development/m5_e2_query/` | 新增题型选臂图（PNG/SVG）、8 份 CSV、Markdown 解释、HTML 浏览页及来源清单 |

新图是对原 E1–E4 八图的补充。打开第三个目录中的 `index.html` 查看图表，报告位于 `reports/E2_query_interpretations.md`。旧八图继续使用原发布汇总来源；新图明确标为本地复现。

## 重新运行

在仓库根目录执行。三个 ID 必须使用尚不存在的名字，脚本会拒绝覆盖。

```powershell
& .\.venv\Scripts\python.exe -X utf8 scripts/run_m4_development.py --run-id m5_local_baseline_new

& .\.venv\Scripts\python.exe -X utf8 scripts/run_m4_stages.py run --stage E2 --profile development --source-run outputs/development/m5_local_baseline_new --run-id m5_local_e2_new

& .\.venv\Scripts\python.exe -X utf8 scripts/m5_query_selection.py --source-run outputs/development/m5_local_e2_new --render-id m5_e2_query_new --published-source deliverables/M4_full_development_20261126
```

只重画本次图表时，第三条命令的 `--source-run` 改为 `outputs/development/m5_local_e2_20261202`，并换一个新的 `--render-id`。无需重复运行前两步。`--published-source` 可选；传入后会验证历史发布汇总，并生成本地与历史的指标对照。

## 统计口径与核验

逐题表按 `(scenario, seed, t, arm)` 连接。对每个场景、对话、方法、算法种子及题型分别计数，再平均同一对话内的算法种子，最后等权平均有效对话。未选择的臂记零；整个题型缺失则保留缺失，不作为零比例参与均值。图中展示 CTS，支持表保留全部七方法。

本次重新计算了 1,344 行算法种子选臂计数、672 行对话题型比例、224 行七方法汇总、336 行配对对话差和 112 行平均差。图表支持表为 32 行，方法指标为 28 行，历史对照为 140 行。配对差方向为完整特征减常量特征。比例图没有置信区间，也未据此进行显著性判断。

基准归档 20 个文件和 E2 归档 98 个文件的哈希均匹配。原始回放的完整网格、四臂指标、效用公式、题型一致性和两设置共享结果已核对；非 CTS 方法的逐题动作及指标保持一致。重建的全部题型选臂表与对话指标，与本次实验导出的对应表一致。

验证命令：

```powershell
& .\.venv\Scripts\python.exe -X utf8 scripts/test_m5_query_selection.py
& .\.venv\Scripts\python.exe -X utf8 scripts/test_m5_visuals.py
& .\.venv\Scripts\python.exe -X utf8 scripts/validate_release.py
```

新增 17 项测试通过，使用临时目录中的明确合成数据，不依赖本地实验输出。测试覆盖不同题型分母、对话等权、算法种子平均、零与缺失的区别、乱序连接、缺失/重复数据、被改写的汇总、文件哈希与绑定、模式混用、图中柱宽和位置、CSV、拒绝覆盖。原 29 项 M5 测试通过，49 个单元的工作本通过结构检查。结构检查不代表算法正确或 M5 全部完成；该 E2 批次运行时，工作本尚保留三个 M5 接口占位；同日后续已完成统一接入，见 [完整使用说明](M5_COMPLETE_WORKFLOW.md)。

## 观察与历史差异

完整特征设置中，CTS 在近期题更常选择短窗，在历史题更常选择消解检索。stable 的历史题中，消解检索比例为 62.365%，常量特征为 0.956%；abrupt 分别为 79.869% 和 24.239%。这些比例描述动作分布，不能单独说明准确率或效用提升的原因。

与已发布 E2 汇总的 140 个指标值对照，超过 `1e-9` 的差异有 10 项，均属于默认设置下 CTS 的五项指标。常量特征以及其他六种方法在该容差内一致。

| 默认 CTS | 历史准确率 | 本地准确率 | 本地减历史（百分点） | 效用差 |
|---|---:|---:|---:|---:|
| stable | 95.666667% | 96.166667% | +0.500000 | +0.005678711 |
| abrupt | 83.055556% | 84.333333% | +1.277778 | +0.012281359 |

完整数值见生成目录的 `tables/local_vs_published_E2.csv`。代码和依赖环境与历史记录存在版本区别，但仅凭汇总无法确认差异原因。获得原始包后应核对逐题动作和执行快照；不要将本地数值直接写回历史结果。

## 共享与剩余工作

此前曾打包 `M5_E2_local_reproduction_20261202.zip`，其范围仅为本地基准和 E2。该 ZIP 及校验文件已按用户要求清理，当前没有重建；它也不能替代 M4 的历史完整 E0–E7 或 demo 归档。

`outputs/` 仍被 Git 忽略。提交脚本与说明不会上传这些生成数据；需要共享数据时，须对当前结果另行打包并生成校验和。

下一步由 Fang Ruiyu 和组员复核题型解释，收到历史原包后对照差异，再决定汇报中使用哪套开发数据。正式实验、原包人工验收、最终 slides 和视频均未完成。该 E2 批次没有修改正式注册表、实验代码、release 工作本或批准材料。同日后续的统一接口接入仅修改了三个 M5 工作本单元，正式注册表及批准材料仍未改动。

代码、测试和文字初稿由 Codex 协助生成。报告使用 academic-humanizer 审阅：数值与来源均有表格支持，保留探索性限定，不将动作比例解释为性能提升的因果证据；所有数字、公式与引用保持不变。研究解释和贡献声明仍需本人复核。
