"""Regression checks for compact releases, including deliberately rehashed errors."""
import copy
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
if __package__:
    from . import m5_results as data, m5_results_figures as plots, m5_pipeline as pipeline
else:
    import m5_results as data
    import m5_results_figures as plots
    import m5_pipeline as pipeline

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT/'configs/m5_results_20261204.json'


class CompactResultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = data.load_results(CONFIG)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='m5_compact_test_')
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.spec = copy.deepcopy(self.result['spec'])
        for study, bundle in self.result['bundles'].items():
            dest = self.root/study
            dest.mkdir()
            for name in bundle['inventory']:
                p = dest/name
                p.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(bundle['root']/name, p)
            self.spec['e1' if study == 'E1' else 'qwen']['path'] = study
        self.config = self.root/'selection.json'
        self.write_spec()

    def write_spec(self):
        self.config.write_text(json.dumps(self.spec), encoding='utf-8')

    def rebind(self, study, name):
        root = self.root/study
        index = data.read_json(root/'result_index.json')
        if study == 'E1': index['files'][name]['sha256'] = data.digest(root/name)
        else: index['evidence'][name] = data.digest(root/name)
        (root/'result_index.json').write_text(json.dumps(index), encoding='utf-8')
        self.spec['e1' if study == 'E1' else 'qwen']['index_sha256'] = data.digest(root/'result_index.json')
        self.write_spec()

    def edit_csv(self, study, name, transform):
        path = self.root/study/name
        transform(pd.read_csv(path)).to_csv(path, index=False)
        self.rebind(study, name)

    def test_sources_and_primary_results(self):
        r = self.result
        self.assertEqual(r['verification']['bound_files'], 78)
        self.assertFalse(r['verification']['raw_trajectories_verified'])
        self.assertFalse(r['verification']['human_acceptance'])
        primary = r['tables']['F1_primary_effects']
        self.assertTrue(primary.n.eq(30).all())
        self.assertTrue(primary.query("study=='E1'").ci_low.gt(0).all())
        self.assertTrue(primary.query("study=='Qwen'").ci_high.lt(0).all())
        self.assertTrue(primary.query("study=='Qwen'").reference.eq('RuleRouter').all())

    def test_index_is_pinned(self):
        self.spec['e1']['index_sha256'] = '0'*64; self.write_spec()
        with self.assertRaisesRegex(ValueError, 'index hash'): data.load_results(self.config)

    def test_modified_source_without_rehash_is_rejected(self):
        with (self.root/'E1/e1/primary_effects.csv').open('a') as f: f.write('\n')
        with self.assertRaisesRegex(ValueError, 'hash mismatch'): data.load_results(self.config)

    def test_path_escape_is_rejected(self):
        root = self.root/'Qwen'; index = data.read_json(root/'result_index.json')
        index['evidence']['../selection.json'] = data.digest(self.config)
        (root/'result_index.json').write_text(json.dumps(index))
        self.spec['qwen']['index_sha256'] = data.digest(root/'result_index.json'); self.write_spec()
        with self.assertRaisesRegex(ValueError, 'Unsafe'): data.load_results(self.config)

    def test_rehashed_missing_method_is_rejected(self):
        self.edit_csv('E1', 'e1/episode_metrics.csv', lambda f: f[f.method.ne('TS')])
        with self.assertRaisesRegex(ValueError, 'grid'): data.load_results(self.config)

    def test_rehashed_missing_dialogue_is_rejected(self):
        self.edit_csv('Qwen', 'full_dialogues.csv', lambda f: f[f.seed.ne(940000)])
        with self.assertRaisesRegex(ValueError, 'grid'): data.load_results(self.config)

    def test_rehashed_method_mean_is_rejected(self):
        self.edit_csv('Qwen', 'full_methods.csv', lambda f: f.assign(y=f.y+.01))
        with self.assertRaisesRegex(ValueError, 'Numeric mismatch'): data.load_results(self.config)

    def test_rehashed_utility_formula_error_is_rejected(self):
        self.edit_csv('E1', 'e1/episode_metrics.csv', lambda f: f.assign(utility=f.utility+.01))
        with self.assertRaisesRegex(ValueError, 'Numeric mismatch'): data.load_results(self.config)

    def test_rehashed_e1_family_interval_is_rejected(self):
        self.edit_csv('E1', 'e1/primary_effects.csv', lambda f: f.assign(family_low=f.family_low+.005))
        with self.assertRaisesRegex(ValueError, 'Numeric mismatch'): data.load_results(self.config)

    def test_rehashed_qwen_family_interval_is_rejected(self):
        self.edit_csv('Qwen', 'full_effects.csv', lambda f: f.assign(low_97_5=f.low_97_5+.005))
        with self.assertRaisesRegex(ValueError, 'Numeric mismatch'): data.load_results(self.config)

    def test_wrong_primary_reference_is_rejected(self):
        self.edit_csv('Qwen', 'full_effects.csv', lambda f: f.assign(primary=False))
        with self.assertRaisesRegex(ValueError, 'primary'): data.load_results(self.config)

    def test_seed_overlap_is_rejected(self):
        p = self.root/'Qwen/full_plan.json'; d = data.read_json(p)
        d['dialogue_seeds']['stable'][0] = 930000
        p.write_text(json.dumps(d)); self.rebind('Qwen', 'full_plan.json')
        with self.assertRaisesRegex(ValueError, 'overlap'): data.load_results(self.config)

    def test_wrong_e2_direction_is_rejected(self):
        self.edit_csv('E1', 'e2/variant_effects.csv', lambda f: f.assign(direction='variant_minus_default'))
        with self.assertRaisesRegex(ValueError, 'direction'): data.load_results(self.config)

    def test_e2_paired_values_checked_not_just_means(self):
        def mutate(f):
            group=f.index[(f.scenario=='stable') & (f.method=='LaplaceCTS') & (f.metric=='utility')][:2]
            f.loc[group,'difference'] += [.01,-.01]
            return f
        self.edit_csv('E1', 'e2/variant_dialogue_differences.csv', mutate)
        with self.assertRaisesRegex(ValueError, 'Numeric mismatch'): data.load_results(self.config)

    def test_constant_feature_counts_are_not_booleans(self):
        self.edit_csv('E1', 'e2/constant_feature_checks.csv', lambda f: f.assign(selected_features_verified=1))
        with self.assertRaisesRegex(ValueError, 'Constant-feature'): data.load_results(self.config)

    def test_missing_whole_routing_group_is_not_zero_filled(self):
        self.edit_csv('Qwen', 'full_routing.csv', lambda f: f[~(f.scenario.eq('stable') & f.phase.eq('post') & f.method.eq('LaplaceCTS'))])
        with self.assertRaisesRegex(ValueError, 'grid'): data.load_results(self.config)

    def test_sparse_zero_arms_are_restored(self):
        f = self.result['tables']['A3_Qwen_routing']
        self.assertEqual(len(f), 48)
        self.assertTrue(f.selections.eq(0).any())
        np.testing.assert_allclose(f.groupby(['scenario','phase','method']).share.sum(), 1, atol=1e-9)

    def test_missing_answer_status_arm_is_rejected(self):
        self.edit_csv('Qwen', 'full_answer_status.csv', lambda f: f[f.arm.ne('tfidf')])
        with self.assertRaisesRegex(ValueError, 'grid'): data.load_results(self.config)

    def test_process_endpoint_is_checked(self):
        def mutate(f):
            f.loc[f.t.eq(299), 'effect'] += .01
            return f
        self.edit_csv('E1', 'e3/cumulative_effects.csv', mutate)
        with self.assertRaisesRegex(ValueError, 'Numeric mismatch'): data.load_results(self.config)

    def test_units_and_no_invented_qwen_phase_intervals(self):
        f = self.result['tables']['F4_E2_ablation']
        np.testing.assert_allclose(f.query("metric=='y'").display_effect, f.query("metric=='y'").effect*100)
        np.testing.assert_allclose(f.query("metric=='cost'").display_effect, f.query("metric=='cost'").effect)
        self.assertTrue(self.result['tables']['A1_phase_effects'].query("study=='Qwen'")[['low','high']].isna().all().all())
        # Check the substantive ranking statement rather than hardcoding the prose.
        for _, g in self.result['tables']['F2_accuracy_cost'].groupby(['study','scenario']):
            self.assertEqual(g.loc[g.utility.idxmax(), 'method'], 'RuleRouter')

    def test_e1_bootstrap_resamples_dialogues(self):
        # An independent deterministic reconstruction of the first primary contrast.
        f=self.result['supporting']['E1_dialogues'].query("scenario=='stable'")
        w=f.pivot(index='seed',columns='method',values='utility').sort_index()
        differences=(w.LaplaceCTS-w.recent_short).to_numpy()
        indices=np.random.default_rng(2026).integers(30,size=(2000,30))
        interval=np.quantile(np.mean(differences[indices],axis=1),[.0125,.9875])
        row=self.result['tables']['F1_primary_effects'].query("study=='E1' and scenario=='stable'").iloc[0]
        np.testing.assert_allclose([row.ci_low,row.ci_high],interval,atol=1e-12)

    def test_unified_interface_and_export_evidence(self):
        r=pipeline.load_verified_run(self.config)
        figs,tables=pipeline.build_figures(r,r['config'])
        self.addCleanup(lambda: [plt.close(f) for f in figs.values()])
        self.assertEqual(len(figs),10)
        # Each primary effect is plotted at the corresponding published coordinate.
        for ax,study in zip(figs['F1_primary_effects'].axes,('E1','Qwen')):
            points=[line.get_xdata()[0] for line in ax.lines if line.get_marker()=='o']
            expected=tables['F1_primary_effects'].query('study==@study').set_index('scenario').loc[list(data.SCENES)].effect
            np.testing.assert_allclose(points,expected)
        with patch.object(plots,'ROOT',self.root):
            target=pipeline.export_visual_evidence(figs,tables,self.config,'review')
            with self.assertRaises(FileExistsError): pipeline.export_visual_evidence(figs,tables,self.config,'review')
        manifest=data.read_json(target/'reports/figure_manifest.json')
        self.assertEqual(len(list((target/'figures').glob('*.png'))),10)
        self.assertEqual(len(list((target/'figures').glob('*.svg'))),10)
        self.assertEqual(len(list((target/'tables').glob('*.csv'))),18)
        for name,sha in manifest['files'].items(): self.assertEqual(data.digest(target/name),sha)
        for url in re.findall(r'(?:href|src)="([^"]+)"',(target/'index.html').read_text(encoding='utf-8')):
            self.assertTrue((target/url).is_file(),url)
        portable=data.load_results(target/'config/source_selection.json')
        for name,frame in r['tables'].items(): pd.testing.assert_frame_equal(frame,portable['tables'][name])
        # Raw evidence remains explicitly outside the claimed verification scope.
        self.assertFalse(manifest['verification']['raw_trajectories_verified'])

    def test_changed_figure_table_is_rejected_before_writing(self):
        tables={k:v.copy() for k,v in self.result['tables'].items()}
        tables['F1_primary_effects'].loc[0,'effect'] += 1
        with self.assertRaises(AssertionError):
            plots.export_visual_evidence(dict.fromkeys(tables),tables,self.config,'wrong',self.root/'export')
        self.assertFalse((self.root/'export').exists())

    def test_invalid_render_identifier_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'Invalid render'):
            plots.export_visual_evidence({}, {}, self.config, '../escape', self.root)


if __name__ == '__main__':
    unittest.main()
