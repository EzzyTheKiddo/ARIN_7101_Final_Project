"""Prepare the fixed 200-request Qwen pilot and shared four-arm inputs."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import random

from m4_protocol import digest, write_new
from m4_qwen_client import MODEL
from m4_variants import load_namespace
from run_m4_experiment1 import ROOT, compatible_source, read_episodes, verified_archive

NOTEBOOK = ROOT / "ARIN7101_Context_Bandit_Release_Notebook.ipynb"
SYSTEM_PROMPT = (
    "Answer the factual question using only the conversation messages provided. "
    "Use the most recent stated value for the referenced project and attribute. "
    "Do not guess if the project or current value cannot be determined. "
    'Return a JSON object with exactly one string field called "answer". '
    'Use the exact value as written, or "UNKNOWN" if the evidence is insufficient.'
)
PILOT_SELECTION_SEED = 20261204


def make_requests(ns, episode, cfg, probes):
    """Construct four independent prompts per probe, with evaluator fields kept local."""
    for probe in probes:
        view = ns["public_view"](episode, probe)
        for arm in ns["ARMS"]:
            context = ns["select_context"](view, arm, cfg)
            rendered = "\n".join(message["text"] for message in context)
            messages = [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": f"Conversation messages:\n{rendered}\n\nQuestion: {view['question']}"},
            ]
            yield {
                "id": f"{episode['scenario']}:{episode['seed']}:{probe['t']:03d}:{arm}",
                "scenario": episode["scenario"],
                "seed": episode["seed"],
                "t": probe["t"],
                "arm": arm,
                "qtype": probe["qtype"],
                "state": probe["state"],
                "question": view["question"],
                "gold": probe["gold"],
                "old_values": probe["old_values"],
                "coverage": int(probe["evidence"] in {message["id"] for message in context}),
                "cost": ns["count_input_units"](ns["m2_build_prompt"](view["question"], context)),
                "messages": messages,
            }


def choose_pilot_probes(episodes, length):
    """Draw 25 probes per scenario and 25 per half, including both query types."""
    randomizer = random.Random(PILOT_SELECTION_SEED)
    pools = defaultdict(list)
    for scenario in ("stable", "abrupt"):
        development_pair = sorted(
            (episode for episode in episodes if episode["scenario"] == scenario),
            key=lambda episode: episode["seed"],
        )[:2]
        if len(development_pair) != 2:
            raise ValueError("The pilot requires two development dialogues per scenario")
        for episode in development_pair:
            for probe in episode["probes"]:
                half = "pre" if probe["t"] < length // 2 else "post"
                pools[scenario, half, probe["qtype"], episode["seed"]].append((episode, probe))
    chosen = []
    for group, candidates in sorted(pools.items()):
        chosen.extend(randomizer.sample(candidates, 3))
    for scenario, half, qtype in (("stable", "pre", "recent"), ("abrupt", "post", "historical")):
        selected = {(episode["seed"], probe["t"]) for episode, probe in chosen}
        remaining = [
            (ep, probe)
            for group, candidates in pools.items()
            if group[:3] == (scenario, half, qtype)
            for ep, probe in candidates
            if (ep["seed"], probe["t"]) not in selected
        ]
        chosen.append(randomizer.choice(remaining))
    scenarios = Counter(ep["scenario"] for ep, _ in chosen)
    halves = Counter(probe["t"] < length // 2 for _, probe in chosen)
    if scenarios != {"stable": 25, "abrupt": 25} or halves != {True: 25, False: 25}:
        raise ValueError("Pilot sample does not match the 50-question design")
    return sorted(chosen, key=lambda row: (row[0]["scenario"], row[0]["seed"], row[1]["t"]))


def write_requests(destination, rows):
    """Write exact request bytes and count while binding a SHA-256."""
    count = 0
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n")
            count += 1
    return count, digest(destination)


def prepare_pilot(source, output):
    manifest = verified_archive(source)
    if manifest["mode"] != "development" or manifest["config"]["T"] != 300:
        raise ValueError("Pilot inputs must be a complete development archive with 300 questions per dialogue")
    compatible_source(source, manifest, NOTEBOOK)
    ns = load_namespace(NOTEBOOK)
    cfg = manifest["config"]
    episodes, archived_seeds, checks, dialogue_file = read_episodes(source, "development", cfg, ns)
    chosen = choose_pilot_probes(episodes, cfg["T"])
    requests = [row for ep, probe in chosen for row in make_requests(ns, ep, cfg, [probe])]
    if len(requests) != 200 or len({row["id"] for row in requests}) != 200:
        raise ValueError("Expected exactly 200 distinct pilot requests")

    with (source / "tables/development_outcomes.csv").open(encoding="utf-8-sig", newline="") as stream:
        matching = {
            (row["scenario"], int(row["seed"]), int(row["t"]), row["arm"]): row
            for row in csv.DictReader(stream)
        }
    for row in requests:
        original = matching[row["scenario"], row["seed"], row["t"], row["arm"]]
        if float(original["cost"]) != row["cost"] or int(original["coverage"]) != row["coverage"]:
            raise ValueError("The reconstructed context differs from the archived cost or coverage")

    output.mkdir(parents=True, exist_ok=False)
    count, request_hash = write_requests(output / "requests.jsonl", requests)
    plan = {
        "mode": "pilot",
        "model": MODEL,
        "config": cfg,
        "baselines": manifest["baselines"],
        "source_run": manifest["run_id"],
        "source_manifest_sha256": digest(source / "manifest.json"),
        "source_dialogues_sha256": digest(source / "data" / dialogue_file),
        "notebook_sha256": digest(NOTEBOOK),
        "input_builder_sha256": digest(Path(__file__)),
        "selection_seed": PILOT_SELECTION_SEED,
        "question_count": len(chosen),
        "request_count": count,
        "requests_sha256": request_hash,
        "archived_dialogue_seeds": archived_seeds,
        "truth_audits_passed": len(checks),
        "source_cost_and_coverage_verified": True,
        "cost_units": "E1 regex input units; provider token counts measured separately",
        "analysis": "descriptive endpoint/cost pilot; sampled probes not contiguous, no selector replay",
    }
    write_new(output / "plan.json", plan)
    return plan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-run", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    plan = prepare_pilot(args.source_run.resolve(), args.output.resolve())
    print(f"Prepared {plan['question_count']} questions and {plan['request_count']} requests.")


if __name__ == "__main__":
    main()
