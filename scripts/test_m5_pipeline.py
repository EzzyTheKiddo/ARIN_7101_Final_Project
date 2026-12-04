"""Independent fixtures and mutation checks for the unified M5 delivery."""
from copy import deepcopy
import gzip
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

import m5_pipeline as pipeline
import m5_raw as raw
import m5_extensions as extensions
import m5_visuals as base
import m5_query_selection as query
import m4_protocol as protocol
import test_m4_protocol as protocol_fixture
from test_m5_query_selection import synthetic_tables

PUBLISHED=base.ROOT/'deliverables/M4_full_development_20261126'


def raw_fixture(root,mode='development'):
    cfg,seeds,outcomes,replay=synthetic_tables(300)
    cfg.update(n_demo_per_scenario=3,n_formal_per_scenario=30)
    outcomes['state']=np.where((outcomes.scenario=='abrupt')&(outcomes.t>=150),'B','A')
    dev=outcomes.copy()
    if mode=='demo':
        outcomes.seed+=600000;replay.seed+=600000
    episodes=[]
    for (scenario,seed),g in outcomes.groupby(['scenario','seed']):
        probes=[dict(t=int(r.t),question=r.question,qtype=r.qtype,state=r.state,end=1,gold='synthetic_answer',evidence=0)
            for r in g.drop_duplicates('t').itertuples()]
        episodes.append(dict(scenario=scenario,seed=int(seed),probes=probes,
            history=[dict(id=0,text='SYNTHETIC UNIT TEST DATA ONLY')]))
    baselines=dict.fromkeys(raw.SCENARIOS,'recent_short')
    metrics=replay.groupby(['scenario','seed','method','alg_seed'])[raw.METRICS].mean().groupby(['scenario','seed','method']).mean().reset_index()
    overview=metrics.groupby(['scenario','method'])[raw.METRICS].mean().reset_index()
    primary,secondary=raw.primary_intervals(metrics,baselines,cfg)
    root.mkdir()
    frames={'tables/development_outcomes.csv':dev,'tables/episode_metrics.csv':metrics,'tables/method_summary.csv':overview}
    if mode=='development':
        frames['tables/development_replay.csv']=replay
    else:
        frames.update({'tables/evaluation_outcomes.csv':outcomes,'tables/replay.csv':replay,
            'tables/primary_effects.csv':primary,'tables/secondary_effects.csv':secondary})
    for name,f in frames.items():
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);f.to_csv(p,index=False)
    for name,content in {'config/notebook_snapshot.ipynb':'SYNTHETIC CODE; MUST NEVER BE EXECUTED',
        'config/environment.json':'{"test_fixture":true}'}.items():
        p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(content)
    area='development' if mode=='development' else 'evaluation'
    p=root/f'data/{area}_dialogues.jsonl.gz';p.parent.mkdir()
    p.write_bytes(gzip.compress(('\n'.join(json.dumps(e) for e in episodes)+'\n').encode(),mtime=0))
    declaration=dict(algorithm=[17,37])
    declaration['dialogue' if mode=='development' else 'evaluation']=[e['seed'] for e in episodes]
    if mode=='demo':declaration['development']=list(map(int,dev.seed.unique()))
    m=dict(mode=mode,status='computed_pending_review' if mode=='development' else 'demo_complete_pending_review',
        fixture=False,run_id='SYNTHETIC_TEST_ONLY',config=cfg,baselines=baselines,seeds=declaration,
        counts=dict(dialogues=6,outcomes=7200,replay=25200),code_sha256=query.digest(root/'config/notebook_snapshot.ipynb'),
        files={p.relative_to(root).as_posix():query.digest(p) for p in root.rglob('*') if p.is_file()})
    (root/'manifest.json').write_text(json.dumps(m),encoding='utf-8')


class RawTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture=tempfile.TemporaryDirectory();cls.dev=Path(cls.fixture.name)/'dev';cls.demo=Path(cls.fixture.name)/'demo'
        raw_fixture(cls.dev);raw_fixture(cls.demo,'demo')
    @classmethod
    def tearDownClass(cls):cls.fixture.cleanup()
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)/'source';shutil.copytree(self.demo,self.root)
    def manifest(self,change):
        p=self.root/'manifest.json';m=query.read_json(p);change(m);p.write_text(json.dumps(m),encoding='utf-8')
    def edit_csv(self,name,change):
        p=self.root/name;change(pd.read_csv(p)).to_csv(p,index=False)
        self.manifest(lambda m:m['files'].update({name:query.digest(p)}))
    def test_development_and_demo_support(self):
        for path,mode in [(self.dev,'development'),(self.demo,'demo')]:
            r=raw.load_raw_run(path)
            self.assertEqual(r['mode'],mode);self.assertEqual(len(r['tables']['episode_metrics']),42)
            self.assertTrue(r['bootstrap_recomputed']);self.assertFalse(r['formal_content_binding_verified'])
            self.assertEqual(r['archived_intervals_verified'],mode=='demo')
            zero=r['tables']['decomposition']
            np.testing.assert_allclose(zero.delta_utility,zero.accuracy_component+zero.cost_component,atol=1e-12)
    def test_unknown_fixture_failed_and_formal_without_binding_rejected(self):
        original=(self.root/'manifest.json').read_bytes()
        for update in [dict(mode='unknown'),dict(fixture=True),dict(status='failed'),dict(mode='formal')]:
            with self.subTest(update=update):
                self.manifest(lambda m:m.update(update))
                with self.assertRaises(ValueError):raw.load_raw_run(self.root)
                (self.root/'manifest.json').write_bytes(original)
    def test_unbound_input_and_tampered_file(self):
        self.manifest(lambda m:m['files'].pop('tables/replay.csv'))
        with self.assertRaisesRegex(ValueError,'not bound'):raw.load_raw_run(self.root)
        self.manifest(lambda m:m['files'].update({'tables/replay.csv':'0'*64}))
        with self.assertRaisesRegex(ValueError,'hash mismatch'):raw.load_raw_run(self.root)
    def test_unsafe_manifest_path(self):
        self.manifest(lambda m:m['files'].update({'../escape':'0'*64}))
        with self.assertRaisesRegex(ValueError,'Unsafe'):raw.load_raw_run(self.root)
    def test_entire_missing_dialogue_not_inferred_away(self):
        self.edit_csv('tables/evaluation_outcomes.csv',lambda f:f[f.seed.ne(730000)])
        self.edit_csv('tables/replay.csv',lambda f:f[f.seed.ne(730000)])
        with self.assertRaisesRegex(ValueError,'four-arm grid'):raw.load_raw_run(self.root)
    def test_declared_count_and_algorithm_seeds(self):
        self.manifest(lambda m:m['counts'].update(replay=25201))
        with self.assertRaisesRegex(ValueError,'declared counts'):raw.load_raw_run(self.root)
    def test_baseline_selection_not_from_demo(self):
        self.manifest(lambda m:m['baselines'].update(stable='tfidf'))
        with self.assertRaisesRegex(ValueError,'Baseline not reproduced'):raw.load_raw_run(self.root)
    def test_rehashed_bad_metrics_and_intervals_rejected(self):
        for name,column in [('episode_metrics','utility'),('primary_effects','low'),('secondary_effects','high')]:
            with self.subTest(name=name):
                path=self.root/'tables'/f'{name}.csv';before=path.read_bytes()
                def change(f):f.loc[0,column]+=.02;return f
                self.edit_csv('tables/'+name+'.csv',change)
                with self.assertRaises(ValueError):raw.load_raw_run(self.root)
                path.write_bytes(before);self.manifest(lambda m:m['files'].update({'tables/'+name+'.csv':query.digest(path)}))
    def test_bootstrap_sampling_matches_scalar_reference(self):
        metrics=raw.load_raw_run(self.dev)['tables']['episode_metrics'];cfg=query.read_json(self.dev/'manifest.json')['config']
        cfg['n_bootstrap']=51;rng=np.random.default_rng(cfg['bootstrap_seed']);expected=[]
        for s in raw.SCENARIOS:
            wide=metrics[metrics.scenario.eq(s)].pivot(index='seed',columns='method',values='utility').sort_index()
            for method in ['LaplaceCTS','TS']:
                d=(wide[method]-wide.recent_short).to_numpy()
                sample=np.array([rng.choice(d,len(d),replace=True).mean() for _ in range(51)])
                expected.append(np.quantile(sample,[.025,.975]))
        pri,sec=raw.primary_intervals(metrics,dict.fromkeys(raw.SCENARIOS,'recent_short'),cfg)
        actual=[pri.iloc[0],sec.iloc[0],pri.iloc[1],sec.iloc[1]]
        for row,want in zip(actual,expected):np.testing.assert_allclose([row.low,row.high],want,atol=1e-12)
    def test_raw_plot_coordinates_and_export(self):
        r=pipeline.load_verified_run(self.root);figs,tables=pipeline.build_figures(r,r['config'])
        try:
            f=tables['Raw_decomposition'].query("scenario == 'stable'").set_index('comparison').loc[list(base.COMPARISONS)]
            np.testing.assert_allclose([p.get_height() for p in figs['Raw_decomposition'].axes[0].patches[:3]],f.accuracy_component)
            with patch.object(pipeline,'ROOT',Path(self.temp.name)):
                dest=pipeline.export_visual_evidence(figs,tables,self.root,'raw_test')
                with self.assertRaises(FileExistsError):pipeline.export_visual_evidence(figs,tables,self.root,'raw_test')
            m=query.read_json(dest/'reports/figure_manifest.json')
            self.assertEqual(m['source_mode'],'demo');self.assertFalse(m['human_acceptance'])
            self.assertTrue(all(query.digest(dest/k)==v for k,v in m['files'].items()))
            exported=pd.read_csv(dest/'tables/figure_Raw_overview.csv')
            pd.testing.assert_frame_equal(exported,tables['Raw_overview'],check_exact=False,atol=1e-12,rtol=0)
            changed={k:v.copy() for k,v in tables.items()};changed['Raw_overview'].loc[0,'utility']+=1
            with self.assertRaises(AssertionError):pipeline.export_visual_evidence(figs,changed,self.root,'invalid_data')
        finally:
            for f in figs.values():plt.close(f)


class FormalBindingTests(unittest.TestCase):
    def setUp(self):
        self.fixture = protocol_fixture.ProtocolTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.build_archive()

    def build_archive(self, legacy=False):
        fixture = self.fixture
        spec = dict(plan=fixture.plan, plan_sha256=protocol.canonical_hash(fixture.plan))
        self.archive = fixture.root / ('legacy_archive' if legacy else 'post_run_archive')
        (self.archive / 'config').mkdir(parents=True)
        shutil.copyfile(fixture.codes['notebook'], self.archive / 'config/notebook_snapshot.ipynb')
        self.manifest = {key: fixture.plan[key] for key in ('config', 'baselines', 'analysis_spec')}
        self.manifest.update(plan_sha256=spec['plan_sha256'], code_sha256=protocol.digest(fixture.codes['notebook']))
        if legacy:
            # Recreate the historical archive schema with fixture-only approvals.
            files = {}
            for category, sources in (('code', fixture.codes), ('evidence', fixture.evidence)):
                for name, path in sources.items():
                    relative = f'{category}/{name}'
                    target = self.archive / 'config/frozen_inputs' / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, target)
                    files[relative] = protocol.digest(target)
            protocol.write_new(self.archive / 'config/frozen_config.json', dict(spec, files=files,
                status='frozen_pending_execution'))
            review = self.archive / 'audit/review_snapshot.json'
            review.parent.mkdir()
            shutil.copyfile(fixture.evidence['approvals'], review)
        else:
            evidence = {name: path for name, path in fixture.evidence.items() if name != 'approvals'}
            frozen = fixture.root / 'frozen'
            protocol.freeze(fixture.plan, evidence, fixture.codes, frozen)
            shutil.copyfile(frozen / 'frozen_config.json', self.archive / 'config/frozen_config.json')
            for category in ('code', 'evidence'):
                shutil.copytree(frozen / category, self.archive / 'config/frozen_inputs' / category)
            self.manifest['review_policy'] = 'post_run'
            validation = protocol.validate_plan(fixture.plan, evidence, fixture.codes)
            protocol.write_new(self.archive / 'audit/technical_validation.json',
                dict(validation, plan_sha256=spec['plan_sha256'], review_policy='post_run'))
        self.manifest['files'] = {path.relative_to(self.archive).as_posix(): query.digest(path)
            for path in self.archive.rglob('*') if path.is_file()}

    def bound(self,name):
        query.require(name in self.manifest['files'], 'not bound')
        return self.archive / name

    def edit_bound_json(self, name, change):
        path = self.bound(name)
        data = query.read_json(path)
        change(data)
        path.write_text(json.dumps(data), encoding='utf-8')
        self.manifest['files'][name] = query.digest(path)

    def test_formal_binding_portable_and_read_only(self):
        before={p:query.digest(p) for p in self.archive.rglob('*') if p.is_file()}
        plan,development=raw.formal_binding(self.archive,self.manifest,self.bound)
        self.assertEqual(plan,self.fixture.plan);self.assertEqual(len(development),2400)
        self.assertFalse((self.archive / 'config/frozen_inputs/evidence/approvals').exists())
        self.assertEqual(before,{p:query.digest(p) for p in self.archive.rglob('*') if p.is_file()})
        self.assertFalse((self.fixture.root/'formal_runs.json').exists())

    def test_changed_frozen_input_rejected(self):
        (self.archive/'config/frozen_inputs/code/notebook').write_text('tampered')
        with self.assertRaisesRegex(ValueError,'Frozen input'):raw.formal_binding(self.archive,self.manifest,self.bound)

    def test_post_run_requires_bound_technical_snapshot(self):
        self.manifest['files'].pop('audit/technical_validation.json')
        with self.assertRaisesRegex(ValueError, 'not bound'):
            raw.formal_binding(self.archive, self.manifest, self.bound)

    def test_post_run_rejects_extra_approval_evidence(self):
        approvals = self.archive / 'config/frozen_inputs/evidence/approvals'
        shutil.copyfile(self.fixture.evidence['approvals'], approvals)
        approval_hash = query.digest(approvals)
        self.manifest['files']['config/frozen_inputs/evidence/approvals'] = approval_hash
        self.edit_bound_json('config/frozen_config.json',
            lambda data: data['files'].update({'evidence/approvals': approval_hash}))
        with self.assertRaisesRegex(ValueError, 'exactly the execution evidence'):
            raw.formal_binding(self.archive, self.manifest, self.bound)

    def test_post_run_rejects_rehashed_technical_snapshot(self):
        self.edit_bound_json('audit/technical_validation.json', lambda data: data.update(formal_generated=0))
        with self.assertRaisesRegex(ValueError, 'Technical validation snapshot differs'):
            raw.formal_binding(self.archive, self.manifest, self.bound)

    def test_post_run_rejects_rehashed_failed_evidence(self):
        evidence = 'config/frozen_inputs/evidence/truth_checks'
        self.edit_bound_json(evidence, lambda data: data.update(status='failed'))
        self.edit_bound_json('config/frozen_config.json',
            lambda data: data['files'].update({'evidence/truth_checks': self.manifest['files'][evidence]}))
        with self.assertRaisesRegex(ValueError, 'Failed/unbound evidence'):
            raw.formal_binding(self.archive, self.manifest, self.bound)

    def test_legacy_archive_requires_bound_approval_and_matching_review(self):
        self.build_archive(legacy=True)
        plan, development = raw.formal_binding(self.archive, self.manifest, self.bound)
        self.assertEqual(plan, self.fixture.plan)
        self.assertEqual(len(development), 2400)
        self.edit_bound_json('audit/review_snapshot.json', lambda data: data.update(m3_statistics_reviewed=False))
        with self.assertRaisesRegex(ValueError, 'Review snapshot differs'):
            raw.formal_binding(self.archive, self.manifest, self.bound)
        self.manifest['files'].pop('config/frozen_inputs/evidence/approvals')
        with self.assertRaisesRegex(ValueError, 'not bound'):
            raw.formal_binding(self.archive, self.manifest, self.bound)

    def test_review_policy_must_match_frozen_inputs(self):
        self.manifest.pop('review_policy')
        with self.assertRaisesRegex(ValueError, 'Formal review policy differs'):
            raw.formal_binding(self.archive, self.manifest, self.bound)

    def test_review_and_analysis_binding_cannot_be_relabeled(self):
        self.manifest['analysis_spec']=dict(self.manifest['analysis_spec'],version='wrong')
        with self.assertRaisesRegex(ValueError,'metadata differs'):raw.formal_binding(self.archive,self.manifest,self.bound)


class ExtensionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results=base.load_verified_run(PUBLISHED);cls.results['extensions']=extensions.load_extensions(cls.results)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.source=Path(self.temp.name)/'published';shutil.copytree(PUBLISHED,self.source)
    def edit(self,name,change):
        path=self.source/name
        if name.endswith('.csv'):change(pd.read_csv(path)).to_csv(path,index=False)
        else:
            data=query.read_json(path);change(data);path.write_text(json.dumps(data))
        manifest=self.source/'artifact_manifest.json';m=query.read_json(manifest);m['files'][name]=query.digest(path);manifest.write_text(json.dumps(m))
    def load(self):
        result=base.load_verified_run(self.source);return extensions.load_extensions(result)
    def test_all_figures_and_direction_transform(self):
        tables=extensions.figure_tables(self.results)
        self.assertEqual(len(tables),7);self.assertEqual(len(tables['E5_effects']),32)
        old=self.results['extensions']['stages']['E5']['variant_effects'].query("variant == 'without_resolve_pronouns' and method == 'LaplaceCTS' and scenario == 'stable' and metric == 'utility'").iloc[0]
        new=tables['E5_effects'].query("variant == 'without_resolve_pronouns' and method == 'LaplaceCTS' and scenario == 'stable'").iloc[0]
        np.testing.assert_allclose([new.effect,new.low,new.high],[-old.effect,-old.high,-old.low])
        self.assertTrue((tables['E5_randomness'].groupby(['scenario','variant','method']).size()==3).all())
    def test_rehashed_wrong_paired_mean(self):
        def change(f):f.loc[(f.stage=='E6')&(f.method=='LaplaceCTS'),'effect']+=.001;return f
        self.edit('variant_effects.csv',change)
        with self.assertRaises(ValueError):self.load()
    def test_rehashed_wrong_pairing_and_direction(self):
        def change(f):f.loc[f.stage=='E7','pairing']='same_dialogue';return f
        self.edit('variant_effects.csv',change)
        with self.assertRaisesRegex(ValueError,'pairing semantics'):self.load()
    def test_rehashed_wrong_algorithm_seed_count(self):
        def change(f):f.loc[(f.stage=='E5')&(f.variant=='algorithm_seeds_5'),'algorithm_seed_count']=2;return f
        self.edit('method_metrics.csv',change)
        with self.assertRaisesRegex(ValueError,'algorithm seed counts'):self.load()
    def test_changed_plan_or_missing_variant(self):
        self.edit('plans/E6.json',lambda p:p['variants'][1]['config'].update(prior_precision=.2))
        with self.assertRaisesRegex(ValueError,'variant design'):self.load()
    def test_alias_negative_results_not_dropped(self):
        self.edit('E5_alias_variant_effects.csv',lambda f:f[f.effect>=0])
        with self.assertRaisesRegex(ValueError,'alias groups'):self.load()
    def test_refit_count_and_plot_coordinates(self):
        figs,tables=extensions.build_figures(self.results)
        try:
            f=tables['E6_effects'].query("scenario == 'stable'").set_index('variant').loc[extensions.VARIANTS['E6']]
            np.testing.assert_allclose(figs['E6_effects'].axes[0].collections[1].get_offsets()[:,0],f.effect)
            fits=tables['E6_refits'];self.assertTrue(fits[fits.variant=='refit_1'].refit_count.eq(300).all())
            self.assertEqual(len(figs['E7_relative'].axes[0].images),1)
        finally:
            for fig in figs.values():plt.close(fig)
    def test_published_export_report_dependencies(self):
        result=pipeline.load_verified_run(self.source)
        figures,tables=pipeline.build_figures(result,result['config'])
        try:
            with patch.object(pipeline,'ROOT',Path(self.temp.name)):
                dest=pipeline.export_visual_evidence(figures,tables,self.source,'published_dependencies')
            subprocess.run([sys.executable, 'm5_pipeline.py', '--help'], cwd=dest/'config/code',
                           check=True, capture_output=True, text=True)
            support=dest/'tables/E3_post_pre_support.csv'
            pd.testing.assert_frame_equal(pd.read_csv(support),result['post_pre'],
                check_dtype=False,check_exact=False,atol=1e-12,rtol=0)
            manifest=query.read_json(dest/'reports/figure_manifest.json')
            self.assertEqual(manifest['files']['tables/E3_post_pre_support.csv'],query.digest(support))
            for report in (dest/'reports').glob('*.md'):
                for link in re.findall(r'\]\(([^)]+)\)',report.read_text(encoding='utf-8')):
                    if not link.startswith(('https:','http:','#')):
                        self.assertTrue((report.parent/link).is_file(),f'{report.name}: {link}')
        finally:
            for figure in figures.values():plt.close(figure)

    def test_unified_configuration_mismatch(self):
        bad=dict(self.results['config'],T=12)
        with self.assertRaisesRegex(ValueError,'configuration'):pipeline.build_figures(self.results,bad)


class ImportTests(unittest.TestCase):
    def test_package_import_in_fresh_process(self):
        subprocess.run([sys.executable, '-c', 'from scripts import m5_pipeline; assert callable(m5_pipeline.load_verified_run)'],
            cwd=pipeline.ROOT, check=True, capture_output=True, text=True)


if __name__=='__main__':unittest.main(verbosity=2)
