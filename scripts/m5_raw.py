"""Read-only M5 adapters for complete M4 development, demo and formal archives."""
from __future__ import annotations
import gzip
import json
from pathlib import Path
import sys

# M4 helpers use sibling absolute imports; support both CLI and package usage.
_scripts = str(Path(__file__).resolve().parent)
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
import numpy as np
import pandas as pd

if __package__:
    from .m5_query_selection import require, digest, read_json, checked_table, aggregate_choices
    from .m4_analysis import ARMS, METHODS, METRICS, SCENARIOS, validate_outcomes, validate_replay, paired_comparisons
    from .m4_temporal import temporal_analysis
    from .m4_protocol import REQUIRED_EVIDENCE, canonical_hash, validate_legacy_plan, validate_plan
else:
    from m5_query_selection import require, digest, read_json, checked_table, aggregate_choices
    from m4_analysis import ARMS, METHODS, METRICS, SCENARIOS, validate_outcomes, validate_replay, paired_comparisons
    from m4_temporal import temporal_analysis
    from m4_protocol import REQUIRED_EVIDENCE, canonical_hash, validate_legacy_plan, validate_plan


def primary_intervals(metrics, baselines, cfg):
    """Independently reproduce the documented M4 percentile sampling order."""
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    tables = [[], []]
    for scenario in SCENARIOS:
        wide = metrics[metrics.scenario.eq(scenario)].pivot(index='seed', columns='method', values='utility').sort_index()
        for i, method in enumerate(('LaplaceCTS', 'TS')):
            delta = (wide[method] - wide[baselines[scenario]]).to_numpy()
            samples = rng.choice(delta, size=(cfg['n_bootstrap'], len(delta)), replace=True).mean(axis=1)
            low, high = np.quantile(samples, [.025, .975])
            family = np.quantile(samples, [.0125, .9875]) if i == 0 else [np.nan, np.nan]
            tables[i].append(dict(scenario=scenario, method=method, baseline=baselines[scenario],
                n=len(delta), effect=delta.mean(), low=low, high=high, family_low=family[0], family_high=family[1]))
    return tuple(pd.DataFrame(rows) for rows in tables)


def verify_files(root):
    root = Path(root).resolve()
    manifest = read_json(root / 'manifest.json')
    files = manifest.get('files')
    require(isinstance(files, dict) and bool(files), 'Missing raw archive hashes')
    require(not (root / 'failure.json').exists(), 'Failed/incomplete archive')
    for name, expected in files.items():
        p = (root / name).resolve()
        require(not Path(name).is_absolute() and p != root and p.is_relative_to(root), 'Unsafe archive path')
        require(p.is_file() and digest(p) == expected, 'Raw archive hash mismatch: ' + name)
    return manifest


def formal_binding(root, manifest, bound):
    """Revalidate portable frozen inputs using the archive's review policy."""
    frozen = read_json(bound('config/frozen_config.json'))
    plan = frozen['plan']
    require(canonical_hash(plan) == frozen['plan_sha256'] == manifest['plan_sha256'], 'Formal plan hash differs')
    require(plan['config'] == manifest['config'] and plan['baselines'] == manifest['baselines']
        and plan['analysis_spec'] == manifest['analysis_spec'], 'Formal plan metadata differs')
    codes, evidence = {}, {}
    for name, expected in frozen['files'].items():
        parts = Path(name).parts
        require(len(parts) == 2 and parts[0] in ('code', 'evidence'), 'Unsafe frozen input path')
        p = bound('config/frozen_inputs/' + name)
        require(digest(p) == expected, 'Frozen input hash differs')
        (codes if parts[0] == 'code' else evidence)[parts[1]] = p
    require(set(codes) == {'notebook', 'runner', 'protocol', 'loader', 'analysis'}, 'Incomplete frozen code')
    if 'review_policy' in frozen or 'review_policy' in manifest:
        require(frozen.get('review_policy') == manifest.get('review_policy') == 'post_run',
                'Formal review policy differs')
        require(evidence.keys() == REQUIRED_EVIDENCE, 'Post-run review requires exactly the execution evidence')
        prefix = 'config/frozen_inputs/'
        require({name.removeprefix(prefix) for name in manifest['files'] if name.startswith(prefix)}
                == frozen['files'].keys(), 'Frozen input list differs from manifest')
        require('audit/review_snapshot.json' not in manifest['files'], 'Unexpected review snapshot for post-run policy')
        expected = dict(validate_plan(plan, evidence, codes), plan_sha256=frozen['plan_sha256'], review_policy='post_run')
        validation = read_json(bound('audit/technical_validation.json'))
        require(canonical_hash(validation) == canonical_hash(expected), 'Technical validation snapshot differs')
    else:
        validate_legacy_plan(plan, evidence, codes)
        require(digest(bound('audit/review_snapshot.json')) == digest(evidence['approvals']), 'Review snapshot differs')
    require(digest(bound('config/notebook_snapshot.ipynb')) == digest(codes['notebook'])
        == manifest['code_sha256'], 'Formal execution snapshot differs')
    return plan, pd.read_csv(evidence['development_outcomes'])


def load_raw_run(run_dir):
    root = Path(run_dir).resolve()
    m = verify_files(root)
    mode = m.get('mode')
    require(mode in ('development', 'demo', 'formal') and not m.get('fixture', False), 'Unsupported raw mode/fixture')
    require(m.get('status') in ('computed_pending_review', 'demo_complete_pending_review',
        'exploratory_complete_pending_review'), 'Raw archive not complete')
    require(mode != 'formal' or m['status'] == 'computed_pending_review', 'Formal archive not complete')
    require(not (root / 'variants').exists(), 'Use the E2 reader for stage archives; select a complete baseline/demo/formal run')
    cfg, baselines = m['config'], m['baselines']
    require(type(cfg.get('T')) is int and cfg['T'] == 300, 'Expected protocol-size raw archive')
    require(set(baselines) == set(SCENARIOS) and all(v in ARMS for v in baselines.values()), 'Invalid baselines')
    files = m['files']
    def bound(name):
        require(name in files, 'Required raw file not bound: ' + name)
        return root / name
    bound('config/environment.json')
    require(digest(bound('config/notebook_snapshot.ipynb')) == m['code_sha256'], 'Notebook snapshot hash differs')
    require(m['seeds']['algorithm'] == cfg['algorithm_seeds'], 'Algorithm seed declaration differs')
    is_baseline = 'tables/development_replay.csv' in files
    require(not is_baseline or mode == 'development', 'Development table mixed into evaluation mode')
    data_name = 'development' if is_baseline else 'evaluation'
    outcomes = pd.read_csv(bound('tables/' + data_name + '_outcomes.csv'))
    replay = pd.read_csv(bound('tables/' + ('development_replay' if is_baseline else 'replay') + '.csv'))
    with gzip.open(bound('data/' + data_name + '_dialogues.jsonl.gz'), 'rt', encoding='utf-8') as stream:
        episodes = [json.loads(line) for line in stream if line.strip()]
    n = cfg[{'development': 'n_dev_per_scenario', 'demo': 'n_demo_per_scenario', 'formal': 'n_formal_per_scenario'}[mode]]
    seeds = {s: [e['seed'] for e in episodes if e['scenario'] == s] for s in SCENARIOS}
    declared = m['seeds']['dialogue' if is_baseline else 'evaluation']
    require(len(episodes) == 2*n and all(len(v) == n for v in seeds.values())
        and len(set(declared)) == len(declared) == 2*n
        and sorted(declared) == sorted(e['seed'] for e in episodes), 'Dialogue declarations/grid differ')
    if mode != 'development':
        require(not set(declared) & set(m['seeds']['development']), 'Development/evaluation seed overlap')
    development = None
    if mode == 'formal':
        plan, development = formal_binding(root, m, bound)
        require(all(sorted(seeds[s]) == sorted(plan['evaluation_seeds'][s]) for s in SCENARIOS), 'Formal evaluation identities differ')
        require(set(m['seeds']['development']) == set(development.seed), 'Formal development identities differ')
    elif 'tables/development_outcomes.csv' in files:
        development = pd.read_csv(bound('tables/development_outcomes.csv'))
    if development is not None:
        dev_seeds = {s: sorted(map(int, development[development.scenario.eq(s)].seed.unique())) for s in SCENARIOS}
        require(all(len(v) == cfg['n_dev_per_scenario'] for v in dev_seeds.values()), 'Development size differs')
        validate_outcomes(development, cfg, dev_seeds)
        if mode != 'development':
            require(set(development.seed) == set(m['seeds']['development']), 'Development identities differ')
        scores = development.groupby(['scenario', 'seed', 'arm']).utility.mean().groupby(['scenario', 'arm']).mean().unstack().reindex(columns=ARMS)
        require(scores.idxmax(axis=1).to_dict() == baselines, 'Baseline not reproduced from development')
    else:
        raise ValueError('Missing development data for independent baseline verification')
    validate_outcomes(outcomes, cfg, seeds)
    validate_replay(replay, outcomes, cfg)
    metadata = pd.DataFrame([dict(scenario=e['scenario'], seed=e['seed'], t=p['t'], question=p['question'],
        qtype=p['qtype'], state=p['state']) for e in episodes for p in e['probes']])
    require(all(len(e['probes']) == cfg['T'] for e in episodes), 'Archived question count differs')
    checked_table(metadata, outcomes[list(metadata.columns)].drop_duplicates(), ['scenario', 'seed', 't'],
        ['question', 'qtype', 'state'], 'Episode question metadata')
    for name, count in dict(dialogues=2*n, outcomes=2*n*cfg['T']*4,
            replay=2*n*cfg['T']*len(METHODS)*len(cfg['algorithm_seeds'])).items():
        require(m['counts'].get(name) == count, 'Raw declared counts differ: ' + name)
    per_seed = replay.groupby(['scenario', 'seed', 'method', 'alg_seed'])[METRICS].mean()
    metrics = per_seed.groupby(['scenario', 'seed', 'method']).mean().reset_index()
    overview = metrics.groupby(['scenario', 'method'])[METRICS].mean().reset_index()
    checked_table(metrics, pd.read_csv(bound('tables/episode_metrics.csv')), ['scenario', 'seed', 'method'], METRICS, 'Dialogue metrics')
    checked_table(overview, pd.read_csv(bound('tables/method_summary.csv')), ['scenario', 'method'], METRICS, 'Method summary')
    primary, secondary = primary_intervals(metrics, baselines, cfg)
    for name, table in [('primary_effects', primary), ('secondary_effects', secondary)]:
        if not is_baseline:
            checked_table(table, pd.read_csv(bound('tables/' + name + '.csv')), ['scenario', 'method'],
                ['baseline', 'n', 'effect', 'low', 'high', 'family_low', 'family_high'], 'Recomputed ' + name)
    differences, direct = paired_comparisons(metrics, baselines, cfg)
    if 'tables/direct_comparisons.csv' in files:
        checked_table(direct, pd.read_csv(bound('tables/direct_comparisons.csv')),
            ['scenario', 'comparison', 'metric'], ['reference', 'n', 'effect', 'low', 'high'], 'Direct comparisons')
    fixed = primary.rename(columns={'baseline':'reference'}).assign(comparison='cts_vs_fixed', metric='utility')
    effects = pd.concat([fixed, direct[direct.metric.eq('utility')]], ignore_index=True)
    temporal = temporal_analysis(replay, outcomes, baselines, cfg)
    algorithm, dialogue, selection = aggregate_choices(replay, outcomes, cfg, seeds)
    decomposition = differences.groupby(['scenario', 'comparison', 'reference'])[['delta_'+v for v in METRICS]].mean().reset_index()
    decomposition['accuracy_component'] = decomposition.delta_y
    decomposition['cost_component'] = -cfg['lambda'] * decomposition.delta_cost / cfg['cost_reference']
    require(np.allclose(decomposition.delta_utility, decomposition.accuracy_component + decomposition.cost_component, atol=1e-12), 'Effect decomposition differs')
    tables = dict(overview=overview, episode_metrics=metrics, effects=effects, primary=primary, secondary=secondary,
        direct=direct, differences=differences, decomposition=decomposition,
        selection=selection, dialogue_selection=dialogue, algorithm_selection=algorithm, **temporal)
    # Concrete cases are selected deterministically, preserving successes and failures.
    cases = []
    indexed = {(e['scenario'], e['seed']): e for e in episodes}
    selected = replay[replay.method.isin(['LaplaceCTS', 'TS', 'RuleRouter'])].merge(metadata, on=['scenario','seed','t'], validate='many_to_one')
    for scenario in SCENARIOS:
        for qtype in ('recent', 'historical'):
            cts = selected[(selected.scenario == scenario) & (selected.qtype == qtype) & selected.method.eq('LaplaceCTS')].sort_values(['seed','t','alg_seed'])
            for result in (0, 1):
                rows = cts[cts.y.eq(result)]
                if rows.empty:
                    continue
                r = rows.iloc[0]
                episode = indexed[(scenario, int(r.seed))]
                probe = next(p for p in episode['probes'] if p['t'] == r.t)
                cases.append(dict(scenario=scenario, seed=int(r.seed), t=int(r.t), qtype=qtype,
                    alg_seed=int(r.alg_seed), selected_arm=r.arm, y=int(r.y), utility=float(r.utility),
                    question=r.question, end=probe['end'], gold=probe['gold'], evidence=probe['evidence'],
                    selection_rule='first_sorted_CTS_success_or_failure_per_scenario_and_qtype',
                    public_history=episode['history'][:probe['end']]))
    return dict(source_dir=str(root), mode=mode, source_kind='raw_archive', manifest=m,
        config=cfg, baselines=baselines, n=n, verified_files=len(files),
        manifest_sha256=digest(root/'manifest.json'), execution_commit=m.get('base_commit'),
        raw_trajectories_verified=True, bootstrap_recomputed=True, archived_intervals_verified=not is_baseline,
        formal_content_binding_verified=mode=='formal', tables=tables, cases=cases)
