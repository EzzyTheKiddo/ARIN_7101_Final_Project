"""Prepare and check E1 execution inputs without generating formal dialogues."""
import argparse
import json
import shutil
from pathlib import Path

import pandas as pd

from m4_protocol import (analysis_specification, canonical_hash, digest, write_new,
                         validate_evidence, validate_plan)
from m4_seed_inventory import collect_seed_inventory
from run_m4_formal import code_paths, build_analysis_artifacts
from test_member_handoff import ROOT, load

EVIDENCE_NAMES = ['audit_review', 'truth_checks', 'strategy_checks', 'method_checks',
                  'development_outcomes', 'development_provenance']
EXECUTION_BINDING = 'execution_binding.json'


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def put_json(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def evidence_paths(package):
    return {key: (package / relative).resolve()
            for key, relative in read_json(package / 'evidence.json').items()
            if key != 'approvals'}


def _execution_bindings(plan, evidence, sources):
    return dict(plan_sha256=canonical_hash(plan),
                code_sha256={key: digest(path) for key, path in sources.items()},
                evidence_sha256={key: digest(path) for key, path in evidence.items()})


def execution_bindings(package):
    return _execution_bindings(read_json(package / 'plan.json'), evidence_paths(package), code_paths())


def write_manifest(package):
    files = {p.relative_to(package).as_posix(): digest(p) for p in sorted(package.rglob('*'))
             if p.is_file() and p.name != 'package_manifest.json'}
    put_json(package / 'package_manifest.json', dict(status='prepared',
        formal_generated=False, files=files))


def _validate_inputs(plan, evidence, sources):
    validate_plan(plan, evidence, sources)
    registry = read_json(ROOT / 'team_workspace/formal_runs.json')
    used = {seed for event in registry for seed in event.get('evaluation_seeds', [])}
    candidates = {seed for group in plan['evaluation_seeds'].values() for seed in group}
    if used & candidates:
        raise ValueError('Candidate seeds now appear in formal attempt registry')


def _record_readiness(package, plan, binding_file, technical_errors):
    ready = not technical_errors
    result = dict(status='ready_for_execution' if ready else 'preflight_failed',
        technical_checks_passed=ready, technical_errors=technical_errors,
        ready_for_execution=ready, formal_generated=False,
        execution_binding_file=binding_file.name,
        evaluation_seeds=plan['evaluation_seeds'], expected_counts=plan['expected_counts'])
    put_json(package / 'readiness.json', result)
    write_manifest(package)
    return result


def preflight(package):
    plan, evidence = read_json(package / 'plan.json'), evidence_paths(package)
    sources = code_paths()
    binding_file = package / EXECUTION_BINDING
    if not binding_file.exists() and (package / 'approval_request.json').exists():
        binding_file = package / 'approval_request.json'
    technical_errors = []
    try:
        _validate_inputs(plan, evidence, sources)
        binding = _execution_bindings(plan, evidence, sources)
        snapshots = read_json(package / 'code_snapshot_hashes.json')
        for name, expected in binding['code_sha256'].items():
            if expected != snapshots[name] or digest(package / 'code' / name) != expected:
                raise ValueError('Prepared code snapshot differs: ' + name)
        if binding != read_json(binding_file):
            raise ValueError('Execution binding is stale; refresh after evidence/plan edits')
    except Exception as exc:
        technical_errors.append(str(exc))
    return _record_readiness(package, plan, binding_file, technical_errors)


def refresh(package):
    """Bind technically valid inputs to the exact current execution sources."""
    plan, evidence = read_json(package / 'plan.json'), evidence_paths(package)
    sources = code_paths()
    _validate_inputs(plan, evidence, sources)
    bindings = _execution_bindings(plan, evidence, sources)
    code_snapshot = package / 'code'
    code_snapshot.mkdir(exist_ok=True)
    for name, path in sources.items():
        shutil.copyfile(path, code_snapshot / name)
    put_json(package / 'code_snapshot_hashes.json', bindings['code_sha256'])
    put_json(package / EXECUTION_BINDING, bindings)
    (package / 'HUMAN_CONFIRMATION.md').write_text(human_instructions(package, plan), encoding='utf-8')
    return preflight(package)


def verify_source(source):
    manifest = read_json(source / 'manifest.json')
    for name, expected in manifest['files'].items():
        path = (source / name).resolve()
        if not path.is_relative_to(source) or digest(path) != expected:
            raise ValueError('Source evidence hash mismatch: ' + name)
    required = {'notebook_snapshot.ipynb', 'development_outcomes.csv', 'plan_draft.json',
                'audit_review.csv', 'M1_review.md', 'development_provenance.json',
                'truth_checks.json', 'strategy_checks.json', 'method_checks.json'}
    if not required.issubset(manifest['files']):
        raise ValueError('Source manifest does not bind required evidence')
    def source_cells(path):
        return {c['id']: ''.join(c['source']) for c in read_json(path)['cells']
                if c['cell_type'] == 'code' and (c.get('id') == 'shared-protocol-draft'
                    or c.get('id', '').startswith(('m1-', 'm2-', 'm3-')))}
    before, after = source_cells(source / 'notebook_snapshot.ipynb'), source_cells(code_paths()['notebook'])
    if before != after:
        raise ValueError('M1-M3/shared source changed; regenerate upstream evidence instead of rebinding')
    return sorted(after)


def human_instructions(package, plan):
    review = pd.read_csv(evidence_paths(package)['audit_review'], keep_default_na=False)
    rows = '\n'.join(f"| {row.seed}/{row.t} | {row.m1_reviewer} | {row.m2_reviewer} | {row.verdict} |"
                     for row in review.itertuples())
    path = package.relative_to(ROOT) if package.is_relative_to(ROOT) else package
    package_path = path.as_posix()
    cfg = plan['config']
    counts = plan['expected_counts']
    threshold = plan['analysis_spec']['primary']['practical_utility_threshold']
    seed_summary = '，'.join(
        f'{scenario} {min(seeds)}–{max(seeds)}（{len(seeds)} 条）'
        for scenario, seeds in plan['evaluation_seeds'].items())
    references = '，'.join(f'{scenario} {method}' for scenario, method in plan['baselines'].items())
    return f'''# E1 正式实验执行说明

本包记录本次正式计算的输入。readiness.json 保存预检结果，execution_binding.json 保存计划、执行源码和证据文件哈希。种子清单及正式登记用于检查候选碰撞。

## 计划

- 共 {counts['dialogues']} 条对话，每条 {cfg['T']} 题。候选种子为 {seed_summary}。
- 开发集选定的固定参照为 {references}。
- 独立单位为对话。先在每条轨迹内平均题目，再对同一对话内的算法种子等权平均。
- 两场景的 CTS 相对固定臂是效用主比较。报告 95% 和 97.5% 配对区间，探索性比较报告 95% 区间。实际意义阈值为 {threshold}。
- 计划输出 {counts['questions']:,} 题、{counts['outcomes']:,} 行四臂评价、{counts['replay']:,} 行回放和 {counts['episode_metrics']:,} 行对话指标。保留负向、不确定和失败结果。

## 十题联合审查记录

| seed/t | M1 | M2 | 判定 |
|---|---|---|---|
{rows}

## 执行与核验

先运行预检，确认结果为 ready_for_execution。输入有明确更新时，可使用 refresh 重新记录已验证的输入哈希。

~~~powershell
python scripts/prepare_m4_formal.py preflight --package "{package_path}"
python scripts/run_m4_formal.py run --plan "{package_path}/plan.json" --evidence "{package_path}/evidence.json" --run-id m4_e1_formal
python scripts/run_m4_formal.py verify --run outputs/formal/m4_e1_formal
~~~

所用运行 ID 和正式对话种子须未出现在既有尝试中。运行前登记 started，通过计算和归档后登记 computed_pending_review。随后使用只读核验命令核对归档与登记，供 M3/M5 复核。
'''


def prepare(package, source):
    checked_cells = verify_source(source)
    inventory = collect_seed_inventory(ROOT)
    if inventory['collisions'] or inventory.get('scan_errors'):
        raise ValueError('Resolve candidate collisions or inventory scan errors first')
    historical_review = pd.read_csv(source / 'audit_review.csv')
    joint_review_path = ROOT / 'team_workspace/m2_handoff/audit_review.csv'
    joint_review = pd.read_csv(joint_review_path)
    if set(zip(historical_review.seed, historical_review.t)) != set(zip(joint_review.seed, joint_review.t)):
        raise ValueError('Current joint review does not cover the historical audit questions')
    package.mkdir(parents=True, exist_ok=False)
    registry_before = digest(ROOT / 'team_workspace/formal_runs.json')
    try:
        for folder in ['source_evidence', 'validation_tables', 'technical_sources']:
            (package / folder).mkdir()
        for name in ['manifest.json', 'notebook_snapshot.ipynb', 'development_provenance.json',
                     'truth_checks.json', 'strategy_checks.json', 'method_checks.json', 'audit_review.csv']:
            shutil.copyfile(source / name, package / 'source_evidence' / name)
        for name in ['development_outcomes.csv', 'M1_review.md']:
            shutil.copyfile(source / name, package / name)
        shutil.copyfile(joint_review_path, package / 'audit_review.csv')
        shutil.copyfile(ROOT / 'team_workspace/m2_handoff/audit_examples.json', package / 'audit_examples.json')
        notebook = code_paths()['notebook']
        ns = load(notebook, 'm2')
        ns.update(load(notebook, 'm3'))
        cfg = dict(ns['PROTOCOL_DRAFT'])
        original_cfg = read_json(source / 'plan_draft.json')['config']
        if cfg != original_cfg:
            raise ValueError('Original/current protocol differs before formal metadata is assigned')
        cfg['formal_seed'] = inventory['candidate_seeds']['stable'][0]
        nb = read_json(notebook)
        ns['display'] = lambda *args: None
        for cell in nb['cells']:
            if cell.get('id') in ['m2-checks-workspace', 'm2-isolation-and-version-checks', 'm4-experiment-skeleton']:
                exec(''.join(cell['source']), ns)
        outcomes = pd.read_csv(package / 'development_outcomes.csv')
        episodes = [ns['generate_episode'](int(seed), scenario, cfg)
                    for scenario, seed in outcomes[['scenario', 'seed']].drop_duplicates().itertuples(index=False)]
        truth = [ns['audit_truth'](episode) for episode in episodes]
        if not all(check['passed'] for check in truth):
            raise ValueError('Development truth audit failed')
        ns['m2_validate_development_outcomes'](episodes, outcomes, cfg)
        examples = ns['m2_build_audit_examples'](episodes, outcomes, cfg, ns['M2_DEVELOPMENT_AUDIT_KEYS'])
        if examples != read_json(package / 'audit_examples.json')['questions']:
            raise ValueError('Rebuilt forty audit arms differ from original evidence')
        print('Six existing development dialogues and forty audit arms revalidated.', flush=True)
        method, method_replay = ns['run_m3_method_checks'](outcomes[outcomes.seed == 130100].copy(), cfg)
        method['source'] = dict(seed=130100, scenario='abrupt', rows=1200)
        method_replay.to_csv(package / 'validation_tables/method_check_replay.csv', index=False)
        binding = dict(config_sha256=canonical_hash(cfg), notebook_sha256=digest(notebook),
                       development_sha256=digest(package / 'development_outcomes.csv'))
        provenance = dict(binding, mode='revalidated_existing_development',
            original_manifest_sha256=digest(source / 'manifest.json'),
            original_notebook_sha256=digest(source / 'notebook_snapshot.ipynb'),
            original_config_sha256=canonical_hash(original_cfg),
            compatible_code_cells=checked_cells,
            metadata_only_config_change=dict(formal_seed=dict(before=None, after=cfg['formal_seed'])),
            reused='Full four-arm outcomes and construction_ms; no full TF-IDF recomputation',
            rerun='Six existing development truth audits, M2 fixtures/full-table validation/40-arm reconstruction, M3 checks')
        write_new(package / 'development_provenance.json', provenance)
        strategy = dict(fixture_checks=ns['M2_CHECKS'], development_checks=dict.fromkeys([
            'unique_keys_four_arms_and_matching_metadata', 'cost_count_and_utility_consistency',
            'm1_independent_truth_audit', 'audit_coverage_and_reconstruction_match_outcomes'], 'pass'),
            row_counts=dict(outcomes=len(outcomes)))
        for name, payload in [('truth_checks', truth), ('strategy_checks', strategy), ('method_checks', method)]:
            write_new(package / (name + '.json'), dict(binding, status='passed', payload=payload))
        plan = dict(config=cfg, baselines=ns['choose_fixed_baselines'](outcomes),
            evaluation_seeds=inventory['candidate_seeds'], used_seeds=inventory['known_used_seeds'],
            seed_inventory=inventory, analysis_spec=analysis_specification(),
            expected_counts=dict(dialogues=60, questions=18000, outcomes=72000, replay=252000, episode_metrics=420),
            seed_status='planned_candidates_not_generated',
            formal_seed_semantics='legacy stable base; evaluation_seeds lists are authoritative')
        write_new(package / 'plan.json', plan)
        write_new(package / 'seed_inventory.json', inventory)
        evidence = {name: name + ('.csv' if name in ['audit_review', 'development_outcomes'] else '.json')
                    for name in EVIDENCE_NAMES}
        write_new(package / 'evidence.json', evidence)
        validate_evidence(plan, evidence_paths(package), code_paths())
        # Exercise the real formal analysis builder on already-viewed demo tables.
        demo = ROOT / 'outputs/demo/m4_e1_demo_20261126'
        demo_manifest = read_json(demo / 'manifest.json')
        for name, expected in demo_manifest['files'].items():
            if digest(demo / name) != expected:
                raise ValueError('Demo validation source hash mismatch')
        demo_out = pd.read_csv(demo / 'tables/evaluation_outcomes.csv')
        demo_replay = pd.read_csv(demo / 'tables/replay.csv')
        expected_demo = {sc: sorted(map(int, demo_out.loc[demo_out.scenario == sc, 'seed'].unique()))
                         for sc in ['stable', 'abrupt']}
        artifacts = build_analysis_artifacts(ns, demo_out, demo_replay, plan['baselines'], cfg, expected_demo)
        for name, frame in artifacts.items():
            if isinstance(frame, pd.DataFrame) and name not in ['tables/evaluation_outcomes.csv', 'tables/replay.csv']:
                frame.to_csv(package / 'validation_tables' / Path(name).name, index=False)
        for name in ['primary_effects', 'secondary_effects']:
            pd.testing.assert_frame_equal(artifacts['tables/' + name + '.csv'],
                pd.read_csv(demo / 'tables' / (name + '.csv')), check_exact=False, rtol=0, atol=1e-12)
        write_new(package / 'technical_checks.json', dict(status='passed', formal_generated=False,
            development_rows=len(outcomes), truth_questions=sum(x['question_count'] for x in truth),
            fixture_count=len(ns['M2_CHECKS']), rebuilt_audit_arms=40, method_replay_rows=len(method_replay),
            formal_analysis_test_source=str(demo), formal_analysis_demo_dialogues=12,
            old_primary_secondary_reproduced=True, code_compatibility_cells=len(checked_cells),
            original_source_manifest_sha256=digest(source / 'manifest.json'),
            original_audit_review_sha256=digest(source / 'audit_review.csv'),
            joint_audit_review_sha256=digest(package / 'audit_review.csv')))
        for name in ['prepare_m4_formal.py', 'm4_seed_inventory.py']:
            shutil.copyfile(ROOT / 'scripts' / name, package / 'technical_sources' / name)
        result = refresh(package)
        if digest(ROOT / 'team_workspace/formal_runs.json') != registry_before:
            raise ValueError('Formal registry changed during preparation')
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print('Execution package:', package)
    except BaseException as exc:
        put_json(package / 'preparation_failure.json', dict(type=type(exc).__name__, message=str(exc)))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    create = sub.add_parser('prepare')
    create.add_argument('--destination', type=Path, default=ROOT / 'deliverables/m4_formal_preparation_20261126')
    create.add_argument('--source-evidence', type=Path, default=ROOT / 'outputs/development/m4_evidence_20261126_v2')
    for name in ['preflight', 'refresh']:
        sub.add_parser(name).add_argument('--package', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare(args.destination.resolve(), args.source_evidence.resolve())
    else:
        package = args.package.resolve()
        result = preflight(package) if args.command == 'preflight' else refresh(package)
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
