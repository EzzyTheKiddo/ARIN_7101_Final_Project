"""Synthetic-only tests for M5 raw E2 selection analysis; no experiment reruns."""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

import m5_query_selection as q
from m4_temporal import _arm_shares


def synthetic_tables(T=12):
    cfg = dict(T=T, n_dev_per_scenario=3, algorithm_seeds=[17, 37], formal_seed=None,
        n_bootstrap=200, bootstrap_seed=2026, cost_reference=512, **{'lambda': .5})
    seeds = {'stable': [130000, 130001, 130002], 'abrupt': [130100, 130101, 130102]}
    rows = []
    for scenario in q.SCENARIOS:
        for i, seed in enumerate(seeds[scenario]):
            # Unequal query counts and one entirely absent historical stratum.
            recent = [T - 2, 2, T][i]
            for t in range(T):
                for j, arm in enumerate(q.ARMS):
                    cost = 10 + j
                    rows.append(dict(scenario=scenario, seed=seed, t=t, arm=arm,
                        question=f'question {t}', qtype='recent' if t < recent else 'historical',
                        y=1, cost=cost, utility=1 - .5 * cost / 512, coverage=1, outdated=0))
    outcomes = pd.DataFrame(rows)
    question = outcomes[['scenario', 'seed', 't', 'qtype']].drop_duplicates()
    actions = []
    for row in question.itertuples(index=False):
        for method in q.METHODS:
            for alg in cfg['algorithm_seeds']:
                arm = method if method in q.ARMS else ('recent_short' if row.seed % 100 == 0 else 'resolved_tfidf')
                if method == 'LaplaceCTS' and row.seed % 100 == 2:
                    arm = 'recent_short' if alg == 17 else 'resolved_tfidf'
                actions.append(dict(scenario=row.scenario, seed=row.seed, t=row.t, method=method, alg_seed=alg, arm=arm))
    replay = pd.DataFrame(actions).merge(outcomes[['scenario', 'seed', 't', 'arm', *q.METRICS]],
        on=['scenario', 'seed', 't', 'arm'], validate='many_to_one')
    return cfg, seeds, outcomes, replay


def synthetic_archive(root):
    cfg, seeds, outcomes, replay = synthetic_tables(300)
    root.mkdir()

    def write_json(name, value):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(value), encoding='utf-8')

    def write_csv(name, frame):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(path, index=False)

    variants = [dict(id='default', config={}, adapter={}, rebuild='none'),
        dict(id='constant_features', config={}, adapter={'feature_mode': 'constant'}, rebuild='none')]
    baselines = dict(stable='recent_short', abrupt='recent_short')
    plan = dict(schema_version='m4-stage-plan-v1', stage='E2', profile='development',
        fixture=False, formal=False, config=cfg, dialogue_seeds=seeds, variants=variants)
    write_json('config/experiment_plan.json', plan)
    write_json('config/environment.json', {'test_fixture': True})
    for name in ('ARIN7101_Context_Bandit_Release_Notebook.ipynb', 'm4_variants.py', 'run_m4_stages.py'):
        path = root / 'config/code' / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('Synthetic unit test fixture; not research data.', encoding='utf-8')
    baseline = dict(mode='development', status='computed_pending_review', config=cfg,
        baselines=baselines, files={'tables/development_outcomes.csv': 'a' * 64})
    write_json('config/source_manifest.json', baseline)
    for variant in variants:
        prefix = 'variants/' + variant['id'] + '/'
        write_json(prefix + 'config.json', dict(config=cfg, adapter=variant['adapter'], baselines=baselines))
        current = replay.copy()
        if variant['id'] == 'constant_features':
            current.loc[current.method.eq('LaplaceCTS'), 'arm'] = 'recent_short'
            current = current.drop(columns=q.METRICS).merge(outcomes[['scenario', 'seed', 't', 'arm', *q.METRICS]],
                on=['scenario', 'seed', 't', 'arm'], validate='many_to_one')
        write_csv(prefix + 'tables/evaluation_outcomes.csv', outcomes)
        write_csv(prefix + 'tables/replay.csv', current)
        metrics = current.groupby(['scenario', 'seed', 'method', 'alg_seed'])[q.METRICS].mean()
        write_csv(prefix + 'tables/episode_metrics.csv', metrics.groupby(['scenario', 'seed', 'method']).mean().reset_index())
        selected = current.merge(outcomes[['scenario', 'seed', 't', 'arm', 'qtype']],
            on=['scenario', 'seed', 't', 'arm'], validate='many_to_one')
        # Upstream M4's pooled-seed implementation is an independent comparison.
        choices = _arm_shares(selected, ['qtype'], {'qtype': q.QTYPES}, cfg)
        write_csv(prefix + 'temporal/arm_choice_by_query.csv', choices)
        summary = choices.groupby(q.SKEYS).agg(share=('share', 'mean'), n=('observed', 'sum'),
            n_total=('seed', 'size'), n_questions=('n_questions', 'sum')).reset_index()
        write_csv(prefix + 'temporal/arm_choice_by_query_summary.csv', summary)
    manifest = dict(experiment='E2', mode='development', fixture=False, formal_generated=False,
        status='computed_pending_review', run_id='synthetic_test_only', config=cfg, seeds=seeds, baselines=baselines,
        plan_sha256=q.canonical_hash(plan),
        source=dict(manifest_sha256=q.digest(root / 'config/source_manifest.json'), outcomes_sha256='a' * 64),
        variants=[dict(variant=v, dialogues=6, outcomes=7200, replay=25200, algorithm_seeds=[17, 37],
            status='computed_pending_review') for v in q.VARIANTS],
        files={p.relative_to(root).as_posix(): q.digest(p) for p in root.rglob('*') if p.is_file()})
    write_json('manifest.json', manifest)


class AggregationTests(unittest.TestCase):
    def setUp(self):
        self.cfg, self.seeds, self.outcomes, self.replay = synthetic_tables()

    def test_dialogue_weighting_and_algorithm_seed_average(self):
        _, dialogue, summary = q.aggregate_choices(self.replay, self.outcomes, self.cfg, self.seeds)
        # recent shares are 1, 0, 0.5 across dialogues. Pooling questions gives
        # (10 + 0 + 6) / (10 + 2 + 12) = 2/3, which is not the required 0.5.
        row = summary.query("scenario == 'stable' and method == 'LaplaceCTS' and qtype == 'recent' and arm == 'recent_short'").iloc[0]
        self.assertAlmostEqual(row.share, .5)
        self.assertEqual(row.n, 3)
        per_dialogue = dialogue.query("seed == 130002 and method == 'LaplaceCTS' and qtype == 'recent' and arm == 'recent_short'").iloc[0]
        self.assertAlmostEqual(per_dialogue.share, .5)
        self.assertEqual(per_dialogue.n_questions, 12)
        self.assertEqual(per_dialogue.selected_count_all_seeds, 12)

    def test_zero_arm_is_distinct_from_absent_query_type(self):
        _, dialogue, summary = q.aggregate_choices(self.replay, self.outcomes, self.cfg, self.seeds)
        zero = dialogue.query("seed == 130000 and method == 'LaplaceCTS' and qtype == 'recent' and arm == 'tfidf'").iloc[0]
        self.assertEqual(zero.share, 0)
        self.assertTrue(zero.observed)
        missing = dialogue.query("seed == 130002 and qtype == 'historical'")
        self.assertTrue(missing.share.isna().all())
        self.assertTrue(missing.n_questions.eq(0).all())
        row = summary.query("scenario == 'stable' and method == 'LaplaceCTS' and qtype == 'historical' and arm == 'recent_short'").iloc[0]
        self.assertAlmostEqual(row.share, .5)
        self.assertEqual((row.n, row.n_total, row.n_missing), (2, 3, 1))

    def test_join_does_not_depend_on_row_order(self):
        expected = q.aggregate_choices(self.replay, self.outcomes, self.cfg, self.seeds)
        actual = q.aggregate_choices(self.replay.sample(frac=1, random_state=3),
            self.outcomes.sample(frac=1, random_state=4), self.cfg, self.seeds)
        for left, right in zip(expected, actual):
            pd.testing.assert_frame_equal(left, right)

    def test_missing_algorithm_seed_rejected(self):
        with self.assertRaisesRegex(ValueError, 'replay grid'):
            q.aggregate_choices(self.replay[self.replay.alg_seed.ne(37)], self.outcomes, self.cfg, self.seeds)

    def test_conflicting_query_type_rejected(self):
        self.outcomes.loc[0, 'qtype'] = 'historical'
        with self.assertRaisesRegex(ValueError, 'Conflicting query type'):
            q.aggregate_choices(self.replay, self.outcomes, self.cfg, self.seeds)

    def test_missing_selected_outcome_rejected(self):
        with self.assertRaisesRegex(ValueError, 'four-arm grid'):
            q.aggregate_choices(self.replay, self.outcomes.iloc[1:], self.cfg, self.seeds)


class ArchiveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_temp = tempfile.TemporaryDirectory(prefix='m5_e2_fixture_')
        cls.base = Path(cls.base_temp.name) / 'source'
        synthetic_archive(cls.base)

    @classmethod
    def tearDownClass(cls):
        cls.base_temp.cleanup()

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='m5_e2_test_')
        self.addCleanup(self.temp.cleanup)
        self.source = Path(self.temp.name) / 'source'
        shutil.copytree(self.base, self.source)

    def mutate_manifest(self, change):
        path = self.source / 'manifest.json'
        manifest = q.read_json(path)
        change(manifest)
        path.write_text(json.dumps(manifest), encoding='utf-8')

    def edit_csv(self, name, change):
        path = self.source / name
        frame = change(pd.read_csv(path))
        frame.to_csv(path, index=False)
        self.mutate_manifest(lambda m: m['files'].update({name: q.digest(path)}))

    def test_complete_archive_and_paired_direction(self):
        results = q.load_verified_e2(self.source)
        self.assertEqual(len(results['tables']['figure_E2_query_selection']), 32)
        diff = results['tables']['paired_selection_summary']
        row = diff.query("scenario == 'stable' and method == 'LaplaceCTS' and qtype == 'recent' and arm == 'recent_short'").iloc[0]
        self.assertAlmostEqual(row.difference_pp, -50)
        self.assertEqual(row.direction, 'full_minus_constant')
        self.assertEqual(row.n, 3)
        self.assertTrue(diff[diff.method.ne('LaplaceCTS')].difference.eq(0).all())

    def test_mode_and_fixture_rejected(self):
        for field, value in [('mode', 'formal'), ('fixture', True), ('formal_generated', True), ('status', 'failed')]:
            with self.subTest(field=field):
                original = (self.source / 'manifest.json').read_bytes()
                self.mutate_manifest(lambda m: m.update({field: value}))
                with self.assertRaisesRegex(ValueError, 'Expected complete development E2'):
                    q.load_verified_e2(self.source)
                (self.source / 'manifest.json').write_bytes(original)

    def test_changed_file_hash_rejected(self):
        with (self.source / 'variants/default/tables/replay.csv').open('a') as f:
            f.write('\n')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'):
            q.load_verified_e2(self.source)

    def test_unbound_input_rejected(self):
        self.mutate_manifest(lambda m: m['files'].pop('variants/default/tables/replay.csv'))
        with self.assertRaisesRegex(ValueError, 'not bound'):
            q.load_verified_e2(self.source)

    def test_escaped_path_rejected(self):
        self.mutate_manifest(lambda m: m['files'].update({'../outside.txt': '0' * 64}))
        with self.assertRaisesRegex(ValueError, 'Unsafe manifest path'):
            q.load_verified_e2(self.source)

    def test_wrong_plan_binding_rejected(self):
        self.mutate_manifest(lambda m: m.update(plan_sha256='0' * 64))
        with self.assertRaisesRegex(ValueError, 'Plan hash differs'):
            q.load_verified_e2(self.source)

    def test_changed_declared_counts_rejected(self):
        self.mutate_manifest(lambda m: m['variants'][0].update(replay=1))
        with self.assertRaisesRegex(ValueError, 'execution counts'):
            q.load_verified_e2(self.source)

    def test_duplicate_replay_rejected_even_after_rehash(self):
        self.edit_csv('variants/default/tables/replay.csv', lambda f: pd.concat([f, f.iloc[:1]], ignore_index=True))
        with self.assertRaisesRegex(ValueError, 'duplicate keys'):
            q.load_verified_e2(self.source)

    def test_incorrect_archived_share_rejected_even_after_rehash(self):
        def change(f):
            f.loc[0, 'share'] += .1
            return f
        self.edit_csv('variants/default/temporal/arm_choice_by_query_summary.csv', change)
        with self.assertRaisesRegex(ValueError, 'Archived summary choices'):
            q.load_verified_e2(self.source)

    def test_incorrect_metrics_rejected_even_after_rehash(self):
        def change(f):
            f.loc[0, 'utility'] += .1
            return f
        self.edit_csv('variants/default/tables/episode_metrics.csv', change)
        with self.assertRaisesRegex(ValueError, 'Archived episode metrics'):
            q.load_verified_e2(self.source)

    def test_export_csv_plot_coordinates_hashes_and_no_overwrite(self):
        results = q.load_verified_e2(self.source)
        table = results['tables']['figure_E2_query_selection']
        figure = q.build_figure(table)
        try:
            for ax, (scenario, query) in zip(figure.axes, [(s, t) for s in q.SCENARIOS for t in q.QTYPES]):
                selected = table[(table.scenario == scenario) & (table.qtype == query)].set_index(['variant', 'arm'])
                left = [0., 0.]
                for a, arm in enumerate(q.ARMS):
                    for v, variant in enumerate(q.VARIANTS):
                        patch = ax.patches[2 * a + v]
                        width = selected.loc[(variant, arm), 'share_percent']
                        self.assertAlmostEqual(patch.get_width(), width)
                        self.assertAlmostEqual(patch.get_x(), left[v])
                        left[v] += width
        finally:
            plt.close(figure)
        with patch_root(Path(self.temp.name)):
            output = q.export_analysis(self.source, 'test_render')
            with self.assertRaisesRegex(ValueError, 'already exists'):
                q.export_analysis(self.source, 'test_render')
        exported = pd.read_csv(output / 'tables/figure_E2_query_selection.csv')
        pd.testing.assert_frame_equal(table, exported, check_exact=False, rtol=0, atol=1e-12)
        manifest = q.read_json(output / 'reports/figure_manifest.json')
        self.assertFalse(manifest['historical_zip_accepted'])
        self.assertTrue(all(q.digest(output / name) == expected for name, expected in manifest['files'].items()))
        self.assertEqual((output / 'config/code/m5_query_selection.py').read_bytes(), Path(q.__file__).read_bytes())


def patch_root(path):
    return patch.object(q, 'ROOT', path)


if __name__ == '__main__':
    unittest.main(verbosity=2)
