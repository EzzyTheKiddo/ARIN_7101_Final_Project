# M1–M5 交接包｜2026 年 11 月 30 日

五个成员包均已生成并校验。包内含角色验收说明、对应证据和校验清单。正式准备相关文件取自上游主线 `de3394d`，E1 demo 和完整开发轨迹沿用原始运行归档。ZIP 目前位于整理人的本地 `outputs/archives/`，待通过团队确认的渠道分发。成员可先用本 PR 中的验收指南和下表中的仓库证据开始复核。[验收指南](../M4_MEMBER_ACCEPTANCE_20261130.md) · [正式准备基线](https://github.com/Space-ash/ARIN_7101_Final_Project/tree/de3394d50c227a5012b656dd6e742b51e8a75132/deliverables/m4_formal_preparation_20261126)

| 成员包 | 仓库中可直接复核的材料 | ZIP SHA-256 |
|---|---|---|
| `M1_acceptance_20261130.zip` | [原始对话与独立真值](../m1_development_20261109/) · [M4 技术接收记录](../M4_M1_acceptance_20261130.json) | `38bab24c0777d37c1a7604d65ad9359ba3df1f8635a71ee6598da7d547e40a4f` |
| `M2_acceptance_20261130.zip` | [开发四臂结果](../m4_formal_preparation_20261126/development_outcomes.csv) · [十题联审表](../m4_formal_preparation_20261126/audit_review.csv) | `687c42fff50a04a71dffb220b67bd34527410dc517b715399105131e5c148d18` |
| `M3_acceptance_20261130.zip` | [PR #12 统计复核](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/12) · [84 行对照表](../m4_formal_preparation_20261126/validation_tables/episode_metrics.csv) · [逐题表校验和](../M4_archive_handoff_20261130.md) | `a59660a5205e2408d974097b245acb96b07a32780be27e07d6f6b4c434a19349` |
| `M4_acceptance_20261130.zip` | [预检状态](../m4_formal_preparation_20261126/readiness.json) · [待签对象](../m4_formal_preparation_20261126/approval_request.json) · [确认步骤](../m4_formal_preparation_20261126/HUMAN_CONFIRMATION.md) | `c7bb5d9050cc7bb378bdcefdf8da163d154366b503adba603ec58dca17b71cf5` |
| `M5_acceptance_20261130.zip` | [M5 开发图交付](https://github.com/Space-ash/ARIN_7101_Final_Project/pull/10) · [完整开发结果](../../docs/EXPERIMENT_RESULTS_DEVELOPMENT_20261126.md) · [E2 原始文件位置](../M4_archive_handoff_20261130.md) | `3d2bd0cf2a82aa466f912a40c6037824bc543f583d284d3a5ba8934220eaa625` |

## 完整运行归档

| 归档 | 范围 | ZIP SHA-256 |
|---|---|---|
| `M4_E1_demo_20261126.zip` | 30 个文件，含原始清单、50,400 行逐题回放和代码快照 | `db7d5462f5b16029d49ec5400055735b545ca65fc0cfbbb7f4c132df5aab0a50` |
| `M4_full_development_20261126.zip` | 1,379 个文件，含 E0–E7 开发轨迹及分析来源 | `54fe222e2662cced9e2fe00374fbf5b869284763ca5dc989a9acc6ce267452df` |

收到 ZIP 后可用 `Get-FileHash -Algorithm SHA256 <文件>` 或 `sha256sum <文件>` 对照本页。完整归档内的运行 ID、逐题表哈希和 E2 文件位置见交接记录。[归档交接记录](../M4_archive_handoff_20261130.md)
