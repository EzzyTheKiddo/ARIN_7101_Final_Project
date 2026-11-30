# M1–M5 交接验收｜2026 年 11 月 30 日

请按角色查阅仓库中的材料并独立复核。五个验收 ZIP 均已在本地校验，待团队确认分发渠道。收到 ZIP 后，先核对 SHA-256，再核对包内清单。逐题回放和完整开发数据的文件名及校验和见交接包索引。[交接包与校验和](m4_member_handoffs_20261130/README.md) · [归档范围与文件位置](M4_archive_handoff_20261130.md)

复核后请在 PR 留下成员角色、姓名、日期、实际使用的包或源文件哈希、已验证项目及剩余差异。差异尽量附文件、`seed/t` 或图表 ID 与复现方式。PR 回执用于记录接收与复核。双人联合判定和正式批准分别在对应表格中填写。[正式确认清单](m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md)

## M1 · 原始开发数据与十题真值

1. 从 `development_dialogues.jsonl.gz` 读回 stable `130000–130002` 与 abrupt `130100–130102`。确认六条对话各 300 题，和真值审查、题型与状态分布一致。[原始开发包](m1_development_20261109/) · [M4 技术核验](M4_M1_acceptance_20261130.json)
2. 可从 `130000/t=2` 开始，只使用 `history[:43]`。公开消息 20 是旧值 `V130000000021`，最新支持是消息 21，对应 `V130000000022`。复核其余九题的公开边界、gold、证据 ID 和旧值，并与 M2 逐题对齐。[十题材料](m4_formal_preparation_20261126/audit_examples.json) · [联合审查表](m4_formal_preparation_20261126/audit_review.csv)
3. 回填本人对原包和审查意见的确认。与 M2 共同写每题 `pass`、`fail` 或 `pending`，并留下差异或未结原因。[M1 审查记录](m4_formal_preparation_20261126/M1_review.md)

## M2 · 四臂结果、策略与双人联审

1. 以 `(seed,t)` 回连 M1 原题，核对 1,800 题 × 四臂的 7,200 行。确认四臂键唯一、题目及场景/题型/状态一致，抽查成本与 `utility = y − 0.5 × cost / 512`。[开发四臂表](m4_formal_preparation_20261126/development_outcomes.csv) · [M2 接收技术核验](M4_M2_acceptance_20261125.json)
2. 按十题材料复核共 40 条策略记录的公开上下文、选择、回答、费用和评分。确认 `resolved_tfidf` 等策略的实际配置及开发候选数 8/9/12 对照，登记现行开发候选数 8。[策略核验表](m4_formal_preparation_20261126/strategy_checks.json) · [接口决策](../team_workspace/interface_decisions.md)
3. 在联合审查表中与 M1 逐题提交一致结论。回执注明 M3/M4 实际应消费的四臂表、策略配置和审查表版本。[联合审查表](m4_formal_preparation_20261126/audit_review.csv)

## M3 · E1 独立统计复核

1. 取得 E1 demo 原始归档，核对包中原始 `manifest.json` 和 `tables/replay.csv`。逐题表的 SHA-256 应为 `6272538849feffd6e964cc4167c3180c72be79e8037f7c76f068acd5860eb4a1`。抽查所选臂可按 `(scenario,seed,t,arm)` 回连 `tables/evaluation_outcomes.csv`。[逐题复核要求](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/12) · [运行文件清单](M4_archive_handoff_20261130.md)
2. 从 50,400 行回放独立重建 84 行对话指标。先在 `(scenario,seed,method,alg_seed)` 内平均 300 题，再在对话内等权平均算法种子 17 和 37。逐项对照 `y`、`cost`、`utility`、`coverage`、`outdated`，回填键覆盖、最大绝对差及无法对齐的行。[对话级参考表](m4_formal_preparation_20261126/validation_tables/episode_metrics.csv)
3. 把逐题重建与原 PR 的对话级复算接起来，确认两场景主比较、95% 与 97.5% 区间、探索性比较、效用分解和失败/负结果保留。记录你对 0.02 效用阈值的意见及团队最终决定，再据实更新本人的统计复核。[统计复核模板](m4_formal_preparation_20261126/statistics_review.template.json) · [正式方案](m4_formal_preparation_20261126/plan.json)

## M4 · 集成验收与正式预检

1. 核对 M1 原始归档和 M2 四臂表的接收证据，核验源哈希、题型对账及示例公开前缀。汇总 M3/M5 实际接收的 run ID、归档哈希和复核结论，分别记录技术检查与成员签认状态。[M1 接收证据](M4_M1_acceptance_20261130.json) · [M2 接收证据](M4_M2_acceptance_20261125.json) · [归档交接](M4_archive_handoff_20261130.md)
2. 收齐 M1/M2 十题联合判定、M3 统计复核和 M1–M5 已用对话 seed 披露。检查正式候选碰撞，在最终材料确定后刷新待签哈希，并请成员各自批准同一版本。若工作本、配置或证据在此期间改动，重新核对绑定。[确认步骤](m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) · [当前待签对象](m4_formal_preparation_20261126/approval_request.json)
3. 在冻结前复跑 `prepare_m4_formal.py preflight` 并记录剩余阻塞。当前技术预检已通过，正式登记为空，60 条正式对话尚未生成或执行。[预检状态](m4_formal_preparation_20261126/readiness.json) · [正式登记](../team_workspace/formal_runs.json)

## M5 · 读取、逐图核对与 E2 题型

1. 在独立环境按清单验证 demo 与开发归档。核对已交付的 E1–E4 图与其支持表、单位、区间及 `run_id`，并确认哪些 M1 样例用于背景页。[M5 分支交付](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/10) · [原始归档指引](M4_archive_handoff_20261130.md)
2. 在 E2 的 `variants/default` 和 `variants/constant_features` 中按 `(scenario,seed,t,arm)` 联结 `tables/replay.csv` 与 `tables/evaluation_outcomes.csv`，使用其 `qtype`。按题型先算每个算法种子的选臂比例，对话内等权平均算法种子，再在场景内按对话等权汇总。将支持表与对应 `temporal/arm_choice_by_query*.csv` 对账。每个场景有 3 条已见开发对话。[E2 输入位置](M4_archive_handoff_20261130.md) · [开发实验结果](../docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md)
3. 回传核验过的图表 ID、支持表、差异及解释；如接入修改了已绑定的工作本，请将 commit 交给 M4 复核。[提交清单](SUBMISSION_CHECKLIST.md)

## 全体成员 · 已用种子和版本确认

请逐人披露本地开发、demo、历史及失败运行中实际使用的对话种子。没有补充时，也请本人确认空列表。材料定稿后，以统一的计划、代码和证据哈希为准完成正式版本批准。[种子披露模板](m4_formal_preparation_20261126/seed_disclosure.template.json) · [正式批准模板](m4_formal_preparation_20261126/approvals.template.json)
