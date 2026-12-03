"""Freeze fresh, complete dialogue requests for the supplementary Qwen benchmark."""

import argparse
from concurrent.futures import ProcessPoolExecutor
import gzip
import json
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from m4_analysis import ARMS, SCENARIOS
from m4_protocol import digest, verify_frozen, write_new
from m4_qwen_inputs import MODEL, NOTEBOOK, ROOT, make_requests
from m4_seed_inventory import collect_seed_inventory
from m4_variants import load_namespace


FROZEN_E1 = ROOT / "outputs/frozen/m4_e1_formal_20261203_v1"
ARCHIVED_INVENTORY = ROOT / "deliverables/m4_formal_preparation_20261126"
START_SEEDS = {"stable": 940000, "abrupt": 940100}
_NAMESPACE = None
_CONFIG = None


def initialize_builder(notebook, cfg):
    global _NAMESPACE, _CONFIG
    _NAMESPACE = load_namespace(notebook)
    _CONFIG = cfg


def build_dialogue(task):
    scenario, seed = task
    episode = _NAMESPACE["generate_episode"](seed, scenario, _CONFIG)
    truth = _NAMESPACE["audit_truth"](episode)
    length = _CONFIG["T"]
    if not truth["passed"] or truth["question_count"] != length or truth["errors"]:
        raise ValueError(f"Independent truth audit failed for {scenario}/{seed}")
    probes = episode["probes"]
    if [probe["t"] for probe in probes] != list(range(length)):
        raise ValueError(f"Questions are missing or unordered for {scenario}/{seed}")
    expected = [(t, arm) for t in range(length) for arm in ARMS]
    requests = list(make_requests(_NAMESPACE, episode, _CONFIG, probes))
    if [(r["t"], r["arm"]) for r in requests] != expected:
        raise ValueError(f"Incomplete requests for dialogue {scenario}/{seed}")
    return episode, truth, requests


def seed_audit(e1, seeds):
    inventory = collect_seed_inventory(ROOT)
    sources = {}
    known = set(inventory["known_used_seeds"]) | set(e1["used_seeds"])
    known.update(seed for group in e1["evaluation_seeds"].values() for seed in group)
    for name in ("prior_workspace_seed_inventory.json", "seed_inventory.json"):
        path = ARCHIVED_INVENTORY / name
        archived = json.loads(path.read_text(encoding="utf-8"))
        known.update(archived["known_used_seeds"])
        sources[str(path.relative_to(ROOT).as_posix())] = digest(path)
    proposed = {seed for group in seeds.values() for seed in group}
    collisions = sorted(known & proposed)
    if collisions:
        raise ValueError(f"Selected fresh dialogue seeds collide with recorded values: {collisions}")
    if inventory["scan_errors"]:
        raise ValueError(f"Seed inventory could not read all recorded sources: {inventory['scan_errors']}")
    return dict(known_used_seeds=sorted(known), selected_seeds=seeds, collisions=collisions,
                archived_inventory_sha256=sources, scanned_sources=inventory["sources"],
                scope="visible local and archived repository seed records plus frozen E1")


def write_dialogues(output, results):
    count = 0
    truth_audits = []
    with (output / "requests.jsonl").open("x", encoding="utf-8", newline="\n") as requests, \
         (output / "dialogues.jsonl.gz").open("xb") as compressed:
        with gzip.GzipFile(filename="", fileobj=compressed, mode="wb", mtime=0) as dialogues:
            for episode, truth, rows in results:
                for row in rows:
                    requests.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
                dialogues.write((json.dumps(episode, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n").encode("utf-8"))
                truth_audits.append(truth)
                count += len(rows)
    write_new(output / "truth_audit.json", truth_audits)
    return count


def prepare(output, per_scenario, pilot_summary, workers, frozen_dir):
    pilot = json.loads(pilot_summary.read_text(encoding="utf-8"))
    if (pilot["mode"], pilot["model"], pilot["request_count"]) != ("pilot", MODEL, 200):
        raise ValueError("Expected a completed 200-response pilot using the specified model")
    if pilot["usable_token_responses"] == 0 or pilot["complete_cost_questions"] == 0:
        raise ValueError("Pilot has no usable cost measurements")
    frozen = verify_frozen(frozen_dir)
    e1 = frozen["plan"]
    cfg = e1["config"]
    if cfg["T"] != 300 or not 1 <= per_scenario <= cfg["n_formal_per_scenario"]:
        raise ValueError("Expected 300 questions per dialogue and from 1 to 30 dialogues per scenario")
    if digest(NOTEBOOK) != frozen["files"]["code/notebook"]:
        raise ValueError("Current notebook differs from the verified E1 notebook")
    if digest(ROOT / "scripts/test_member_handoff.py") != frozen["files"]["code/loader"]:
        raise ValueError("E1 reference loader differs from its frozen snapshot")
    seeds = {sc: list(range(START_SEEDS[sc], START_SEEDS[sc] + per_scenario)) for sc in SCENARIOS}
    audits = seed_audit(e1, seeds)
    tasks = [(sc, seed) for sc, group in seeds.items() for seed in group]
    if output.exists():
        raise FileExistsError(f"Run output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="qwen-prepare-", dir=output.parent) as tmp:
        staged = Path(tmp) / "run"
        staged.mkdir()
        snapshots = {"notebook_snapshot.ipynb": NOTEBOOK,
                     "input_builder_snapshot.py": ROOT / "scripts/m4_qwen_inputs.py",
                     "loader_snapshot.py": ROOT / "scripts/m4_variants.py",
                     "frozen_e1_config.json": frozen_dir / "frozen_config.json"}
        for name, path in snapshots.items():
            copyfile(path, staged / name)
        write_new(staged / "seed_audit.json", audits)
        notebook = staged / "notebook_snapshot.ipynb"
        if workers == 1:
            initialize_builder(notebook, cfg)
            count = write_dialogues(staged, map(build_dialogue, tasks))
        else:
            with ProcessPoolExecutor(max_workers=min(workers, len(tasks)), initializer=initialize_builder,
                                     initargs=(notebook, cfg)) as pool:
                count = write_dialogues(staged, pool.map(build_dialogue, tasks))
        if count != len(tasks) * cfg["T"] * len(ARMS):
            raise ValueError("Unexpected request count after freezing all dialogues")
        names = [*snapshots, "seed_audit.json", "dialogues.jsonl.gz", "truth_audit.json"]
        plan = dict(mode="full", model=MODEL, config=cfg, baselines=e1["baselines"], dialogue_seeds=seeds,
                    source_manifest_sha256=None, frozen_e1_plan_sha256=frozen["plan_sha256"],
                    pilot_analysis_sha256=digest(pilot_summary), question_count=len(tasks) * cfg["T"],
                    request_count=count, requests_sha256=digest(staged / "requests.jsonl"),
                    snapshot_sha256={name: digest(staged / name) for name in names},
                    selection="balanced complete dialogue counts fixed from pilot cost before full model responses",
                    feedback="offline chronological policy replay of model correctness for the selected arm only",
                    cost_units="E1 regex input units for utility; provider tokens and realized latency measured separately",
                    analysis={"primary": "LaplaceCTS minus RuleRouter utility by scenario",
                              "primary_family_size": 2, "primary_interval_level": .975,
                              "figures_per_metric_level": .95,
                              "unit": "paired dialogue, with algorithm seeds averaged within dialogue",
                              "failures": "non-stop, malformed, and UNKNOWN answers score zero; incomplete transport/API grid prevents full replay"})
        write_new(staged / "plan.json", plan)
        staged.rename(output)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--per-scenario", type=int, required=True)
    parser.add_argument("--pilot-summary", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=8, choices=range(1, 17), metavar="1-16")
    parser.add_argument("--e1-frozen", type=Path, default=FROZEN_E1)
    args = parser.parse_args()
    plan = prepare(args.output.resolve(), args.per_scenario, args.pilot_summary.resolve(), args.workers,
                   args.e1_frozen.resolve())
    print(f"Prepared {plan['question_count']} questions and {plan['request_count']} requests.")


if __name__ == "__main__":
    main()
