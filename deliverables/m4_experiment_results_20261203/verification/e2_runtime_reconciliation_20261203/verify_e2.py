"""Reproduce the E2 runtime discrepancy from the same archived outcomes."""
import argparse
import hashlib
from importlib.metadata import version
import json
from pathlib import Path
import platform
import sys

import numpy as np
import pandas as pd


WORKTREE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WORKTREE / 'scripts'))
from m4_variants import configure_namespace, load_namespace


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def notebook_cells(path, identifiers):
    return {c['id']: c['source'] for c in json.loads(path.read_bytes())['cells']
            if c['id'] in identifiers}


def trace_first_divergence(ns, outcomes, cfg):
    """Record the first action difference identified for stable 130000/17."""
    selector = ns['Selector']('LaplaceCTS', 17, cfg)
    for t, rows in outcomes[outcomes.seed.eq(130000)].groupby('t'):
        rows = rows.set_index('arm').loc[list(ns['ARMS'])]
        question = rows.question.iloc[0]
        costs = rows.cost.to_numpy(dtype=float)
        if t == 13:
            state = selector.rng.bit_generator.state
            means, covariances = selector.mean.tolist(), selector.covariance.tolist()
            features = ns['question_features'](question).tolist()
            arm = ns['ARMS'][selector.choose(question, costs)]
            return dict(t=t, question=question, arm=arm, means=means, covariances=covariances,
                        features=features, costs=costs.tolist(), state=state)
        arm = selector.choose(question, costs)
        selector.update(arm, int(rows.y.iloc[arm]), question)
    raise ValueError('Diagnostic dialogue is missing question 13')


def replay(archive):
    manifest = json.loads((archive / 'manifest.json').read_bytes())
    for name, sha in manifest['files'].items():
        assert checksum(archive / name) == sha, name
    notebook = archive / 'config/code/ARIN7101_Context_Bandit_Release_Notebook.ipynb'
    ns = load_namespace(notebook)
    identifiers = {*ns['_variant_loaded_cells'], 'shared-protocol-draft'}
    assert notebook_cells(notebook, identifiers) == notebook_cells(WORKTREE / notebook.name, identifiers)
    assert checksum(archive / 'config/code/m4_variants.py') == checksum(WORKTREE / 'scripts/m4_variants.py')

    cfg = manifest['config']
    keys = ['scenario', 'seed', 't', 'method', 'alg_seed']
    measures = ['y', 'cost', 'utility', 'coverage', 'outdated']
    variants = {}
    for name, feature_mode in [('default', 'full'), ('constant_features', 'constant')]:
        adapted = configure_namespace(ns, {'feature_mode': feature_mode})
        table = archive / 'variants' / name / 'tables'
        outcomes = pd.read_csv(table / 'evaluation_outcomes.csv')
        reference = pd.read_csv(table / 'replay.csv').query("method == 'LaplaceCTS'")
        computed = pd.concat([
            adapted['replay_episode'](dialogue, 'LaplaceCTS', seed, cfg)
            for _, dialogue in outcomes.groupby('seed')
            for seed in cfg['algorithm_seeds']
        ])
        paired = reference.merge(computed, on=keys, validate='one_to_one',
                                 suffixes=('_historical', '_computed'))
        assert len(paired) == len(reference) == len(computed) == 3600
        changed = paired[paired.arm_historical.ne(paired.arm_computed)]
        first = (changed.sort_values('t').groupby(['scenario', 'seed', 'alg_seed'])
                 .t.first().reset_index().to_dict('records'))
        variants[name] = dict(
            outcomes_sha256=checksum(table / 'evaluation_outcomes.csv'), replay_rows=len(paired),
            changed_actions=len(changed), changed_actions_by_scenario=changed.groupby('scenario').size().to_dict(),
            first_changed_actions=first, historical=reference.groupby('scenario')[measures].mean().to_dict('index'),
            computed=computed.groupby('scenario')[measures].mean().to_dict('index'),
        )
    trace = trace_first_divergence(ns, pd.read_csv(archive / 'variants/default/tables/evaluation_outcomes.csv'), cfg)
    return dict(python=platform.python_version(),
                packages={k: version(k) for k in ('numpy', 'pandas', 'scipy', 'scikit-learn')},
                archive_manifest_sha256=checksum(archive / 'manifest.json'),
                archive_files_verified=len(manifest['files']), equivalent_notebook_cells=len(identifiers),
                adapter_sha256=checksum(WORKTREE / 'scripts/m4_variants.py'), variants=variants, trace=trace)


def replay_trace(reference, current):
    from scipy.special import expit

    traces = {}
    for name, source in [('historical_parameters', reference), ('current_parameters', current)]:
        rng = np.random.default_rng()
        rng.bit_generator.state = source['state']
        z = rng.standard_normal((len(source['means']), 3)).tolist()
        rng.bit_generator.state = source['state']
        weights = np.array([rng.multivariate_normal(mean, covariance)
                            for mean, covariance in zip(source['means'], source['covariances'])])
        projections = weights @ np.asarray(source['features'])
        scores = expit(projections) - 0.5 * np.asarray(source['costs']) / 512
        traces[name] = dict(standard_normal=z, weights=weights.tolist(),
                            projections=projections.tolist(), scored_arm=int(np.argmax(scores)))
    return traces


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('historical_source', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--current-trace', type=Path)
    args = parser.parse_args()
    if args.current_trace:
        report = replay_trace(json.loads(args.historical_source.read_bytes())['trace'],
                              json.loads(args.current_trace.read_bytes())['trace'])
    else:
        report = replay(args.historical_source)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write('\n')


if __name__ == '__main__':
    main()
