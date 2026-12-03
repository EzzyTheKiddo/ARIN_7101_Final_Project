"""Execution input checks in isolated synthetic workspace fixtures.

No formal generator, real review material, or real attempt registry is used.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import prepare_m4_formal as preparer
import test_m4_protocol as protocol_fixture
from m4_protocol import digest
from test_member_handoff import ROOT


class PreparationTests(unittest.TestCase):
    def setUp(self):
        # Keep synthetic data on the ordinary workspace volume. Some managed
        # Windows temporary mounts cannot support atomic registry replacements.
        temporary_root = ROOT / 'outputs/test_tmp'
        temporary_root.mkdir(parents=True, exist_ok=True)
        original_temporary_directory = tempfile.TemporaryDirectory
        self.fixture = protocol_fixture.ProtocolTests()
        self.addCleanup(self.fixture.doCleanups)
        with patch.object(protocol_fixture.tempfile, 'TemporaryDirectory',
                          side_effect=lambda: original_temporary_directory(
                              dir=temporary_root, prefix='m4_preparation_fixture_')):
            self.fixture.setUp()
        self.root = self.fixture.root
        self.package = self.root / 'package'
        self.package.mkdir()
        self.plan = self.fixture.plan
        self.plan['expected_counts'] = dict(dialogues=60, questions=18000,
            outcomes=72000, replay=252000, episode_metrics=420)
        self.put('plan.json', self.plan)
        self.evidence = {name: path.name for name, path in self.fixture.evidence.items()
                         if name in preparer.EVIDENCE_NAMES}
        for name, filename in self.evidence.items():
            shutil.copyfile(self.fixture.evidence[name], self.package / filename)
        self.put('evidence.json', self.evidence)
        (self.package / 'code').mkdir()
        for name, source in self.fixture.codes.items():
            shutil.copyfile(source, self.package / 'code' / name)
        self.put('code_snapshot_hashes.json',
                 {name: digest(path) for name, path in self.fixture.codes.items()})
        (self.root / 'team_workspace').mkdir()
        self.registry = self.root / 'team_workspace/formal_runs.json'
        self.registry.write_text('[]\n', encoding='utf-8')
        code_patch = patch.object(preparer, 'code_paths', return_value=self.fixture.codes)
        root_patch = patch.object(preparer, 'ROOT', self.root)
        code_patch.start()
        root_patch.start()
        self.addCleanup(code_patch.stop)
        self.addCleanup(root_patch.stop)
        self.put(preparer.EXECUTION_BINDING, preparer.execution_bindings(self.package))

    def put(self, name, data):
        (self.package / name).write_text(json.dumps(data), encoding='utf-8')

    def get(self, name):
        return json.loads((self.package / name).read_text(encoding='utf-8'))

    def test_refresh_binds_inputs_without_human_files(self):
        result = preparer.refresh(self.package)
        binding = self.get(preparer.EXECUTION_BINDING)
        self.assertEqual(binding, preparer.execution_bindings(self.package))
        self.assertEqual(set(binding['evidence_sha256']), set(preparer.EVIDENCE_NAMES))
        for name in ['approvals.json', 'approvals.template.json', 'seed_disclosure.template.json']:
            self.assertFalse((self.package / name).exists())
        self.assertTrue(result['ready_for_execution'])
        self.assertFalse(result['formal_generated'])
        self.assertEqual(json.loads(self.registry.read_text()), [])
        instructions = (self.package / 'HUMAN_CONFIRMATION.md').read_text(encoding='utf-8')
        self.assertIn('run --plan ', instructions)
        self.assertIn('verify --run ', instructions)
        self.assertIn(preparer.EXECUTION_BINDING, self.get('package_manifest.json')['files'])

    def test_legacy_binding_with_optional_approvals_mapping(self):
        binding_path = self.package / preparer.EXECUTION_BINDING
        legacy_path = self.package / 'approval_request.json'
        binding_path.rename(legacy_path)
        original_binding = legacy_path.read_bytes()
        self.put('evidence.json', dict(self.evidence, approvals='approvals.json'))
        result = preparer.preflight(self.package)
        self.assertTrue(result['ready_for_execution'])
        self.assertEqual(result['execution_binding_file'], legacy_path.name)

        approval_path = self.package / 'approvals.json'
        approval_path.write_bytes(b'stale archived text')
        self.assertTrue(preparer.refresh(self.package)['ready_for_execution'])
        self.assertEqual(approval_path.read_bytes(), b'stale archived text')
        self.assertEqual(legacy_path.read_bytes(), original_binding)
        self.put(preparer.EXECUTION_BINDING, dict(plan_sha256='wrong'))
        result = preparer.preflight(self.package)
        self.assertFalse(result['ready_for_execution'])
        self.assertIn('Execution binding is stale', result['technical_errors'][0])

    def test_preflight_accepts_complete_machine_inputs(self):
        result = preparer.preflight(self.package)
        self.assertTrue(result['technical_checks_passed'])
        self.assertEqual(result['technical_errors'], [])
        self.assertEqual(result['status'], 'ready_for_execution')
        self.assertTrue(result['ready_for_execution'])
        self.assertFalse(result['formal_generated'])

    def test_plan_change_requires_refresh_and_retains_known_seeds(self):
        before = self.get(preparer.EXECUTION_BINDING)['plan_sha256']
        self.plan['used_seeds'] = [700001, 700002]
        self.put('plan.json', self.plan)
        result = preparer.preflight(self.package)
        self.assertFalse(result['ready_for_execution'])
        self.assertIn('Execution binding is stale', result['technical_errors'][0])
        result = preparer.refresh(self.package)
        self.assertEqual(self.get('plan.json')['used_seeds'], [700001, 700002])
        self.assertNotEqual(self.get(preparer.EXECUTION_BINDING)['plan_sha256'], before)
        self.assertTrue(result['ready_for_execution'])

    def test_known_candidate_collision_blocks_refresh(self):
        candidate = self.plan['evaluation_seeds']['stable'][0]
        self.plan['used_seeds'] = [candidate]
        self.put('plan.json', self.plan)
        before = (self.package / preparer.EXECUTION_BINDING).read_bytes()
        with self.assertRaisesRegex(ValueError, 'overlap'):
            preparer.refresh(self.package)
        self.assertEqual((self.package / preparer.EXECUTION_BINDING).read_bytes(), before)

    def test_pending_joint_audit_is_a_technical_failure(self):
        review_path = self.package / self.evidence['audit_review']
        review = pd.read_csv(review_path)
        review.loc[0, 'verdict'] = 'pending'
        review.to_csv(review_path, index=False)
        self.put(preparer.EXECUTION_BINDING, preparer.execution_bindings(self.package))
        result = preparer.preflight(self.package)
        self.assertFalse(result['ready_for_execution'])
        self.assertIn('audit', result['technical_errors'][0].lower())

    def test_refresh_updates_execution_source_snapshots(self):
        source = self.fixture.codes['analysis']
        source.write_text('revised execution analysis', encoding='utf-8')
        result = preparer.preflight(self.package)
        self.assertFalse(result['ready_for_execution'])
        self.assertIn('Prepared code snapshot differs', result['technical_errors'][0])
        self.assertTrue(preparer.refresh(self.package)['ready_for_execution'])
        self.assertEqual(digest(self.package / 'code/analysis'), digest(source))

    def test_preflight_detects_new_registered_seed_collision(self):
        candidate = self.plan['evaluation_seeds']['abrupt'][0]
        self.registry.write_text(json.dumps([
            dict(run_id='SYNTHETIC_ATTEMPT', status='started', evaluation_seeds=[candidate])]),
            encoding='utf-8')
        result = preparer.preflight(self.package)
        self.assertFalse(result['technical_checks_passed'])
        self.assertIn('formal attempt registry', result['technical_errors'][0])
        self.assertFalse(result['ready_for_execution'])


if __name__ == '__main__':
    unittest.main()
