# 项目进度报告｜2026 年 11 月 30 日

**M3 已复现 E1 demo 的对话级效应和区间，M4 已提交 M1 数据的技术接收记录及五名成员的归档索引。当前最直接的待办是分发原始 ZIP，让 M3 独立重建逐题统计、M5 逐图对账。** M1/M2 十题联合判定仍全部为 `pending`。准备包技术预检通过，统计确认和全员批准尚待完成；正式运行登记为空，60 条正式对话尚未启动。[成员验收指南](deliverables/M4_MEMBER_ACCEPTANCE_20261130.md) · [准备包状态](deliverables/m4_formal_preparation_20261126/readiness.json) · [正式登记](team_workspace/formal_runs.json)

## 相比 11 月 29 日的变化

| 交付 | 本轮可独立核对的结果 | 尚待验证 |
|---|---|---|
| [#12 · M3 统计复核](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/12) | 从 12 条 demo 对话、七种方法的 84 行指标复算，两场景各有 6 条独立对话。LaplaceCTS 相对开发固定臂的平均效用差在 stable 为 +0.049741，在 abrupt 为 +0.062056。两项主比较的 95% 和 97.5% 区间、20 项探索性估计及其区间、36 条配对差值和六组分解均值与提交表一致，绝对容差为 1e-12。[M3 复核记录](deliverables/m4_formal_preparation_20261126/M3_STATISTICS_REVIEW_20261129.md) | M3 仍需从 50,400 行逐题回放重建这 84 行，并与团队确认 0.02 效用阈值。统计表中的 `confirmed` 为 `false`。[统计检查表](deliverables/m4_formal_preparation_20261126/statistics_review.json) |
| [#13 · M4 数据接收与归档交接](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/13) | 核对了 M1 五个归档文件的 Git 对象标识。分别读回 M2 原始交接 ZIP 内和 M4 准备包中的四臂表，两表各 7,200 行，哈希与接收记录一致；按 `(seed,t)` 均可对应 1,800 道原题，问题文本、场景、题型和状态匹配。[技术接收记录](deliverables/M4_M1_acceptance_20261130.json) | M4 记录已在整理人本地校验五份成员 ZIP、E1 demo ZIP 和完整开发 ZIP。本轮工作区未取得这七份 ZIP，接收方仍需核对哈希、回执和差异。[七包索引](deliverables/m4_member_handoffs_20261130/README.md) |

合并复核中，准备包文件清单已补入 #12 的两份 M3 记录，46 项文件哈希全部匹配。此前 E0–E7 开发结果、小规模 demo 和 M5 成员分支测试的验证范围见上一版报告。[准备包清单](deliverables/m4_formal_preparation_20261126/package_manifest.json) · [11 月 29 日报告](https://github.com/Space-ash/ARIN_7101_Final_Project/blob/de3394d/project_progress_11.29.md)

## M1–M5 进度与下一次交付

| 成员 | 截至 11 月 30 日 | 下一次交付及接收人 |
|---|---|---|
| **M1 · 原包已通过 M4 技术核验** | 两场景六条原始对话、1,800 题真值、分布表及三则背景实例已入主线。M4 接收记录给出了 `130000/t=2` 可见前缀中的旧值、最新值和证据位置。 | 本人核对前缀和十题意见，与 M2 逐题记录结论和差异。请 M2/M4 记录实际接收版本，向 M5 确认背景页采用的实例。[原始开发包](deliverables/m1_development_20261109) · [逐题材料](deliverables/m4_formal_preparation_20261126/audit_examples.json) |
| **M2 · 四臂表已对账，联合判定待完成** | 已交付 7,200 行评价、40 条策略抽查记录及候选数 8/9/12 对照，开发默认保留 8。 | 与 M1 在十题表中逐项定案。给 M3/M4 的回执应列出实际使用的四臂表、候选数、策略版本和审查表哈希，便于冻结时核对。[联审表](deliverables/m4_formal_preparation_20261126/audit_review.csv) · [M2 技术核验](deliverables/M4_M2_acceptance_20261125.json) |
| **M3 · 对话级复算通过，逐题复核待接包** | 已核对开发固定臂选择、demo 主比较与探索性比较，并复算准确率和成本对效用差的贡献。 | 收到 E1 demo 后，先按轨迹平均 300 题，再在对话内平均算法种子 17 和 37。向 M4 提交 84 行指标的键覆盖、五项指标的最大差异及阈值意见，更新统计确认。正式运行后复核正式效应表。[归档位置与校验和](deliverables/M4_archive_handoff_20261130.md) |
| **M4 · 分发与冻结待完成** | 已交付全阶段开发结果、E1 demo 分析和未签署的正式准备包。M4 侧记录已由 50,400 行回放重建 84 行指标，逐值最大绝对差低于 1e-12。 | 确定分发渠道，向 M3/M5 提供相应原始包，收集含版本、哈希和差异的回执。收齐十题判定、统计确认和五人已用种子披露后，刷新绑定，请全员批准同一版本，再冻结、登记并运行。[人工确认清单](deliverables/m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) |
| **M5 · 八张开发图在成员分支，主线待集成** | E1–E4 开发图、支持表和解读流程已在 `m5-implementation` 交付；11 月 29 日该分支的 29 项测试通过。 | 接收完整开发包与 demo，逐图回填图表 ID、支持表和差异，确认 M1 背景实例。用 E2 两个特征变体的逐题回放补齐按题型选臂比例，再交主线集成。正式归档验收后完成最终图表、slides 和视频。[M5 分支交付](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/10) · [提交清单](deliverables/SUBMISSION_CHECKLIST.md) |
