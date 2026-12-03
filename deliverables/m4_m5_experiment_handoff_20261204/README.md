# M4 至 M5 实验结果交付报告

交付日期为 2026 年 12 月 4 日。M5 可用正式 E1 说明 LaplaceCTS 相对预选固定臂的收益，用千问补充实验说明它与 RuleRouter 在真实模型回答下的差距。两组实验中，RuleRouter 的平均效用均居七种方法首位。请 M5 根据下面的研究问题选择正文和附录图，并在出图方案中明确是否还需补充实验。[给 M5 的实验更新说明](M5_experiment_update.md)

## 两组实验的口径

| 实验 | 评价方式 | 两场景的样本 | 预先指定的主比较 |
| --- | --- | --- | --- |
| 正式 E1 | 合成对话上的确定性 `rule_reader` 回答与评分 | stable 和 abrupt 各 30 条，种子分别为 `930000–930029` 和 `930100–930129` | LaplaceCTS 减开发集预选固定臂，stable 为 `recent_short`，abrupt 为 `resolved_tfidf` |
| 千问补充实验 | 在新合成对话上调用香港区 `qwen3.7-flash-2026-07-15`，对四臂输出评分后离线回放 | 两场景各 30 条，种子分别为 `940000–940029` 和 `940100–940129` | LaplaceCTS 减 RuleRouter |

每组各 60 条对话、18,000 题、72,000 条四臂结果和 252,000 行策略回放。七种方法为 `recent_short`、`recent_long`、`tfidf`、`resolved_tfidf`、TS、LaplaceCTS 和 RuleRouter。效用沿用 `U = accuracy − 0.5 × input_units / 512`，输入单位为 E1 的长度代理。每条对话内先平均两枚算法种子，再按场景配对。每项主比较的独立样本为 30 条对话。两组的对话种子和回答机制均有变化，跨组只比较各自结果的方向和量级。[E1 报告及正式登记状态](../m4_experiment_results_20261203/README.md) · [千问设计与完整结果](../m4_qwen_experiment_20261204/README.md)

## 主比较结果

下表的方向统一为 LaplaceCTS 减参照。每组各有两项场景主比较，表中使用该组自身的 97.5% 校正区间。

| 实验 | 场景 | 参照 | 效用差 ΔU | 97.5% 校正区间 |
| --- | --- | --- | ---: | ---: |
| E1 | stable | `recent_short` | +0.04494 | [0.03749, 0.05266] |
| E1 | abrupt | `resolved_tfidf` | +0.05431 | [0.04709, 0.06197] |
| 千问 | stable | RuleRouter | −0.03147 | [−0.03466, −0.02826] |
| 千问 | abrupt | RuleRouter | −0.02500 | [−0.03172, −0.01774] |

合并呈现时，图注应写清两组的参照各是什么。两组回答的是不同问题，结果可以同时成立。[E1 主效应](../m4_experiment_results_20261203/e1/primary_effects.csv) · [千问比较表](../m4_qwen_experiment_20261204/full_effects.csv)

## 共同参照下的收益来源

在两个实验内各自比较 LaplaceCTS 与 E1 预选固定臂，可用同一单位分解平均效用。准确率变化以百分点显示，长度贡献按 `−0.5 × Δinput_units / 512` 换算为效用。千问对固定臂的结果属于补充比较。

| 实验 | 场景与固定参照 | 正确率差（百分点） | 长度差（代理单位） | 长度贡献（效用） | 效用差 ΔU |
| --- | --- | ---: | ---: | ---: | ---: |
| E1 | stable · `recent_short` | +6.03 | +15.77 | −0.01540 | +0.04494 |
| 千问 | stable · `recent_short` | +5.27 | +14.36 | −0.01403 | +0.03864 |
| E1 | abrupt · `resolved_tfidf` | −0.41 | −59.82 | +0.05842 | +0.05431 |
| 千问 | abrupt · `resolved_tfidf` | +1.78 | −60.74 | +0.05931 | +0.07715 |

两组的 stable 收益主要来自正确率提升，abrupt 主要来自输入缩短。RuleRouter 作为另一共同参照时，CTS 减 RuleRouter 的整段平均效用差均为负。E1 的次比较为 stable −0.03240、abrupt −0.02864，使用普通 95% 区间。千问组的对应比较为上表主效应，两场景的正确率分别比 RuleRouter 低 2.93 和 2.44 个百分点，两种策略的平均输入长度接近。[E1 效用分解](../m4_experiment_results_20261203/e1/effect_decomposition.csv) · [E1 直接比较](../m4_experiment_results_20261203/e1/direct_comparisons.csv) · [千问七方法指标](../m4_qwen_experiment_20261204/full_methods.csv)

## 补充分析与运行成本

- **E2 特征消融。** 在 E1 的同批对话上，完整 CTS 特征相对常量特征的效用差为 stable +0.05517，普通 95% 区间 [0.04564, 0.06682]，abrupt +0.19318，区间 [0.17674, 0.20762]。这组探索结果支持讨论特征在本任务中的作用。[E2 效应](../m4_experiment_results_20261203/e2/variant_effects.csv)
- **E3 阶段变化。** LaplaceCTS 对固定臂的优势在 stable 后半程比前半程扩大 0.02822，在 abrupt 收窄 0.01525。abrupt 后半程相对固定臂仍为 +0.04668。千问 abrupt 后半程相对 RuleRouter 的观察均值为 +0.00895，发布的千问阶段表只提供描述性均值。图注应保留各自对照和证据级别。[E3 阶段差](../m4_experiment_results_20261203/e3/post_pre_effects.csv) · [E3 阶段效应](../m4_experiment_results_20261203/e3/phase_effects.csv) · [千问阶段表](../m4_qwen_experiment_20261204/full_phases.csv)
- **千问成本。** 200 次试跑用于验证接口、评分和测成本，四臂合计每题均值 ¥0.000398。完整网格的 72,000 个请求均取得响应，另有 3 次重试。试跑加完整实验的 token 费用估算约 ¥7.30，计入未知用量预留后账本上界 ¥7.32。API token 和人民币费用与效用里的长度代理分别报告。[规模决策](../m4_qwen_experiment_20261204/scale_decision.json) · [费用账本摘要](../m4_qwen_experiment_20261204/full_execution_summary.json)

## 给 M5 的制图候选

请 M5 先确定最终报告要回答的两到三个问题，再决定正文和附录的图。以下候选给出了可直接取数的入口。

| 研究问题与建议图型 | 数据入口和取数口径 |
| --- | --- |
| 两组预先指定的比较得到什么结论。优先考虑分面森林图，统一 ΔU 横轴和零线，直接标注四行各自参照。 | [E1 主效应](../m4_experiment_results_20261203/e1/primary_effects.csv) 使用 `effect/family_low/family_high`。[千问效应](../m4_qwen_experiment_20261204/full_effects.csv) 筛 `primary=True`、`metric=utility`，使用 `effect/low_97_5/high_97_5`。两面板分别标注每场景 `n=30`。 |
| 正确率和输入长度如何共同影响排序。比较两组时可用实验 × 场景四个小面板，七种方法全部入图，突出 LaplaceCTS、RuleRouter 和预选固定臂。 | [E1 七方法指标](../m4_experiment_results_20261203/e1/method_summary.csv) 和 [千问七方法指标](../m4_qwen_experiment_20261204/full_methods.csv) 分别取 `cost`、`y`，横轴用输入长度代理，纵轴用正确率百分比。若正文更需要解释收益来源，可改画分解图。取 [E1 分解表](../m4_experiment_results_20261203/e1/effect_decomposition.csv) 的 `comparison=cts_vs_fixed`，千问筛 `method=LaplaceCTS` 和对应固定参照的 `y/cost/utility` 三行，换算两个效用分量并标注总差。 |
| 怎样解释特征或阶段。按报告重点选择 E2 消融图或 E3 阶段图作为机制补充。 | [E2 效应](../m4_experiment_results_20261203/e2/variant_effects.csv) 筛 `method=LaplaceCTS`、`metric=utility`、`direction=default_minus_variant`。E3 用 [阶段效应](../m4_experiment_results_20261203/e3/phase_effects.csv) 或 [阶段差](../m4_experiment_results_20261203/e3/post_pre_effects.csv)，复现本报告的固定臂比较时筛 `comparison=cts_vs_fixed`、`metric=utility`。可用千问 [阶段均值](../m4_qwen_experiment_20261204/full_phases.csv) 和 [阶段选臂比例](../m4_qwen_experiment_20261204/full_routing.csv) 做描述性面板。画选臂构成时，核对每个场景、阶段和方法有 9,000 次选择，再把该组未选过的臂标为零。 |
| 真实接口开销或回答状态是否值得补一张附录图。 | [试跑逐题成本](../m4_qwen_experiment_20261204/pilot_question_cost.csv) 的 `charged_cny` 为每题四臂合计，样本为 50 题。[千问回答状态](../m4_qwen_experiment_20261204/full_answer_status.csv) 按场景和臂汇总，应以各场景各臂请求数为分母。 |

如果选用收益分解图，分量展示均值，总效用差的区间沿用原比较的区间。最后的图表使用一致的方法名称与场景顺序。导出 PNG、SVG、每张图的原精度 CSV、图注解读和 `figure_manifest.json`，记录实验标识、源表及哈希、过滤条件、独立样本单位、区间级别和制图版本。[项目输出契约](../../docs/OUTPUT_CONTRACT.md)

## 数据交接与复算

- Git 中的精简 CSV 已够完成主效应图和七方法图。正式 E1 的成员验收状态为 `computed_pending_review`，可在已有完整归档上用 `m5_pipeline.py` 读取和制图。千问用其精简表制图，或解压专用归档后用 `analyze_m4_qwen.py` 离线复算。千问的 API Key 无需交付。[M5 运行说明](../../docs/M5_COMPLETE_WORKFLOW.md) · [千问复算命令](../m4_qwen_experiment_20261204/README.md#归档与复算)
- 逐题数据按项目约定随原始 ZIP 独立交付。`m4_e1_formal_20261203_v1.zip` 含 E1 完整运行，`M4_Experiments_Completion_20261203.zip` 提供 E2/E3 等完整证据，`m4_qwen_experiment_20261204.zip` 含千问请求、回答、账本和逐题回放。下载或接收 ZIP 后对照索引核对 SHA-256。[E1 及补充分析索引](../m4_experiment_results_20261203/result_index.json) · [千问索引](../m4_qwen_experiment_20261204/result_index.json)

从仓库根目录运行。将 E1 归档解压为下列正式运行目录，千问归档解压到 `outputs/qwen/review`，选用尚未占用的 `render-id`。

```powershell
python scripts/m5_pipeline.py --source-run outputs/formal/m4_e1_formal_20261203_v1 --render-id m5_e1_formal_20261204_v1
python scripts/analyze_m4_qwen.py --run outputs/qwen/review/full
```

## 是否需要补充实验

M4 的初判是，现有资料足够绘制主比较、七方法表现和收益来源图。请 M5 根据最终图注拟支持的结论独立给出判断。若想解释千问在 abrupt 后半程的表现、进一步按题型拆解或核对 `UNKNOWN`，优先用现有逐题数据做对话级配对分析。若要区分回答机制与对话种子的影响，可先在已有千问对话上补做同输入的 E1 模拟评价。若最终报告需要跨模型结论，再提出同一冻结题集上的第二模型实验，并给出调用量、预算和预期判据。[M5 选图与补实验回执](M5_experiment_update.md)
