"""Run a registered E1 attempt from technical evidence and verify its archive."""
import argparse
import gzip
import json
import platform
import sys
from pathlib import Path
from importlib.metadata import version
from m4_protocol import freeze, verify_frozen, register_event, digest, record_failure
from m4_analysis import METRICS, paired_comparisons, validate_outcomes, validate_replay
from test_member_handoff import ROOT, load
sys.path.insert(0, str(ROOT))


def code_paths():
    return dict(notebook=ROOT/'ARIN7101_Context_Bandit_Release_Notebook.ipynb',
                runner=Path(__file__), protocol=ROOT/'scripts/m4_protocol.py',
                loader=ROOT/'scripts/test_member_handoff.py',
                analysis=ROOT/'scripts/m4_analysis.py')


def _markdown_table(frame):
    def cell(value):
        return f'{value:.6f}' if isinstance(value, float) else str(value)
    lines = ['| ' + ' | '.join(frame.columns) + ' |',
             '| ' + ' | '.join('---' for _ in frame.columns) + ' |']
    lines.extend('| ' + ' | '.join(cell(value) for value in row) + ' |'
                 for row in frame.itertuples(index=False, name=None))
    return '\n'.join(lines)


def build_analysis_artifacts(ns, outcomes, replay, baselines, cfg, expected_seeds):
    """Build E1 tables without generating data or writing files.

    expected_seeds comes from the frozen plan in a formal run. Neither missing
    dialogues nor globally missing methods/seeds may be inferred away from data.
    The original notebook function retains its primary-bootstrap RNG sequence.
    """
    validate_outcomes(outcomes, cfg, expected_seeds)
    validate_replay(replay, outcomes, cfg)
    metrics = ns['aggregate_dialogues'](replay)
    primary, secondary = ns['paired_effects'](metrics, baselines, cfg)
    differences, direct = paired_comparisons(metrics, baselines, cfg)
    summary = metrics.groupby(['scenario', 'method'])[METRICS].mean().reset_index()
    decomposition = differences.groupby(['scenario', 'comparison', 'reference'])[
        ['delta_' + metric for metric in METRICS]].mean().reset_index()
    direct_utility = direct[direct.metric == 'utility'][
        ['scenario', 'reference', 'n', 'effect', 'low', 'high']]
    sample_counts = ', '.join(f'{scenario}: n={len(seeds)}'
                              for scenario, seeds in expected_seeds.items())
    report = '\n\n'.join([
        '# M4 E1 computation handoff',
        'Status: computed_pending_review. M3 statistical review and M5 independent archive review remain pending.',
        'This report must be interpreted using the enclosing run manifest mode and frozen plan; the table builder itself does not establish formal provenance.',
        f'Independent units are dialogues ({sample_counts}); each dialogue has {cfg["T"]} questions. Algorithm seeds are averaged within each dialogue.',
        'Fixed references were selected on development data only: ' + json.dumps(baselines, sort_keys=True),
        '## Seven-method means', _markdown_table(summary),
        '## Prespecified primary utility comparisons', _markdown_table(primary),
        'The primary family contains exactly two CTS-minus-fixed-arm comparisons, one per scenario. low/high are 95% percentile paired-bootstrap intervals; family_low/family_high are 97.5% intervals for this two-comparison family. Finite-sample bootstrap coverage is approximate.',
        '## Existing exploratory TS-minus-fixed-arm comparisons', _markdown_table(secondary),
        '## Additional direct utility comparisons', _markdown_table(direct_utility),
        'CTS-minus-TS and CTS-minus-RuleRouter intervals are exploratory 95% intervals, without familywise adjustment. The five-metric intervals are saved in direct_comparisons.csv. They do not enlarge or replace the prespecified primary family.',
        '## Accuracy and cost decomposition', _markdown_table(decomposition),
        f'Delta utility = delta accuracy - {cfg["lambda"]} * delta cost / {cfg["cost_reference"]}. Metrics share the same paired dialogue resampling indices within a scenario; interval endpoints themselves are not additive. Input cost is a text-length proxy, not measured API cost or latency.',
        'All computed effects, including negative and uncertain results, are retained. An interval spanning zero does not establish equivalence. No practical-superiority threshold is inferred from point estimates alone.',
    ]) + '\n'
    return {
        'tables/evaluation_outcomes.csv': outcomes,
        'tables/replay.csv': replay,
        'tables/episode_metrics.csv': metrics,
        'tables/primary_effects.csv': primary,
        'tables/secondary_effects.csv': secondary,
        'tables/method_summary.csv': summary,
        'tables/paired_dialogue_differences.csv': differences,
        'tables/direct_comparisons.csv': direct,
        'tables/effect_decomposition.csv': decomposition,
        'reports/M4_handoff.md': report,
    }


def freeze_inputs(plan_path, evidence_path, destination):
    evidence_path = evidence_path.resolve()
    evidence = {name: evidence_path.parent / path for name, path in
                json.loads(evidence_path.read_text(encoding='utf-8')).items()}
    plan = json.loads(plan_path.read_text(encoding='utf-8'))
    return freeze(plan, evidence, code_paths(), destination)


def verify_run(target):
    """Read the exported bytes and independently rebuild the formal statistics."""
    import pandas as pd
    from m5_query_selection import checked_table
    from m5_raw import load_raw_run

    target = Path(target).resolve()
    checked = load_raw_run(target)
    if checked['mode'] != 'formal':
        raise ValueError('Expected a complete formal archive')
    manifest = checked['manifest']
    frozen = json.loads((target/'config/frozen_config.json').read_bytes())
    plan = frozen['plan']
    truth_name = 'audit/truth_checks.json'
    if truth_name not in manifest['files']:
        raise ValueError('Unbound formal truth audit')
    truth = json.loads((target/truth_name).read_bytes())
    expected = {(scenario, seed) for scenario, seeds in plan['evaluation_seeds'].items() for seed in seeds}
    if (len(truth) != len(expected) or {(row['scenario'], row['seed']) for row in truth} != expected
            or any(row['passed'] is not True or row['question_count'] != plan['config']['T']
                   or row.get('errors') for row in truth)):
        raise ValueError('Formal truth audit coverage differs from the frozen plan')

    differences = ['delta_' + name for name in METRICS]
    for table, details, keys, columns in [
            ('paired_dialogue_differences', 'differences', ['scenario','seed','comparison'], ['reference', *differences]),
            ('effect_decomposition', 'decomposition', ['scenario','comparison','reference'], differences)]:
        name = f'tables/{table}.csv'
        if name not in manifest['files']:
            raise ValueError('Unbound formal output: ' + name)
        checked_table(checked['tables'][details], pd.read_csv(target/name), keys, columns, table)

    return dict(status='verified_pending_member_review', run_id=manifest['run_id'],
                review_policy=manifest.get('review_policy', 'legacy_preapproved'),
                manifest_sha256=checked['manifest_sha256'], plan_sha256=manifest['plan_sha256'],
                verified_files=checked['verified_files'], counts=manifest['counts'],
                questions=sum(row['question_count'] for row in truth),
                dialogue_metrics_rows=len(checked['tables']['episode_metrics']),
                truth_audits_passed=len(truth), raw_trajectories_verified=checked['raw_trajectories_verified'],
                bootstrap_recomputed=checked['bootstrap_recomputed'],
                primary_effects=checked['tables']['primary'].to_dict('records'))


def run_formal(run_id, frozen_path):
    frozen=verify_frozen(frozen_path)
    for name,path in code_paths().items():
        if digest(path)!=frozen['files']['code/'+name]:
            raise ValueError('Current code differs from execution snapshot: '+name)
    plan=frozen['plan'];cfg=plan['config']
    ns=load(code_paths()['notebook'],'m2');ns.update(load(code_paths()['notebook'],'m3'))
    nb=json.loads(code_paths()['notebook'].read_text(encoding='utf-8'))
    exec(''.join(next(c['source'] for c in nb['cells'] if c.get('id')=='m4-experiment-skeleton')),ns)
    # Recompute baselines from the development table in the execution snapshot.
    development=ns['pd'].read_csv(frozen_path/'evidence'/'development_outcomes')
    if ns['choose_fixed_baselines'](development)!=plan['baselines']:
        raise ValueError('Baseline does not match snapshotted development data')
    if set(development.seed) & {s for v in plan['evaluation_seeds'].values() for s in v}:
        raise ValueError('Development/evaluation seed overlap')
    target=ROOT/'outputs'/'formal'/run_id
    if target.exists():raise FileExistsError(target)
    registry=ROOT/'team_workspace'/'formal_runs.json'
    seeds=[s for v in plan['evaluation_seeds'].values() for s in v]
    review_policy=frozen.get('review_policy','legacy_preapproved')
    register_event(registry,dict(run_id=run_id,status='started',evaluation_seeds=seeds,
        plan_sha256=frozen['plan_sha256'],frozen_sha256=digest(frozen_path/'frozen_config.json'),review_policy=review_policy))
    try:
        target.mkdir(parents=True,exist_ok=False)
        print(f'Auditing {len(seeds)} formal dialogues.',flush=True)
        episodes=[ns['generate_episode'](seed,scenario,cfg) for scenario,ss in plan['evaluation_seeds'].items() for seed in ss]
        truth=[ns['audit_truth'](e) for e in episodes]
        if not all(t['passed'] for t in truth):raise ValueError('Truth audit failed')
        print('Evaluating the four arms and replaying the seven methods.',flush=True)
        outcomes,replay=ns['run_evaluation'](episodes,ns['METHODS'],cfg['algorithm_seeds'],cfg)
        artifacts=build_analysis_artifacts(ns,outcomes,replay,plan['baselines'],cfg,plan['evaluation_seeds'])
        artifacts.update({
            'data/evaluation_dialogues.jsonl.gz':gzip.compress(('\n'.join(json.dumps(e) for e in episodes)+'\n').encode(),mtime=0),
            'audit/truth_checks.json':json.dumps(truth),
            'config/frozen_config.json':(frozen_path/'frozen_config.json').read_bytes(),
            'config/notebook_snapshot.ipynb':code_paths()['notebook'].read_bytes()})
        if review_policy=='post_run':
            artifacts['audit/technical_validation.json']=json.dumps(dict(
                plan_sha256=frozen['plan_sha256'], review_policy=review_policy,
                technical_checks='passed', formal_generated=False,
                dialogues=len(seeds), questions=len(seeds)*cfg['T']))
        else:
            artifacts['audit/review_snapshot.json']=(frozen_path/'evidence'/'approvals').read_bytes()
        for relative in frozen['files']:
            artifacts['config/frozen_inputs/'+relative]=(frozen_path/relative).read_bytes()
        env=dict(python=platform.python_version(),packages={k:version(k) for k in ['numpy','pandas','scipy','scikit-learn']})
        artifacts['config/environment.json']=json.dumps(env)
        metadata=dict(mode='formal',run_id=run_id,config=cfg,baselines=plan['baselines'],
            analysis_spec=plan['analysis_spec'],
            frozen_directory=str(frozen_path.resolve()),plan_sha256=frozen['plan_sha256'],
            code_sha256=digest(code_paths()['notebook']),environment=env,
            seeds=dict(evaluation=seeds,algorithm=cfg['algorithm_seeds'],development=sorted(map(int,development.seed.unique()))),
            counts=dict(dialogues=len(episodes),outcomes=len(outcomes),replay=len(replay)))
        if review_policy=='post_run':
            metadata['review_policy']=review_policy
        ns['export_run'](target,artifacts,metadata)
        print('Rebuilding statistics from the exported archive.',flush=True)
        verified=verify_run(target)
        register_event(registry,dict(run_id=run_id,status='computed_pending_review',
            manifest_sha256=verified['manifest_sha256'], post_run_verification=verified['status']))
        return verified
    except BaseException as exc:
        record_failure(target, registry, run_id, seeds, exc)
        raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest='command',required=True)
    prep=commands.add_parser('freeze')
    prep.add_argument('--plan',type=Path,required=True)
    prep.add_argument('--evidence',type=Path,required=True,help='JSON mapping evidence names to paths relative to this file')
    prep.add_argument('--destination',type=Path,required=True)
    run=commands.add_parser('run')
    source=run.add_mutually_exclusive_group(required=True)
    source.add_argument('--frozen',type=Path)
    source.add_argument('--plan',type=Path)
    run.add_argument('--evidence',type=Path)
    run.add_argument('--run-id',required=True)
    verify=commands.add_parser('verify')
    verify.add_argument('--run',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='verify':
        print(json.dumps(verify_run(args.run),ensure_ascii=False,indent=2,allow_nan=False))
        return
    if args.command=='freeze':
        freeze_inputs(args.plan,args.evidence,args.destination)
        print('Frozen execution inputs:',args.destination)
        return
    if not args.run_id.replace('-','').replace('_','').isalnum():
        run.error('Invalid run ID')
    if (args.evidence is None)!=(args.plan is None):
        run.error('--plan and --evidence must be used together')
    if (ROOT/'outputs'/'formal'/args.run_id).exists():
        raise FileExistsError('Formal run already exists: '+args.run_id)
    frozen_path=args.frozen
    if args.plan is not None:
        frozen_path=ROOT/'outputs'/'frozen'/args.run_id
        freeze_inputs(args.plan,args.evidence,frozen_path)
    result=run_formal(args.run_id,frozen_path)
    print(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False))


if __name__=='__main__':main()
