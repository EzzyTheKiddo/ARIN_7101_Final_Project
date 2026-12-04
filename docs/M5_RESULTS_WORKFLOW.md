# M5：正式 E1 与千问结果的读取、制图和核验

负责人：Fang Ruiyu。日期：2026-12-04。

本流程接入 M4 最新两份精简结果包，生成 4 组正文候选图和 6 组附录图。正式 E1 使用每场景 30 条独立对话；千问补充实验另用每场景 30 条对话。E2/E3 使用正式 E1 的对话作探索性分析，E4–E7 仍属于旧开发材料。

## 查看结果

- [HTML 图表与解释总览](../outputs/m5_results/m5_results_20261204/index.html)
- [Markdown 结果解释](../outputs/m5_results/m5_results_20261204/reports/figure_interpretations.md)
- [逐图图注与取数记录](../outputs/m5_results/m5_results_20261204/reports/captions.md)
- [来源、代码版本与输出哈希](../outputs/m5_results/m5_results_20261204/reports/figure_manifest.json)
- [给 M4 的选图与补分析回执](../deliverables/M5_RESULTS_HANDOFF_20261204.md)

`outputs` 被 Git 忽略，因此上述本地结果链接需要先运行生成命令才能打开。此次交付含 10 个 PNG、10 个 SVG、10 份逐图 CSV、8 份支持 CSV、解释报告、图注和索引。`sources/` 另保存已绑定源文件的副本，便于离线复核。CSV 保留源表已发布精度；千问发布 CSV 只有十位有效数字，不能从中恢复导出前的精度。

## 在 VS Code 运行

在项目根目录使用现有环境。以下命令只读取已有结果和制图，不重新运行实验或调用 API。

```powershell
Set-Location "C:\Users\Lenovo\Desktop\ARIN_7101_Final_Project"

& .\.venv\Scripts\python.exe -X utf8 -m unittest discover -s scripts -p "test_m5*.py"
& .\.venv\Scripts\python.exe -X utf8 scripts/validate_release.py

& .\.venv\Scripts\python.exe -X utf8 scripts/m5_pipeline.py --source-run configs/m5_results_20261204.json --render-id m5_results_check
```

最后一条命令生成 `outputs/m5_results/m5_results_check/index.html`。每次运行须使用尚不存在的 `render-id`，例如 `m5_results_check_2`；程序拒绝覆盖已有交付。检查和生成是两个步骤，单跑测试不会在项目输出区产生正式图表。

原有 Notebook 三个 M5 接口继续使用。可在交互会话把输入设为 `configs/m5_results_20261204.json`，传入同一组 `load_verified_run`、`build_figures`、`export_visual_evidence`。本轮未修改 Notebook 文件或上游冻结绑定。

```python
from scripts.m5_pipeline import load_verified_run, build_figures, export_visual_evidence
import matplotlib.pyplot as plt

source = "configs/m5_results_20261204.json"
results = load_verified_run(source)
figures, tables = build_figures(results, results["config"])
try:
    output = export_visual_evidence(figures, tables, source, "m5_results_notebook")
finally:
    for figure in figures.values():
        plt.close(figure)
```

## 输入与检查边界

配置固定两份 `result_index.json` 的 SHA-256；路径相对于配置文件解析，没有自动选最新目录。读取器检查索引绑定的全部 78 个文件。规范化 manifest 与原始归档 manifest 的哈希分别记录，不将它们当作同一文件。

读取器检查两个实验的配置、预选参照、正式计划、E2/E3 的原始来源绑定、不同的对话种子，以及七方法完整网格。效用公式为 `y - 0.5 * cost / 512`。对话表已平均算法种子，之后按对话等权平均，不能以 18,000 道题或两倍算法种子作为独立样本量。

从对话级数据独立复算的区间包括 E1 主比较、TS 对固定臂、CTS 对 TS/RuleRouter，以及千问全部发布效应。主比较的 97.5% 区间分别对应每个实验内的两个场景；其余指定比较使用 95% 区间。千问 CSV 的十位有效数字带来舍入误差，数值校验按指标使用有限容差。

E2/E3 的区间沿用发布值。可由精简表检查的配对差、均值、阶段汇总、选臂分母和累计末点均作交叉核对；没有声称独立重建原始逐题数据。千问阶段表没有区间，图中只画均值。选臂稀疏表先检查完整分组与每组 9,000 次选择，再补零计数臂，不能把缺失整组数据补成零。

四臂回答分类采用正确、旧值、UNKNOWN、其他错误，每场景每臂分母为 9,000 个响应。输入长度代理、API token、延迟和 CNY 分开报告。费用预留上界不作置信区间解释。

## 复现与交接

生成目录包含固定索引、源文件副本、便携配置、实际使用代码副本、运行环境和所有输出哈希。可把 `--source-run` 改为某次输出的 `config/source_selection.json` 再次读取同一来源，并使用新的输出 ID。导出时会重新加载来源、逐表比对绘图数据，拒绝被改写的数据和重复输出目录。

本轮交付是混合来源的可视化集合，使用 `outputs/m5_results/`，不是新 formal 运行，也不在正式尝试登记中追加记录。旧开发/demo 入口保持可用，详见 [2026-12-02 历史流程](M5_COMPLETE_WORKFLOW.md)。

目前缺少本批完整 ZIP 的本地验收。需要逐题复算时，由 M4 交付 `m4_e1_formal_20261203_v1.zip`、`M4_Experiments_Completion_20261203.zip` 和 `m4_qwen_experiment_20261204.zip`，按两份原始索引核对校验和。现有精简表足够支持本次图注，无须为这些图新增实验或 API 调用。

M3/M4 的研究复核、Fang Ruiyu 的个人理解与贡献确认、成员签收仍待本人完成。代码、测试和文字由 Codex 协助；报告按 academic-humanizer 要求审阅，保留 AI 辅助说明。slides 和视频留待后续。
