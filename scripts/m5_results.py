"""Verified compact-table adapter for the December E1 and Qwen releases.

Reads data only: it never executes archived code, calls an API, or declares
human acceptance. Dialogue-level checks do not verify the original trajectories.
"""
from __future__ import annotations
import hashlib
import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd

SCENES = ('stable', 'abrupt')
ARMS = ('recent_short', 'recent_long', 'tfidf', 'resolved_tfidf')
METHODS = (*ARMS, 'TS', 'LaplaceCTS', 'RuleRouter')
METRICS = ('y', 'cost', 'utility', 'coverage', 'outdated')
TELEMETRY = ('prompt_tokens', 'completion_tokens', 'elapsed_ms', 'charged_cny')
PHASES = ('pre', 'post')
QTYPES = ('recent', 'historical')
SCHEMA = 'm5-results-selection-v1'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def close(actual, expected, metric='utility'):
    # Qwen exports ten significant digits. Allow their bounded rounding error,
    # not a change of inferential unit or materially different estimates.
    atol = 2e-6 if metric in ('cost', *TELEMETRY[:3]) else 2e-9
    if metric == 'charged_cny':
        atol = 2e-12
    require(np.isfinite(actual).all() and np.isfinite(expected).all()
            and np.allclose(actual, expected, rtol=2e-9, atol=atol),
            'Numeric mismatch: ' + metric)


def grid(frame, keys, expected):
    require(set(keys) <= set(frame.columns), 'Missing key columns')
    require(not frame.duplicated(keys).any(), 'Duplicate keys: ' + str(keys))
    require(set(frame[keys].itertuples(index=False, name=None)) == set(expected),
            'Incomplete or unexpected grid: ' + str(keys))


def same_values(actual, expected, keys, metrics):
    grid(actual, keys, expected[keys].itertuples(index=False, name=None))
    a = actual.set_index(keys).sort_index()
    b = expected.set_index(keys).sort_index()
    for metric in metrics:
        close(a[metric].to_numpy(), b[metric].to_numpy(), metric)


def source_bundle(config_path, spec, label):
    root = (config_path.parent / spec['path']).resolve()
    index_path = root / 'result_index.json'
    require(digest(index_path) == spec['index_sha256'], label + ' index hash mismatch')
    index = read_json(index_path)
    entries = index['files'] if label == 'E1' else index['evidence']
    inventory = {'result_index.json': digest(index_path)}
    for name, entry in entries.items():
        path = (root / name).resolve()
        require(not Path(name).is_absolute() and path.is_relative_to(root)
                and path != root, 'Unsafe source path')
        expected = entry['sha256'] if isinstance(entry, dict) else entry
        require(path.is_file() and digest(path) == expected, label + ' hash mismatch: ' + name)
        inventory[name] = expected
    return dict(root=root, index=index, inventory=inventory, used=set())


def bound(bundle, name, csv=True):
    require(name in bundle['inventory'], 'Unbound source: ' + name)
    bundle['used'].add(name)
    path = bundle['root'] / name
    return pd.read_csv(path) if csv else read_json(path)


def dialogues(frame, seeds, cfg, extra=()):
    grid(frame, ['scenario', 'seed', 'method'],
         ((s, seed, m) for s in SCENES for seed in seeds[s] for m in METHODS))
    for metric in (*METRICS, *extra):
        require(np.isfinite(frame[metric]).all(), 'Nonfinite dialogue metric')
    require(frame[['y', 'coverage', 'outdated']].ge(0).all().all()
            and frame[['y', 'coverage', 'outdated']].le(1).all().all(), 'Invalid rate')
    require(frame.cost.ge(0).all(), 'Negative cost')
    close(frame.utility.to_numpy(),
          (frame.y - cfg['lambda'] * frame.cost / cfg['cost_reference']).to_numpy())


def delta(frame, scene, method, reference, metric):
    wide = frame[frame.scenario.eq(scene)].pivot(index='seed', columns='method', values=metric).sort_index()
    return (wide[method] - wide[reference]).to_numpy()


def verify_e1(e, cfg, baselines, seeds):
    d = bound(e, 'e1/episode_metrics.csv')
    dialogues(d, seeds, cfg)
    means = d.groupby(['scenario', 'method'])[list(METRICS)].mean().reset_index()
    same_values(bound(e, 'e1/method_summary.csv'), means, ['scenario', 'method'], METRICS)
    primary = bound(e, 'e1/primary_effects.csv')
    secondary = bound(e, 'e1/secondary_effects.csv')
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    for frame, method in ((primary, 'LaplaceCTS'), (secondary, 'TS')):
        grid(frame, ['scenario', 'method', 'baseline'], ((s, method, baselines[s]) for s in SCENES))
        require(frame.n.eq(30).all(), 'Wrong independent dialogue count')
    # Match the published sampling order: CTS then TS within each scenario.
    for s in SCENES:
        for frame, method in ((primary, 'LaplaceCTS'), (secondary, 'TS')):
            diff = delta(d, s, method, baselines[s], 'utility')
            draws = rng.choice(diff, (cfg['n_bootstrap'], len(diff))).mean(axis=1)
            row = frame[frame.scenario.eq(s)].iloc[0]
            close(np.array([row.effect, row.low, row.high]),
                  np.r_[diff.mean(), np.quantile(draws, [.025, .975])])
            if method == 'LaplaceCTS':
                close(np.array([row.family_low, row.family_high]), np.quantile(draws, [.0125, .9875]))
    pairs = bound(e, 'e1/paired_dialogue_differences.csv')
    refs = {'cts_vs_fixed': None, 'cts_vs_ts': 'TS', 'cts_vs_router': 'RuleRouter'}
    grid(pairs, ['scenario', 'seed', 'comparison', 'reference'],
         ((s, seed, comp, ref or baselines[s]) for s in SCENES
          for seed in seeds[s] for comp, ref in refs.items()))
    direct = bound(e, 'e1/direct_comparisons.csv')
    grid(direct, ['scenario', 'comparison', 'reference', 'metric'],
         ((s, comp, ref, m) for s in SCENES for comp, ref in list(refs.items())[1:] for m in METRICS))
    require(direct.n.eq(30).all(), 'Wrong direct-comparison n')
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    for s in SCENES:
        indices = rng.integers(0, 30, (cfg['n_bootstrap'], 30))
        for comp, ref in refs.items():
            ref = ref or baselines[s]
            for metric in METRICS:
                diff = delta(d, s, 'LaplaceCTS', ref, metric)
                g = pairs[pairs.scenario.eq(s) & pairs.comparison.eq(comp)].sort_values('seed')
                close(g['delta_' + metric].to_numpy(), diff, metric)
                if comp != 'cts_vs_fixed':
                    row = direct[direct.scenario.eq(s) & direct.comparison.eq(comp) & direct.metric.eq(metric)].iloc[0]
                    close(np.array([row.effect, row.low, row.high]),
                          np.r_[diff.mean(), np.quantile(diff[indices].mean(axis=1), [.025, .975])], metric)
    decomposition = bound(e, 'e1/effect_decomposition.csv')
    same_values(decomposition, pairs.groupby(['scenario', 'comparison', 'reference'])
                [['delta_' + m for m in METRICS]].mean().reset_index(),
                ['scenario', 'comparison', 'reference'], ['delta_' + m for m in METRICS])
    return d, means, primary, direct


def verify_qwen(q, cfg, baselines, seeds):
    d = bound(q, 'full_dialogues.csv')
    dialogues(d, seeds, cfg, TELEMETRY)
    metrics = (*METRICS, *TELEMETRY)
    means = d.groupby(['scenario', 'method'])[list(metrics)].mean().reset_index()
    same_values(bound(q, 'full_methods.csv'), means, ['scenario', 'method'], metrics)
    effects = bound(q, 'full_effects.csv')
    pairs = lambda s: [('LaplaceCTS', 'RuleRouter'), ('LaplaceCTS', baselines[s]),
                       ('LaplaceCTS', 'TS'), ('TS', baselines[s]), ('RuleRouter', baselines[s])]
    grid(effects, ['scenario', 'method', 'reference', 'metric'],
         ((s, m, ref, metric) for s in SCENES for m, ref in pairs(s) for metric in metrics))
    require(effects.n.eq(30).all(), 'Qwen n must count dialogues')
    expected_primary = effects.method.eq('LaplaceCTS') & effects.reference.eq('RuleRouter') & effects.metric.eq('utility')
    require(effects.primary.equals(expected_primary), 'Wrong Qwen primary comparison')
    rng = np.random.default_rng(cfg['bootstrap_seed'])
    for s in SCENES:
        indices = rng.integers(0, 30, (cfg['n_bootstrap'], 30))
        for row in effects[effects.scenario.eq(s)].itertuples():
            diff = delta(d, s, row.method, row.reference, row.metric)
            samples = diff[indices].mean(axis=1)
            close(np.array([row.effect, row.low_95, row.high_95]),
                  np.r_[diff.mean(), np.quantile(samples, [.025, .975])], row.metric)
            if row.primary:
                close(np.array([row.low_97_5, row.high_97_5]), np.quantile(samples, [.0125, .9875]))
            else:
                require(np.isnan(row.low_97_5) and np.isnan(row.high_97_5), 'Unexpected family interval')
    return d, means, effects


def verify_e2(e, cfg, baselines, seeds, e1_dialogues):
    d = bound(e, 'e2/episode_metrics.csv')
    require(set(d.variant) == {'default', 'constant_features'}, 'Wrong E2 variants')
    for variant in ('default', 'constant_features'):
        dialogues(d[d.variant.eq(variant)], seeds, cfg)
    same_values(d[d.variant.eq('default')], e1_dialogues, ['scenario', 'seed', 'method'], METRICS)
    pairs = bound(e, 'e2/variant_dialogue_differences.csv')
    effects = bound(e, 'e2/variant_effects.csv')
    grid(effects, ['scenario', 'method', 'metric'], itertools.product(SCENES, METHODS, METRICS))
    grid(pairs, ['scenario', 'method', 'seed', 'metric'],
         ((s, m, seed, metric) for s in SCENES for m in METHODS for seed in seeds[s] for metric in METRICS))
    for f in (pairs, effects):
        require(f.variant.eq('constant_features').all() and f.direction.eq('default_minus_variant').all(),
                'Wrong E2 contrast direction')
    require(effects.n.eq(30).all() and effects.n_total.eq(30).all(), 'Wrong E2 n')
    for row in effects.itertuples():
        g = d[d.scenario.eq(row.scenario) & d.method.eq(row.method)]
        wide = g.pivot(index='seed', columns='variant', values=row.metric).sort_index()
        diff = (wide['default'] - wide.constant_features).to_numpy()
        p = pairs[pairs.scenario.eq(row.scenario) & pairs.method.eq(row.method) & pairs.metric.eq(row.metric)].sort_values('seed')
        close(p.difference.to_numpy(), diff, row.metric)
        close(np.array([row.effect]), np.array([diff.mean()]), row.metric)
        require(np.isfinite([row.low, row.high]).all() and row.low <= row.high, 'Invalid E2 interval')
        if row.method != 'LaplaceCTS':
            close(diff, np.zeros(30), row.metric)
    selection = []
    for variant in ('default', 'constant_features'):
        f = bound(e, f'e2/{variant}_arm_choice_by_query_summary.csv')
        grid(f, ['scenario', 'method', 'qtype', 'arm'], itertools.product(SCENES, METHODS, QTYPES, ARMS))
        require(f.n.eq(30).all() and f.n_total.eq(30).all() and f.n_questions.gt(0).all(), 'E2 query missingness/count mismatch')
        require(f.share.between(0, 1).all(), 'Invalid query share')
        close(f.groupby(['scenario', 'method', 'qtype']).share.sum().to_numpy(), np.ones(28))
        selection.append(f.assign(variant=variant))
    checks = bound(e, 'e2/constant_feature_checks.csv')
    grid(checks, ['scenario', 'seed', 'alg_seed'],
         ((s, seed, alg) for s in SCENES for seed in seeds[s] for alg in cfg['algorithm_seeds']))
    require(checks.selected_features_verified.eq(cfg['T']).all(), 'Constant-feature verification failed')
    return effects, pd.concat(selection, ignore_index=True)


def load_results(config_path):
    config_path = Path(config_path).resolve()
    spec = read_json(config_path)
    require(spec.get('schema') == SCHEMA, 'Unknown result-selection schema')
    e = source_bundle(config_path, spec['e1'], 'E1')
    q = source_bundle(config_path, spec['qwen'], 'Qwen')
    manifest = bound(e, 'e1/archive_manifest.normalized.json', False)
    plan = bound(q, 'full_plan.json', False)
    cfg, baselines = manifest['config'], manifest['baselines']
    require(manifest['mode'] == 'formal' and manifest['status'] == 'computed_pending_review', 'Unexpected E1 stage')
    require(manifest['plan_sha256'] == e['index']['formal_plan_sha256'] == plan['frozen_e1_plan_sha256'], 'Frozen plan mismatch')
    require(manifest['run_id'] == e['index']['formal_run'], 'Formal run mismatch')
    require(cfg == plan['config'] and baselines == plan['baselines'], 'Study configuration differs')
    require(cfg['T'] == 300 and cfg['n_formal_per_scenario'] == 30
            and cfg['algorithm_seeds'] == [17, 37] and cfg['lambda'] == .5
            and cfg['cost_reference'] == 512 and cfg['n_bootstrap'] == 2000, 'Unsupported study design')
    require(baselines == {'stable': 'recent_short', 'abrupt': 'resolved_tfidf'}, 'Fixed reference changed')
    primary_spec = manifest['analysis_spec']['primary']
    require(primary_spec['family_confidence'] == .975 and primary_spec['family_size'] == 2
            and primary_spec['reference'] == 'development_selected_fixed_arm', 'E1 primary definition changed')
    require(plan['analysis']['primary'] == 'LaplaceCTS minus RuleRouter utility by scenario'
            and plan['analysis']['primary_interval_level'] == .975, 'Qwen primary definition changed')
    e_seeds = {s: list(range(930000 + i * 100, 930030 + i * 100)) for i, s in enumerate(SCENES)}
    q_seeds = plan['dialogue_seeds']
    require(sorted(manifest['seeds']['evaluation']) == sorted(sum(e_seeds.values(), [])), 'Unexpected E1 seed grid')
    require(set(q_seeds) == set(SCENES) and all(len(set(v)) == len(v) == 30 for v in q_seeds.values()), 'Invalid Qwen seeds')
    require(len(set(sum(q_seeds.values(), []))) == 60
            and not set(sum(e_seeds.values(), [])) & set(sum(q_seeds.values(), [])), 'Study seeds overlap')
    original_hash = e['index']['runs']['e1']['original_manifest_sha256']
    for stage in ('e2', 'e3'):
        analysis = bound(e, f'{stage}/analysis_plan.normalized.json', False)
        require(analysis['source_manifest_sha256'] == original_hash, 'Exploratory source binding differs')
    ed, em, ep, direct = verify_e1(e, cfg, baselines, e_seeds)
    qd, qm, qe = verify_qwen(q, cfg, baselines, q_seeds)
    e2, selection = verify_e2(e, cfg, baselines, e_seeds, ed)
    tables = {}
    p = ep.rename(columns={'baseline': 'reference', 'family_low': 'ci_low', 'family_high': 'ci_high'})
    qp = qe[qe.primary].rename(columns={'low_97_5': 'ci_low', 'high_97_5': 'ci_high'})
    columns = ['scenario', 'reference', 'n', 'effect', 'ci_low', 'ci_high']
    tables['F1_primary_effects'] = pd.concat([p[columns].assign(study='E1'), qp[columns].assign(study='Qwen')], ignore_index=True)
    tables['F1_primary_effects']['confidence'] = .975
    tables['F2_accuracy_cost'] = pd.concat([em.assign(study='E1'), qm.assign(study='Qwen')], ignore_index=True)
    tables['F2_accuracy_cost']['accuracy_percent'] = tables['F2_accuracy_cost'].y * 100
    rows = []
    for study, data in [('E1', ed), ('Qwen', qd)]:
        for s in SCENES:
            ref = baselines[s]
            low, high = (ep[ep.scenario.eq(s)].iloc[0][['low', 'high']] if study == 'E1' else
                         qe[qe.scenario.eq(s) & qe.method.eq('LaplaceCTS') & qe.reference.eq(ref) & qe.metric.eq('utility')].iloc[0][['low_95', 'high_95']])
            accuracy = delta(data, s, 'LaplaceCTS', ref, 'y').mean()
            cost = delta(data, s, 'LaplaceCTS', ref, 'cost').mean()
            rows.append(dict(study=study, scenario=s, reference=ref, accuracy_component=accuracy,
                             cost_difference=cost, cost_component=-.5 * cost / 512,
                             effect=delta(data, s, 'LaplaceCTS', ref, 'utility').mean(), low=low, high=high, n=30, confidence=.95))
    tables['F3_decomposition'] = pd.DataFrame(rows)
    tables['F4_E2_ablation'] = e2[e2.method.eq('LaplaceCTS')].reset_index(drop=True)
    f = tables['F4_E2_ablation']
    f['display_multiplier'] = np.where(f.metric.isin(['y', 'coverage', 'outdated']), 100., 1.)
    for c in ('effect', 'low', 'high'):
        f['display_' + c] = f[c] * f.display_multiplier
    phase = bound(e, 'e3/phase_effects.csv')
    phase_means = bound(e, 'e3/phase_summary.csv')
    grid(phase_means, ['scenario', 'method', 'phase'], itertools.product(SCENES, METHODS, PHASES))
    require(phase_means.n.eq(30).all() and phase_means.n_missing.eq(0).all(), 'E1 phase n differs')
    same_values(phase_means.groupby(['scenario', 'method'])[list(METRICS)].mean().reset_index(), em,
                ['scenario', 'method'], METRICS)
    refs = {'cts_vs_fixed': None, 'cts_vs_ts': 'TS', 'cts_vs_router': 'RuleRouter'}
    grid(phase, ['scenario', 'comparison', 'reference', 'phase', 'metric'],
         ((s, c, ref or baselines[s], ph, m) for s in SCENES for c, ref in refs.items() for ph in PHASES for m in METRICS))
    require(phase.n.eq(30).all() and phase.confidence.eq(.95).all() and phase.simultaneous.eq(False).all(), 'Phase interval metadata differs')
    lookup = phase_means.set_index(['scenario', 'method', 'phase'])
    for row in phase.itertuples():
        expected = lookup.loc[(row.scenario, 'LaplaceCTS', row.phase), row.metric] - lookup.loc[(row.scenario, row.reference, row.phase), row.metric]
        close(np.array([row.effect]), np.array([expected]), row.metric)
    qph = bound(q, 'full_phases.csv')
    grid(qph, ['scenario', 'method', 'phase'], itertools.product(SCENES, METHODS, PHASES))
    same_values(qph.groupby(['scenario', 'method'])[list((*METRICS, *TELEMETRY))].mean().reset_index(), qm,
                ['scenario', 'method'], (*METRICS, *TELEMETRY))
    lookup = qph.set_index(['scenario', 'method', 'phase'])
    qrows = [dict(study='Qwen', scenario=s, phase=ph, comparison=c, reference=ref or baselines[s], n=30,
                  effect=lookup.loc[(s, 'LaplaceCTS', ph), 'utility'] - lookup.loc[(s, ref or baselines[s], ph), 'utility'],
                  low=np.nan, high=np.nan, confidence=np.nan)
             for s in SCENES for ph in PHASES for c, ref in refs.items() if c != 'cts_vs_ts']
    ephase = phase[phase.metric.eq('utility') & ~phase.comparison.eq('cts_vs_ts')].assign(study='E1')
    columns = ['study', 'scenario', 'phase', 'comparison', 'reference', 'n', 'effect', 'low', 'high', 'confidence']
    tables['A1_phase_effects'] = pd.concat([ephase[columns], pd.DataFrame(qrows)[columns]], ignore_index=True)
    tables['A2_E2_query_selection'] = selection[selection.method.eq('LaplaceCTS')].reset_index(drop=True)
    routing = bound(q, 'full_routing.csv')
    require(not routing.duplicated(['scenario', 'phase', 'method', 'arm']).any()
            and set(routing.arm) <= set(ARMS) and routing.selections.gt(0).all()
            and np.equal(routing.selections, np.floor(routing.selections)).all(), 'Invalid sparse routing table')
    totals = routing.groupby(['scenario', 'phase', 'method']).selections.sum().reset_index()
    grid(totals, ['scenario', 'phase', 'method'], itertools.product(SCENES, PHASES, METHODS))
    require(totals.selections.eq(9000).all(), 'Missing routing group or wrong denominator')
    close(routing.share.to_numpy(), (routing.selections / 9000).to_numpy())
    complete = pd.MultiIndex.from_product([SCENES, PHASES, METHODS, ARMS], names=['scenario', 'phase', 'method', 'arm'])
    routing = routing.set_index(list(complete.names)).reindex(complete, fill_value=0).reset_index()
    tables['A3_Qwen_routing'] = routing[routing.method.isin(['TS', 'LaplaceCTS', 'RuleRouter'])].reset_index(drop=True).assign(n_dialogues=30, selections_per_group=9000)
    status = bound(q, 'full_answer_status.csv')
    statuses = ('correct', 'outdated', 'unknown', 'other')
    require(set(status.status) <= set(statuses) and not status.duplicated(['scenario', 'arm', 'status']).any()
            and status['count'].gt(0).all() and np.equal(status['count'], np.floor(status['count'])).all(), 'Invalid answer-status table')
    totals = status.groupby(['scenario', 'arm'])['count'].sum().reset_index()
    grid(totals, ['scenario', 'arm'], itertools.product(SCENES, ARMS))
    require(totals['count'].eq(9000).all(), 'Missing answer-status group or wrong denominator')
    idx = pd.MultiIndex.from_product([SCENES, ARMS, statuses], names=['scenario', 'arm', 'status'])
    status = status.set_index(list(idx.names)).reindex(idx, fill_value=0).reset_index()
    for s, arm in itertools.product(SCENES, ARMS):
        correct = status[status.scenario.eq(s) & status.arm.eq(arm) & status.status.eq('correct')]['count'].iloc[0]
        close(np.array([correct / 9000]), qm[qm.scenario.eq(s) & qm.method.eq(arm)].y.to_numpy())
    status['share'] = status['count'] / 9000
    tables['A4_Qwen_answer_status'] = status.assign(n_dialogues=30, requests_per_arm=9000)
    pilot = bound(q, 'pilot_question_cost.csv')
    require(len(pilot) == 50 and not pilot.duplicated(['scenario', 'seed', 't']).any()
            and pilot.successes.eq(4).all() and pilot.usable_usage.eq(4).all()
            and np.isfinite(pilot.charged_cny).all() and pilot.charged_cny.ge(0).all(), 'Incomplete pilot cost table')
    tables['A5_Qwen_API_cost'] = pilot
    summary = bound(q, 'full_summary.json', False)
    execution = bound(q, 'full_execution_summary.json', False)
    require(summary['execution'] == execution and execution['state'] == 'complete'
            and summary['plan_sha256'] == q['inventory']['full_plan.json']
            and summary['model'] == plan['model'] == q['index']['model'], 'Qwen execution binding differs')
    require(execution['success_count'] == execution['request_count'] == 72000
            and execution['attempt_count'] == 72003 and summary['question_count'] == 18000, 'Qwen execution counts differ')
    close(np.array([pilot.charged_cny.sum()]), np.array([float(execution['prior_spend_upper_cny'])]), 'charged_cny')
    close(np.array([float(execution['confirmed_usage_cny']) + float(execution['reserved_unknown_cny']) + pilot.charged_cny.sum()]),
          np.array([float(execution['spend_upper_cny'])]), 'charged_cny')
    require(status.loc[status.status.eq('unknown'), 'count'].sum() == summary['answer_status']['unknown'], 'Unknown count differs')
    temporal = bound(e, 'e3/cumulative_effects.csv')
    grid(temporal, ['scenario', 'comparison', 'reference', 't'],
         ((s, c, ref or baselines[s], t) for s in SCENES for c, ref in refs.items() for t in range(300)))
    require(temporal.n.eq(30).all() and temporal.confidence.eq(.95).all()
            and temporal.simultaneous.eq(False).all() and temporal.interval_scope.eq('pointwise').all(), 'Cumulative interval metadata differs')
    for row in temporal[temporal.t.eq(299)].itertuples():
        close(np.array([row.effect]), np.array([300 * delta(ed, row.scenario, 'LaplaceCTS', row.reference, 'utility').mean()]))
    for frame in (phase, temporal):
        require(np.isfinite(frame[['effect', 'low', 'high']]).all().all() and frame.low.le(frame.high).all(), 'Invalid exploratory interval')
    tables['A6_E1_cumulative'] = temporal
    return dict(source_kind='compact_results', mode='m5_results', source_path=str(config_path),
                config=cfg, baselines=baselines, bundles={'E1': e, 'Qwen': q}, tables=tables,
                supporting={'E1_dialogues': ed, 'Qwen_dialogues': qd, 'E1_direct_effects': direct,
                            'Qwen_effects': qe, 'E2_all_effects': e2, 'E2_all_query_shares': selection,
                            'E1_all_phases': phase_means, 'Qwen_all_phases': qph},
                qwen_execution=execution, manifest=manifest, spec=spec,
                verification=dict(bound_files=sum(len(b['inventory']) - 1 for b in (e, q)),
                                  dialogue_aggregation_verified=True,
                                  E1_primary_and_direct_intervals_recomputed=True,
                                  Qwen_all_published_intervals_recomputed=True,
                                  E2_E3_intervals='published; not independently recomputed from raw trajectories',
                                  raw_trajectories_verified=False, human_acceptance=False))
