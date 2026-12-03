"""M5 query-conditional arm selection from a local, complete E2 development run.

Reconstruct proportions from raw choices; compare with archived M4 summaries.
This is a local reproduction, not acceptance of the historical M4 ZIPs.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import itertools
import json
from pathlib import Path
import platform
import re

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

if __package__:
    from .m4_analysis import ARMS, METHODS, METRICS, SCENARIOS, validate_outcomes, validate_replay
else:
    from m4_analysis import ARMS, METHODS, METRICS, SCENARIOS, validate_outcomes, validate_replay

ROOT = Path(__file__).resolve().parents[1]
QTYPES = ('recent', 'historical')
VARIANTS = ('default', 'constant_features')
LABELS = ('Full features', 'Constant features')
COLORS = ('#2166AC', '#7AA8CC', '#C66B20', '#6D8374')
DKEYS = ['scenario', 'seed', 'method', 'qtype', 'arm']
SKEYS = ['scenario', 'method', 'qtype', 'arm']


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
        allow_nan=False, separators=(',', ':')).encode()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def checked_table(expected, actual, keys, columns, name):
    """Compare complete keyed tables, including meaningful missing strata."""
    selected = keys + columns
    require(set(selected).issubset(actual), name + ': missing columns')
    require(not actual.duplicated(keys).any(), name + ': duplicate keys')
    try:
        pd.testing.assert_frame_equal(
            expected[selected].sort_values(keys).reset_index(drop=True),
            actual[selected].sort_values(keys).reset_index(drop=True),
            check_dtype=False, check_exact=False, rtol=0, atol=1e-12)
    except AssertionError as exc:
        raise ValueError(name + ': values or grid differ') from exc


def aggregate_choices(replay, outcomes, cfg, seeds):
    """Algorithm-seed means within dialogue, then equal-weight dialogue means.

    A never-selected arm has share=0 within an observed query stratum. A missing
    query stratum has share=NaN and contributes no observation to its mean.
    """
    validate_outcomes(outcomes, cfg, seeds)
    validate_replay(replay, outcomes, cfg)
    question_keys = ['scenario', 'seed', 't']
    require('qtype' in outcomes and outcomes.qtype.isin(QTYPES).all(), 'Unknown/missing query type')
    require(outcomes.groupby(question_keys).qtype.nunique().eq(1).all(), 'Conflicting query type')
    metadata = outcomes[question_keys + ['arm', 'qtype']]
    chosen = replay.drop(columns=['qtype'], errors='ignore').merge(metadata,
        on=question_keys + ['arm'], how='left', validate='many_to_one')
    require(len(chosen) == len(replay) and chosen.qtype.notna().all(), 'Incomplete query join')
    if 'qtype' in replay:
        require(chosen.qtype.reset_index(drop=True).equals(replay.qtype.reset_index(drop=True)),
                'Replay query metadata differs')
    keys = ['scenario', 'seed', 'method', 'alg_seed', 'qtype']
    grid = pd.MultiIndex.from_tuples([
        (s, seed, method, alg, query, arm)
        for s in SCENARIOS for seed in seeds[s] for method in METHODS
        for alg in cfg['algorithm_seeds'] for query in QTYPES for arm in ARMS
    ], names=keys + ['arm'])
    counts = chosen.groupby(keys + ['arm']).size().reindex(grid, fill_value=0)
    algorithm = counts.rename('selected_count').reset_index()
    algorithm['n_questions'] = algorithm.groupby(keys).selected_count.transform('sum')
    algorithm['observed'] = algorithm.n_questions.gt(0)
    algorithm['share'] = algorithm.selected_count / algorithm.n_questions.replace(0, np.nan)
    dialogue = algorithm.groupby(DKEYS, sort=True).agg(
        share=('share', 'mean'), n_questions=('n_questions', 'first'),
        observed=('observed', 'first'), selected_count_all_seeds=('selected_count', 'sum'),
        n_algorithm_seeds=('alg_seed', 'nunique')).reset_index()
    summary = dialogue.groupby(SKEYS, sort=True).agg(
        share=('share', 'mean'), n=('observed', 'sum'), n_total=('seed', 'size'),
        n_questions=('n_questions', 'sum')).reset_index()
    summary['n_missing'] = summary.n_total - summary.n
    summary['share_percent'] = 100 * summary.share
    return algorithm, dialogue, summary


def load_verified_e2(source):
    source = Path(source).resolve()
    manifest = read_json(source / 'manifest.json')
    require(manifest.get('experiment') == 'E2' and manifest.get('mode') == 'development'
        and manifest.get('fixture') is False and manifest.get('formal_generated') is False
        and manifest.get('status') == 'computed_pending_review', 'Expected complete development E2; no fixture/formal')
    files = manifest.get('files', {})
    require(bool(files), 'Missing source hashes')
    for name, expected in files.items():
        relative = Path(name)
        path = (source / relative).resolve()
        require(not relative.is_absolute() and path.is_relative_to(source) and path != source,
                'Unsafe manifest path: ' + name)
        require(path.is_file() and digest(path) == expected, 'Missing file or hash mismatch: ' + name)

    def bound(name):
        require(name in files, 'Required file not bound: ' + name)
        return source / name

    plan = read_json(bound('config/experiment_plan.json'))
    require(plan.get('schema_version') == 'm4-stage-plan-v1' and plan.get('stage') == 'E2'
        and plan.get('profile') == 'development' and plan.get('fixture') is False
        and plan.get('formal') is False, 'Plan mode/schema differs')
    require(canonical_hash(plan) == manifest.get('plan_sha256'), 'Plan hash differs')
    cfg, seeds = manifest['config'], manifest['seeds']
    require(cfg == plan['config'] and seeds == plan['dialogue_seeds'], 'Configuration/seeds differ')
    require(cfg['T'] == 300 and cfg['n_dev_per_scenario'] == 3
        and cfg['algorithm_seeds'] == [17, 37] and cfg.get('formal_seed') is None
        and seeds == {'stable': [130000, 130001, 130002], 'abrupt': [130100, 130101, 130102]},
        'Expected full six-dialogue development design')
    expected_variants = [dict(id='default', config={}, adapter={}, rebuild='none'),
        dict(id='constant_features', config={}, adapter={'feature_mode': 'constant'}, rebuild='none')]
    require(plan['variants'] == expected_variants, 'Unexpected E2 variant design')
    require(set(manifest['baselines']) == set(SCENARIOS)
        and all(v in ARMS for v in manifest['baselines'].values()), 'Invalid fixed references')
    source_copy = bound('config/source_manifest.json')
    baseline = read_json(source_copy)
    require(digest(source_copy) == manifest['source']['manifest_sha256']
        and baseline.get('mode') == 'development' and baseline.get('status') == 'computed_pending_review'
        and baseline['config'] == cfg and baseline['baselines'] == manifest['baselines']
        and baseline['files']['tables/development_outcomes.csv'] == manifest['source']['outcomes_sha256'],
        'Baseline provenance differs')
    require(manifest['variants'] == [dict(variant=v, dialogues=6, outcomes=7200, replay=25200,
        algorithm_seeds=[17, 37], status='computed_pending_review') for v in VARIANTS],
        'Variant execution counts differ')
    bound('config/environment.json')
    for name in ('ARIN7101_Context_Bandit_Release_Notebook.ipynb', 'm4_variants.py', 'run_m4_stages.py'):
        bound('config/code/' + name)

    algorithms, dialogues, summaries, method_metrics = [], [], [], []
    original_outcomes = original_replay = None
    for variant, specification in zip(VARIANTS, expected_variants):
        prefix = 'variants/' + variant + '/'
        variant_cfg = read_json(bound(prefix + 'config.json'))
        require(variant_cfg['config'] == cfg and variant_cfg['adapter'] == specification['adapter']
            and variant_cfg['baselines'] == manifest['baselines'], 'Variant configuration differs')
        outcomes = pd.read_csv(bound(prefix + 'tables/evaluation_outcomes.csv'))
        replay = pd.read_csv(bound(prefix + 'tables/replay.csv'))
        algorithm, dialogue, summary = aggregate_choices(replay, outcomes, cfg, seeds)
        if original_outcomes is not None:
            checked_table(original_outcomes, outcomes, ['scenario', 'seed', 't', 'arm'],
                ['question', 'qtype', *METRICS], 'E2 shared outcomes')
            other = replay.method.ne('LaplaceCTS')
            checked_table(original_replay[original_replay.method.ne('LaplaceCTS')], replay[other],
                ['scenario', 'seed', 't', 'method', 'alg_seed'], ['arm', *METRICS], 'E2 non-CTS policies')
        original_outcomes, original_replay = outcomes, replay
        checked_table(dialogue, pd.read_csv(bound(prefix + 'temporal/arm_choice_by_query.csv')),
            DKEYS, ['share', 'n_questions', 'n_algorithm_seeds', 'observed'], 'Archived dialogue choices')
        checked_table(summary, pd.read_csv(bound(prefix + 'temporal/arm_choice_by_query_summary.csv')),
            SKEYS, ['share', 'n', 'n_total', 'n_questions'], 'Archived summary choices')
        per_seed = replay.groupby(['scenario', 'seed', 'method', 'alg_seed'])[METRICS].mean()
        per_dialogue = per_seed.groupby(['scenario', 'seed', 'method']).mean().reset_index()
        checked_table(per_dialogue, pd.read_csv(bound(prefix + 'tables/episode_metrics.csv')),
            ['scenario', 'seed', 'method'], METRICS, 'Archived episode metrics')
        method_metrics.append(per_dialogue.groupby(['scenario', 'method'])[METRICS].mean().reset_index().assign(variant=variant))
        algorithms.append(algorithm.assign(variant=variant))
        dialogues.append(dialogue.assign(variant=variant))
        summaries.append(summary.assign(variant=variant))
    dialogue = pd.concat(dialogues, ignore_index=True)
    summary = pd.concat(summaries, ignore_index=True)
    paired = dialogue[dialogue.variant.eq('default')].merge(
        dialogue[dialogue.variant.eq('constant_features')], on=DKEYS,
        suffixes=('_full', '_constant'), validate='one_to_one')
    require(paired.n_questions_full.eq(paired.n_questions_constant).all(), 'Different paired query denominators')
    pairs = paired[DKEYS].copy()
    pairs['difference'] = paired.share_full - paired.share_constant
    pairs['n_questions'] = paired.n_questions_full
    pairs['observed'] = paired.observed_full & paired.observed_constant
    differences = pairs.groupby(SKEYS).agg(difference=('difference', 'mean'),
        n=('observed', 'sum'), n_total=('seed', 'size')).reset_index()
    differences['difference_pp'] = 100 * differences.difference
    for table in (pairs, differences):
        table['direction'] = 'full_minus_constant'
    tables = dict(algorithm_choices=pd.concat(algorithms, ignore_index=True), dialogue_choices=dialogue,
        selection_summary=summary, paired_dialogue_choices=pairs, paired_selection_summary=differences,
        method_metrics=pd.concat(method_metrics, ignore_index=True),
        figure_E2_query_selection=summary[summary.method.eq('LaplaceCTS')].reset_index(drop=True))
    return dict(source=source, manifest=manifest, manifest_sha256=digest(source / 'manifest.json'),
        verified_files=len(files), config=cfg, baseline_manifest=baseline, tables=tables)


def compare_published(results, source):
    """Use the existing M5 verifier for the historical published-summary schema."""
    if __package__:
        from .m5_visuals import load_verified_run
    else:
        from m5_visuals import load_verified_run
    published = load_verified_run(source)
    require(published['config'] == results['config'], 'Published/local configurations differ')
    old = published['sensitivity']['E2']['metrics']
    current = results['tables']['method_metrics']
    keys = ['scenario', 'variant', 'method']
    joined = current.merge(old[keys + METRICS], on=keys, suffixes=('_local', '_published'), validate='one_to_one')
    require(len(joined) == len(current) == len(old), 'Published comparison grid differs')
    rows = []
    for row in joined.to_dict('records'):
        for metric in METRICS:
            local, historical = row[metric + '_local'], row[metric + '_published']
            rows.append({**{key: row[key] for key in keys}, 'metric': metric,
                'local': local, 'published': historical, 'local_minus_published': local - historical})
    results['tables']['local_vs_published_E2'] = pd.DataFrame(rows)
    results['published'] = dict(source=str(Path(source).resolve()),
        manifest_sha256=published['manifest_sha256'], verified_files=published['verified_files'])


def build_figure(table):
    fig, axes = plt.subplots(2, 2, figsize=(12.6, 7.5), sharex=True)
    for row, scenario in enumerate(SCENARIOS):
        for col, query in enumerate(QTYPES):
            ax = axes[row, col]
            subset = table[(table.scenario == scenario) & (table.qtype == query)]
            ordered = subset.set_index(['variant', 'arm'])
            first = ordered.loc[('default', ARMS[0])]
            ax.set_title(f'{scenario.capitalize()} / {query}\nn={int(first.n)}/{int(first.n_total)} dialogues; {int(first.n_questions)} questions',
                         fontsize=11, loc='left', pad=12)
            left = np.zeros(2)
            for arm, color in zip(ARMS, COLORS):
                values = np.array([ordered.loc[(variant, arm), 'share_percent'] for variant in VARIANTS])
                ax.barh([1, 0], values, left=left, color=color, height=.48, label=arm, edgecolor='white', linewidth=.5)
                for y, start, width in zip([1, 0], left, values):
                    if np.isfinite(width) and width >= 7:
                        ax.text(start + width / 2, y, f'{width:.1f}%', ha='center', va='center',
                                color='white' if arm in ('recent_short', 'tfidf', 'resolved_tfidf') else '#172B3A', fontsize=9)
                left += np.nan_to_num(values)
            ax.set_yticks([1, 0], LABELS)
            ax.set_xlim(0, 100)
            ax.set_ylim(-.65, 1.65)
            ax.set_xticks([0, 25, 50, 75, 100])
            ax.set_xlabel('Mean conditional arm share (%)')
            if first.n == 0:
                ax.text(50, .5, 'No observed query stratum', ha='center')
            ax.spines[['top', 'right', 'left']].set_visible(False)
            ax.tick_params(axis='y', length=0)
    handles, labels = axes[0, 0].get_legend_handles_labels()
    fig.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, .075), ncol=4, frameon=False)
    fig.suptitle('E2: CTS arm selection by query type', fontsize=17, x=.06, ha='left', y=.98)
    fig.text(.06, .022, 'Local development reproduction | Algorithm seeds averaged within dialogue, then dialogues equally weighted.\n'
             'Small segments remain in the plot; exact values are in CSV. Descriptive proportions; no confidence intervals.', fontsize=9, color='#475569')
    fig.subplots_adjust(top=.86, bottom=.23, left=.12, right=.98, wspace=.38, hspace=.65)
    return fig


def report_text(results):
    table = results['tables']['figure_E2_query_selection']
    lines = ['# M5：E2 按题型选臂分析（本地复现）', '',
        '本次使用当前仓库代码重新运行完整开发基准和 E2。原始 M4 历史 ZIP 尚未接收，本次结果单独记录为本地复现。', '',
        '## 数据与统计口径', '',
        f"E2 运行编号：`{results['manifest']['run_id']}`。每个场景有 3 条对话，每条 300 题；算法种子为 17 和 37。每个设置包含 7,200 行四臂结果和 25,200 行逐题回放。",
        '完整特征和常量特征复用同一批对话与四臂结果，仅 CTS 的特征设置改变。重用已有开发种子不增加独立样本。',
        '逐题回放与四臂结果按 scenario、seed、t、arm 连接。先在各算法种子内计算题型条件下的选臂比例，再在同一对话内平均算法种子，最后对包含该题型的对话等权平均。',
        '出现该题型但未选择某臂时记为 0；整条对话没有该题型时记为缺失，并从该题型均值中排除。题数不作为独立样本数，也不用于跨对话加权。',
        f"本次核对 E2 归档的 {results['verified_files']} 个文件哈希，并从逐题数据独立重建两种设置下全部七方法的题型选臂表与对话指标。重建结果与本次 M4 运行导出的对应表一致。", '',
        '## 图表与观察', '',
        '![E2 按题型选臂比例](../figures/E2_query_selection.png)', '',
        '图中仅展示 CTS。完整七方法、算法种子计数、对话比例和配对差值见 tables 目录。比例图为描述性结果，没有置信区间。', '',
        '| 场景 | 题型 | 特征 | recent_short (%) | recent_long (%) | tfidf (%) | resolved_tfidf (%) | 有效对话 | 题数 |',
        '|---|---|---|---:|---:|---:|---:|---:|---:|']
    for scenario, query, variant in itertools.product(SCENARIOS, QTYPES, VARIANTS):
        group = table[(table.scenario == scenario) & (table.qtype == query) & (table.variant == variant)].set_index('arm')
        values = [f'{group.loc[arm, "share_percent"]:.3f}' for arm in ARMS]
        first = group.iloc[0]
        lines.append('| ' + ' | '.join([scenario, query, '完整' if variant == 'default' else '常量', *values,
            str(int(first.n)), str(int(first.n_questions))]) + ' |')
    lines += ['', '完整精度见 [图表支持表](../tables/figure_E2_query_selection.csv)。以下比较均为完整特征减常量特征。']
    changes = results['tables']['paired_selection_summary'].query("method == 'LaplaceCTS'")
    for scenario, query in itertools.product(SCENARIOS, QTYPES):
        group = changes[(changes.scenario == scenario) & (changes.qtype == query)].set_index('arm')
        lines.append(f'- {scenario} 的 {query} 题：recent_short 变化 {group.loc["recent_short", "difference_pp"]:+.3f} 个百分点，'
                     f'resolved_tfidf 变化 {group.loc["resolved_tfidf", "difference_pp"]:+.3f} 个百分点。其余两臂的变化完整保留在支持表中。')
    if 'published' in results:
        diff = results['tables']['local_vs_published_E2']
        lines += ['', '## 与历史发布汇总的对照', '',
            '对照表比较同一配置下两种设置、两个场景及全部七方法的五项指标，方向为本地减历史发布。历史汇总来源通过原 M5 读取器核验；本次没有原始历史逐题轨迹，无法据此定位差异原因。', '',
            '| 设置 | 准确率最大绝对差（百分点） | 效用最大绝对差 |', '|---|---:|---:|']
        for variant in VARIANTS:
            d = diff[diff.variant == variant]
            accuracy = d.loc[d.metric.eq('y'), 'local_minus_published'].abs().max() * 100
            utility = d.loc[d.metric.eq('utility'), 'local_minus_published'].abs().max()
            lines.append(f'| {variant} | {accuracy:.6f} | {utility:.9f} |')
        lines += ['', '完整差值见 [历史汇总对照表](../tables/local_vs_published_E2.csv)。本图使用本地数据，旧 E1–E4 八图仍保留原来源。两批结果应分别标明来源，取得原包后再核对逐题差异。']
    lines += ['', '## 解释边界与贡献', '',
        '两种特征设置下的选臂分布可用于检查策略如何响应题型。选臂比例本身不能说明哪种策略更准确，也不能单独解释效用变化的原因。每场景只有 3 条已见开发对话，结果不能作为正式评估结论。',
        '代码、测试和文字初稿由 Codex 协助生成；文字按 academic-humanizer 规范润色。负责人为 Fang Ruiyu，研究解释与人工验收仍待本人和组员复核。', '']
    return '\n'.join(lines)


def export_analysis(source, render_id, published_source=None):
    require(bool(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', render_id)), 'Invalid render ID')
    target = ROOT / 'outputs/development' / render_id
    require(not target.exists(), 'Output already exists; choose a new render ID')
    results = load_verified_e2(source)
    if published_source is not None:
        compare_published(results, published_source)
    target.mkdir(parents=True, exist_ok=False)
    for folder in ('figures', 'tables', 'reports', 'config/code'):
        (target / folder).mkdir(parents=True)
    for name, frame in results['tables'].items():
        frame.to_csv(target / 'tables' / (name + '.csv'), index=False, lineterminator='\n')
    figure = build_figure(results['tables']['figure_E2_query_selection'])
    try:
        for suffix in ('png', 'svg'):
            figure.savefig(target / 'figures' / ('E2_query_selection.' + suffix), dpi=180, facecolor='white')
    finally:
        plt.close(figure)
    (target / 'reports/E2_query_interpretations.md').write_text(report_text(results), encoding='utf-8')
    code = ['m5_query_selection.py', 'm4_analysis.py']
    if published_source is not None:
        code += ['m5_visuals.py', 'm5_sensitivity.py']
    for name in code:
        (target / 'config/code' / name).write_bytes((Path(__file__).parent / name).read_bytes())
    (target / 'config/source_manifest.json').write_bytes((results['source'] / 'manifest.json').read_bytes())
    if published_source is not None:
        (target / 'config/published_manifest.json').write_bytes((Path(published_source) / 'artifact_manifest.json').read_bytes())
    (target / 'index.html').write_text('''<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>M5 E2 按题型选臂分析</title><style>body{font:16px/1.7 system-ui;max-width:1200px;margin:32px auto;padding:0 24px;color:#20344a}img{width:100%}a{color:#2166ac}</style>
<h1>M5：E2 按题型选臂分析</h1><p>本地开发复现；每场景 3 条对话。原始历史 ZIP 验收与正式评估仍待完成。</p>
<img src="figures/E2_query_selection.png" alt="CTS 按场景和题型的选臂比例">
<p><a href="figures/E2_query_selection.svg">SVG</a> · <a href="tables/figure_E2_query_selection.csv">图表 CSV</a> · <a href="reports/E2_query_interpretations.md">结果解释与局限</a> · <a href="reports/figure_manifest.json">来源与哈希清单</a></p></html>''', encoding='utf-8')
    manifest = dict(schema_version='m5-e2-query-selection-v1', source_kind='local_reproduction',
        status='development_analysis_pending_review', formal_generated=False, historical_zip_accepted=False,
        created_utc=datetime.now(timezone.utc).isoformat(), render_id=render_id,
        source_run=str(results['source']), source_manifest_sha256=results['manifest_sha256'],
        source_files_verified=results['verified_files'], raw_choices_reaggregated=True,
        algorithm_reexecuted_by_reader=False, config=results['config'],
        execution_base_commit=results['baseline_manifest'].get('base_commit'),
        baseline_working_tree_dirty=results['baseline_manifest'].get('working_tree_dirty'),
        published_comparison=results.get('published'),
        environment=dict(python=platform.python_version(), numpy=np.__version__, pandas=pd.__version__, matplotlib=matplotlib.__version__),
        files={p.relative_to(target).as_posix(): digest(p) for p in sorted(target.rglob('*')) if p.is_file()})
    (target / 'reports/figure_manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2, allow_nan=False), encoding='utf-8')
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-run', type=Path, required=True)
    parser.add_argument('--render-id', required=True)
    parser.add_argument('--published-source', type=Path)
    args = parser.parse_args()
    print(export_analysis(args.source_run, args.render_id, args.published_source))


if __name__ == '__main__':
    main()
