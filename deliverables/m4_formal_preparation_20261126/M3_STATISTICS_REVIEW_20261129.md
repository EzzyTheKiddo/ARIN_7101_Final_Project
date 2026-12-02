# M3 统计复核记录（2026-11-29）

**状态：已从 demo 逐题回放复算全部统计，M3 已确认本次技术复核。** 本记录基于团队仓库 `de3394d50c227a5012b656dd6e742b51e8a75132` 的 E1 准备包。复算使用 12 条已查看的 demo 对话，每场景 6 条。正式实验结果另待归档后核验。本复算与记录初稿有 AI 辅助。

## 主比较复算

按 `scenario` 和对话 `seed` 对齐 LaplaceCTS 与固定臂，从 [episode_metrics.csv](validation_tables/episode_metrics.csv) 逐对话求差，再在场景内对六个差值等权求均值。使用随机种子 2026 进行 2,000 次配对对话百分位 bootstrap。两项主比较均核对双侧 95% 区间和用于两项主比较校正的 97.5% 区间。

| 场景 | 固定臂 | n | Δ 效用 | 95% 区间 | 97.5% 区间 |
|---|---|---:|---:|---|---|
| stable | recent_short | 6 | +0.04974094 | [0.04011913, 0.05917670] | [0.03928467, 0.06072211] |
| abrupt | resolved_tfidf | 6 | +0.06205648 | [0.04352919, 0.08478950] | [0.04117147, 0.08937581] |

与 [primary_effects.csv](validation_tables/primary_effects.csv) 的点估计和区间端点差异均在绝对容差 1e-12 内。重新汇总 [development_outcomes.csv](development_outcomes.csv) 的 7,200 行，先对每个对话和臂取平均，再按场景等权平均各对话。stable 的开发最优固定臂为 recent_short（0.807959），abrupt 为 resolved_tfidf（0.629221），均与 [plan.json](plan.json) 一致。

## 探索性比较与效用分解

CTS–TS、CTS–RuleRouter 的五项指标在两个场景共 20 个探索性估计及其 95% 区间均复现，绝对容差为 1e-12。CTS–TS 的效用差在 stable/abrupt 为 +0.081780/+0.134228，CTS–RuleRouter 为 −0.030802/−0.027951。方案也将 TS–固定臂列为探索性比较。见 [direct_comparisons.csv](validation_tables/direct_comparisons.csv) 和 [plan.json](plan.json)。

核对了 36 条配对记录及六组分解均值。每条记录满足 Δ效用 = Δ正确率 − 0.5 × Δ成本 / 512。相对固定臂，stable 正确率提高 6.58 个百分点、成本增加 16.48 单位，收益主要来自正确率。abrupt 正确率提高 0.42 个百分点、成本减少 59.28 单位，收益主要来自成本下降。见 [paired_dialogue_differences.csv](validation_tables/paired_dialogue_differences.csv) 和 [effect_decomposition.csv](validation_tables/effect_decomposition.csv)。

## 2026-12-02 逐题回放复核

收到 `M4_E1_demo_20261126.zip` 后，核验 ZIP CRC 及内部 manifest 列出的 29 个文件的 SHA-256。回放文件 SHA-256 为 `6272538849feffd6e964cc4167c3180c72be79e8037f7c76f068acd5860eb4a1`，与内部清单一致。本次校验以包内清单为准。

- 验证完整组合，共 12 条对话 × 7 种方法 × 2 个算法种子（17/37）× 300 题 = 50,400 行。无重复或缺失的回放键。按场景、对话、题号及选中臂查找四臂评价表，逐行核对五项指标与效用公式。
- 从回放独立重算。先在每条轨迹内平均 300 题，再在同一对话和方法内等权平均两个算法种子。重建的 84 条对话级指标与归档一致，最大绝对偏差为 5.68e-14。
- 从重建表复算 36 条配对差值、六组效用分解、两项主比较及其 95%/97.5% 区间，以及 20 项直接探索性比较和两项 TS–固定臂比较及其 95% 区间。全部在绝对容差 1e-12 内复现。

`dialogue_unit_and_seed_averaging` 的技术复核现已完成。`statistics_review.json` 已记录本次技术核验结果，M3 已确认本次技术复核。

## 冻结前待确认
- 两个 demo 主比较的 97.5% 区间下限均高于提议的 0.02 效用阈值。正式运行前待团队确认该阈值。区间跨零时不能据此判定等效。
- 方案要求持续保留失败尝试及已用种子。复核了失败登记路径，demo 中也保留了 CTS 相对 RuleRouter 的负效用差。
- `statistics_review.json` 已记录 M3 对本次技术复核的确认。正式批准按 [人工确认清单](HUMAN_CONFIRMATION.md) 另行记录。
