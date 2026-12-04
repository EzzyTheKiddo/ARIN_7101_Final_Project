# 接口与研究设计决策
影响下游的改动逐条追加并保留历史；正式结果后的改动说明修正/探索和已看情况。

| 日期 | 提出人 | 问题/候选方案 | 选择与理由 | 影响的接口/文件 | 接收人确认 | 阶段/数据是否已看 |
|---|---|---|---|---|---|---|
| 2026-11-23 | M2（用户确认） | 两检索臂共用前 8、9 或 12 个候选，正文预算各 256 | 保留 8。9 和 12 均修复 130100/99，但增加完整成本，原始检索平均效用下降，abrupt 最佳臂效用在 8 时最高。 | 主本 `f3e82d3` 的 `select_context`；沿用 `m2_development_20261119` 的全表、交接和已有回放。8/9/12 各复算 7,200 行，最佳固定臂映射一致。[对照与交付材料](../deliverables/M2_notes.md) | 待 M4 本人核对并填写姓名、日期和验收结果 | 已看六条开发对话；未运行正式实验 |

初始定位：release-2只给任务与接口，成员自行实现、测试与解释。

| 2026-11-23 | M4（实现草案） | 冻结需要绑定完整计划与证据 | freeze_protocol 的 cfg 改为含 config/baselines/evaluation_seeds/used_seeds 的计划对象；正式结果状态为 computed_pending_review | m4-*、scripts/run_m4_formal.py、docs/M4_FORMAL_WORKFLOW.md | 待 M3/M5 及全组确认 | 开发阶段；仅已看 demo，未运行正式数据 |

| 2026-11-25 | M4（自动技术核对） | 核对M2保留8的开发证据和交付一致性 | 7,200行全表、36行候选对话指标及差值与M4独立运行一致；支持保留8，基线映射不变 | scripts/verify_m4_m2_acceptance.py；deliverables/M4_M2_acceptance_20261125.json | 技术核对通过；本人签收及团队批准仍待完成，不代签 | 已看开发/demo；未运行正式实验 |

| 2026-11-26 | M4（用户授权补充计划并推进E1，Codex协助） | Methods需要七方法效果、特征贡献、题型变化及成本取舍的可区分证据 | 按E1–E5推进。E1保留两场景CTS−开发固定臂主比较及95%/97.5%区间，新增CTS−TS、CTS−RuleRouter探索性95%配对区间和五指标分解；development/demo分别分析，不重选demo基线。后续特征消融、阶段曲线与λ重放独立记录 | docs/M4_FORMAL_WORKFLOW.md；scripts/m4_analysis.py；scripts/run_m4_experiment1.py；deliverables/M4_notes.md | 用户已授权计划及E1推进；M3统计复核和正式冻结所需真实团队批准另行记录，未代签 | 已完成6条development及12条demo的回放核验和新分析；复用四臂表，未生成60条正式数据；两个run均为exploratory_complete_pending_review |

| 2026-11-26 | M4（用户授权准备60种子、冻结方案及人工清单，Codex协助） | 将E1新增分析纳入准确版本批准，并准备未碰撞候选和可填写材料 | 候选stable930000–930029、abrupt930100–930129；可见材料保守排除154种子且无扫描错误/碰撞。plan.analysis_spec为必需，code绑定新增analysis共五项；每人最终批准需seeds_disclosed及additional_dialogue_seeds，额外种子必须纳入plan.used_seeds。复用原7,200行全臂表并重核开发证据；0.02阈值待本人确认 | scripts/m4_protocol.py；scripts/run_m4_formal.py；scripts/prepare_m4_formal.py；deliverables/m4_formal_preparation_20261126；[人工清单](../deliverables/m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) | 机器准备与47项测试通过；十题联合判定、M3统计复核、成员未共享种子披露及准确版本批准待本人完成。未签模板全false、无approvals.json | 只准备60候选及冻结草案，未生成正式对话、未冻结；正式登记仍为空 |

| 2026-12-02 | M5 / Fang Ruiyu（Codex 协助实现，待本人复核） | 发布汇总与完整归档结构不同；M5 需要在新内核独立运行 | 统一入口按明确来源分流；读取/导出均核验且不覆盖上游；只替换三个 M5 单元，默认关闭自动导出 | scripts/m5_pipeline.py、m5_raw.py、m5_extensions.py；release 的三个 M5 单元；docs/M5_COMPLETE_WORKFLOW.md。工作本哈希改变，M4 需刷新正式准备材料绑定 | 待 M4/M3 和全组确认；尚未代发通知或代签 | 已看发布开发汇总及本地 development/demo；68 项 M5 测试与新内核运行通过；无正式实验 |

| 2026-12-03 | M4（Codex 协助） | 正式 E1 和归档后验收 | 技术预检、种子防重、冻结与登记完成后直接运行。归档后独立重算主效应和区间。E2、E3、A1–A7 使用 E1 归档做探索性补充 | [结果及证据](../deliverables/m4_experiment_results_20261203/README.md)，docs/M4_FORMAL_WORKFLOW.md，formal_runs.json | 技术核验通过，M3/M5 验收待成员完成 | 60 条正式对话，两个场景各 30 条 |


## 2026-12-04：M5 正式 E1 与千问精简表适配

Fang Ruiyu 的 M5 工作由 Codex 协助接入 `m5-results-selection-v1` 配置文件。原 `load_verified_run`、`build_figures`、`export_visual_evidence` 三接口不变；输入为文件时，按显式两份结果索引校验并分别统计。来源种子、主参照和区间不混合。实际代码及源表已看，生成图用于本批结果解释，不构成新实验或事前注册。

混合来源图表导出到 `outputs/m5_results/<render_id>/`，保留每图来源、转换、样本和区间信息；重复 ID 拒绝覆盖。来源、Notebook 与正式登记不修改。旧目录型输入继续使用原适配器。接收人 M3/M4/全组尚待确认；具体回执见 `deliverables/M5_RESULTS_HANDOFF_20261204.md`。
