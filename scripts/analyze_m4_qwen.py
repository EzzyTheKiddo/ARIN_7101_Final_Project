"""Evaluate a completed Qwen pilot or complete supplementary benchmark offline."""

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path

import numpy as np
import pandas as pd

from m4_analysis import ARMS, METHODS, METRICS, SCENARIOS, validate_outcomes, validate_replay
from m4_protocol import digest
from m4_variants import load_namespace


KEYS = ["scenario", "seed", "t", "arm"]
TELEMETRY = ["prompt_tokens", "completion_tokens", "elapsed_ms", "charged_cny"]
REPLAY_COLUMNS = [*KEYS, "method", "alg_seed", *METRICS]
CHARGE_SCALE = 10_000_000
_NAMESPACE = None


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def score_answer(content, finish_reason, gold, old_values):
    """Match a provider JSON answer against independently audited truth."""
    if finish_reason != "stop":
        return "unfinished", 0, 0
    try:
        payload = json.loads(content)
    except (TypeError, ValueError, RecursionError):
        return "invalid_answer", 0, 0
    if not isinstance(payload, dict) or set(payload) != {"answer"} or not isinstance(payload["answer"], str):
        return "invalid_answer", 0, 0
    answer = payload["answer"].strip()
    if answer == "UNKNOWN":
        return "unknown", 0, 0
    if not answer:
        return "invalid_answer", 0, 0
    return "answered", int(answer == gold), int(answer in old_values)


def build_outcomes(requests, responses, plan):
    request_ids = [r["id"] for r in requests]
    if len(requests) != plan["request_count"] or len(set(request_ids)) != len(requests):
        raise ValueError("Request IDs or request count differ from the plan")
    if request_ids != [r["id"] for r in responses]:
        raise ValueError("Responses do not cover the exact ordered request list")
    cfg = plan["config"]
    rows = []
    for request, response in zip(requests, responses):
        status = response["status"]
        if status == "ok":
            if response["model"] != plan["model"]:
                raise ValueError(f"Unexpected model for request {request['id']}")
            semantic, y, outdated = score_answer(response["content"], response["finish_reason"],
                                                 request["gold"], request["old_values"])
        else:
            semantic, y, outdated = "api_failure", None, None
        usage = response.get("usage") or {}
        usage_ok = all(type(usage.get(key)) is int and usage[key] >= 0
                       for key in ("prompt_tokens", "completion_tokens"))
        charge = response.get("charged_units")
        if charge is not None and (type(charge) is not int or charge < 0):
            raise ValueError(f"Invalid billed units for request {request['id']}")
        metrics = {field: request[field] for field in [*KEYS, "question", "qtype", "state", "coverage", "cost"]}
        rows.append(dict(**metrics, id=request["id"], api_status=status, answer_status=semantic, y=y,
                         outdated=outdated, utility=None if y is None else y - cfg["lambda"] * request["cost"] / cfg["cost_reference"],
                         phase="pre" if request["t"] < cfg["T"] // 2 else "post",
                         usage_ok=bool(usage_ok),
                         prompt_tokens=usage.get("prompt_tokens") if usage_ok else None,
                         completion_tokens=usage.get("completion_tokens") if usage_ok else None,
                         charged_cny=None if charge is None else charge / CHARGE_SCALE,
                         elapsed_ms=response.get("elapsed_ms"), attempt=response["attempt"]))
    return pd.DataFrame(rows)


def write_csv(frame, path):
    compression = {"method": "gzip", "mtime": 0} if path.suffix == ".gz" else None
    frame.to_csv(path, index=False, float_format="%.10g", lineterminator="\n", compression=compression)


def analyze_pilot(outcomes, summary, output):
    if len(outcomes) != 200:
        raise ValueError("The pilot requires exactly 200 responses")
    keys = ["scenario", "seed", "t", "phase", "qtype"]
    grouping = outcomes.groupby(keys, sort=True)
    if grouping.ngroups != 50 or not grouping["arm"].agg(set).map(lambda a: a == set(ARMS)).all():
        raise ValueError("Pilot responses must cover 50 complete four-arm questions")
    per_question = grouping.agg(successes=("y", "count"), correct=("y", "sum"),
                                usable_usage=("usage_ok", "sum"), prompt_tokens=("prompt_tokens", "sum"),
                                completion_tokens=("completion_tokens", "sum"),
                                charged_cny=("charged_cny", lambda x: x.sum(min_count=4))).reset_index()
    for key in ["prompt_tokens", "completion_tokens"]:
        per_question.loc[per_question.usable_usage != 4, key] = np.nan
    cells = outcomes.groupby(["scenario", "phase", "arm"]).agg(
        requests=("id", "count"), successful=("y", "count"), correct=("y", "sum"),
        accuracy_observed=("y", "mean"),
        malformed=("answer_status", lambda x: x.eq("invalid_answer").sum()),
        unfinished=("answer_status", lambda x: x.eq("unfinished").sum()),
        unknown=("answer_status", lambda x: x.eq("unknown").sum()),
        with_token_usage=("usage_ok", "sum"), mean_prompt_tokens=("prompt_tokens", "mean"),
        mean_completion_tokens=("completion_tokens", "mean"), mean_elapsed_ms=("elapsed_ms", "mean"),
        mean_terminal_charge_cny=("charged_cny", "mean"), p90_terminal_charge_cny=("charged_cny", lambda x: x.quantile(.90)),
    ).reset_index()
    by_arm = outcomes.groupby("arm").agg(requests=("id", "count"), responses=("y", "count"),
                                         accuracy_observed=("y", "mean"),
                                         mean_terminal_charge_cny=("charged_cny", "mean")).reset_index()
    usable = per_question.charged_cny.dropna()
    summary.update(question_count=50, complete_cost_questions=int(len(usable)),
                   usable_token_responses=int(outcomes.usage_ok.sum()),
                   terminal_charge_cny=float(outcomes.charged_cny.sum()),
                   mean_terminal_cost_per_call_cny=float(outcomes.charged_cny.mean()) if outcomes.charged_cny.notna().any() else None,
                   mean_terminal_cost_per_question_cny=float(usable.mean()) if len(usable) else None,
                   p90_terminal_cost_per_question_cny=float(usable.quantile(.90)) if len(usable) else None,
                   p95_terminal_cost_per_question_cny=float(usable.quantile(.95)) if len(usable) else None,
                   max_terminal_cost_per_question_cny=float(usable.max()) if len(usable) else None)
    if summary["execution"].get("spend_upper_cny") is not None:
        summary["upper_cost_per_question_including_attempts_cny"] = float(summary["execution"]["spend_upper_cny"]) / 50
    write_csv(per_question, output / "pilot_question_cost.csv")
    write_csv(cells, output / "pilot_cells.csv")
    write_csv(by_arm, output / "pilot_arms.csv")


def initialize_replay(notebook):
    global _NAMESPACE
    _NAMESPACE = load_namespace(notebook)


def replay_dialogue(outcomes, cfg, ns):
    """Preserve notebook selector/RNG/update order while indexing the grid once."""
    scenario, seed = outcomes[["scenario", "seed"]].iloc[0]
    index = pd.MultiIndex.from_product([range(cfg["T"]), ARMS])
    table = outcomes.set_index(["t", "arm"]).loc[index]
    questions = table["question"].to_numpy()[::len(ARMS)]
    order = ["cost", "y", "utility", "coverage", "outdated"]
    values = table[order].to_numpy(dtype=float).reshape(cfg["T"], len(ARMS), len(order))
    costs = values[:, :, 0].copy()
    rows = []
    for method in METHODS:
        for alg_seed in cfg["algorithm_seeds"]:
            selector = ns["Selector"](method, alg_seed, cfg)
            for t, question in enumerate(questions):
                selected = selector.choose(question, costs[t])
                cost, y, utility, coverage, outdated = values[t, selected]
                selector.update(selected, int(y), question)
                rows.append((scenario, int(seed), t, ARMS[selected], method, alg_seed, int(y), cost,
                             utility, int(coverage), int(outdated)))
    return pd.DataFrame(rows, columns=REPLAY_COLUMNS)


def replay_worker(task):
    dialogue, cfg, check = task
    replay = replay_dialogue(dialogue, cfg, _NAMESPACE)
    if check:
        original = pd.concat([_NAMESPACE["replay_episode"](dialogue, method, seed, cfg)
                              for method in METHODS for seed in cfg["algorithm_seeds"]], ignore_index=True)
        pd.testing.assert_frame_equal(replay, original[REPLAY_COLUMNS], check_dtype=False, check_exact=True)
    return replay


def paired_effects(dialogues, cfg, baselines):
    rng = np.random.default_rng(cfg["bootstrap_seed"])
    metrics = [*METRICS, *TELEMETRY]
    results = []
    for scenario in SCENARIOS:
        sc = dialogues[dialogues.scenario.eq(scenario)].set_index(["method", "seed"])
        n = len(sc.loc["LaplaceCTS"])
        indices = rng.integers(0, n, size=(cfg["n_bootstrap"], n)) if n > 1 else None
        for method, reference in [("LaplaceCTS", "RuleRouter"), ("LaplaceCTS", baselines[scenario]),
                                  ("LaplaceCTS", "TS"), ("TS", baselines[scenario]),
                                  ("RuleRouter", baselines[scenario])]:
            delta = (sc.loc[method, metrics] - sc.loc[reference, metrics]).sort_index().to_numpy()
            accuracy, cost, utility = (delta[:, metrics.index(name)] for name in ("y", "cost", "utility"))
            np.testing.assert_allclose(utility, accuracy - cfg["lambda"] * cost / cfg["cost_reference"],
                                       atol=1e-12, rtol=0)
            for i, name in enumerate(metrics):
                sample = delta[:, i]
                primary = (method, reference, name) == ("LaplaceCTS", "RuleRouter", "utility")
                observed = np.isfinite(sample).all()
                low = high = family_low = family_high = None
                if indices is not None and observed:
                    boot = sample[indices].mean(axis=1)
                    low, high = np.quantile(boot, [.025, .975])
                    if primary:
                        family_low, family_high = np.quantile(boot, [.0125, .9875])
                results.append(dict(scenario=scenario, method=method, reference=reference, metric=name,
                                    primary=primary, n=n, effect=float(sample.mean()) if observed else None,
                                    low_95=low, high_95=high, low_97_5=family_low, high_97_5=family_high))
    return pd.DataFrame(results)


def verify_truth(requests, plan, run):
    expected = {(scenario, seed, t) for scenario, seeds in plan["dialogue_seeds"].items()
                for seed in seeds for t in range(plan["config"]["T"])}
    audited = {}
    for dialogue in read_json(run / "truth_audit.json"):
        if not dialogue["passed"] or dialogue["errors"] or dialogue["question_count"] != plan["config"]["T"]:
            raise ValueError("Dialogue truth audit failed")
        for probe in dialogue["questions"]:
            key = (dialogue["scenario"], dialogue["seed"], probe["t"])
            if key in audited or not probe["passed"] or probe["errors"]:
                raise ValueError(f"Invalid audited truth for {key}")
            audited[key] = (probe["derived_gold"], probe["derived_old_values"], probe["qtype"], probe["state"])
    if audited.keys() != expected:
        raise ValueError("Truth audit does not cover the planned question grid")
    for request in requests:
        key = (request["scenario"], request["seed"], request["t"])
        actual = (request["gold"], request["old_values"], request["qtype"], request["state"])
        if audited.get(key) != actual:
            raise ValueError(f"Request evaluator fields differ from audited truth for {key}")


def analyze_full(outcomes, requests, plan, summary, run, output, workers):
    if outcomes.api_status.ne("ok").any():
        raise ValueError("Full feedback replay requires all four responses at every turn")
    for name, expected in plan["snapshot_sha256"].items():
        if digest(run / name) != expected:
            raise ValueError(f"Frozen run source or audit changed: {name}")
    verify_truth(requests, plan, run)
    cfg = plan["config"]
    validate_outcomes(outcomes, cfg, plan["dialogue_seeds"])
    notebook = run / "notebook_snapshot.ipynb"
    checks = set((scenario, min(seeds)) for scenario, seeds in plan["dialogue_seeds"].items())
    tasks = [(group, cfg, key in checks) for key, group in outcomes.groupby(["scenario", "seed"], sort=True)]
    if workers == 1:
        initialize_replay(notebook)
        pieces = [replay_worker(task) for task in tasks]
    else:
        with ProcessPoolExecutor(max_workers=min(workers, len(tasks)), initializer=initialize_replay,
                                 initargs=(notebook,)) as pool:
            pieces = list(pool.map(replay_worker, tasks))
    replay = pd.concat(pieces, ignore_index=True)
    validate_replay(replay, outcomes, cfg)
    telemetry = outcomes[[*KEYS, *TELEMETRY, "phase"]]
    replay = replay.merge(telemetry, on=KEYS, how="left", validate="many_to_one")
    metrics = [*METRICS, *TELEMETRY]
    for field in TELEMETRY:
        if replay[field].isna().any():
            replay[field] = np.nan
    method_keys = ["scenario", "seed", "method"]
    dialogue_metrics = replay.groupby([*method_keys, "alg_seed"])[metrics].mean().groupby(method_keys).mean().reset_index()
    scenario_metrics = dialogue_metrics.groupby(["scenario", "method"])[metrics].mean().reset_index()
    phase_metrics = replay.groupby(["scenario", "method", "phase"])[metrics].mean().reset_index()
    effects = paired_effects(dialogue_metrics, cfg, plan["baselines"])
    routing = replay.groupby(["scenario", "phase", "method", "arm"]).size().rename("selections").reset_index()
    routing["share"] = routing.selections / routing.groupby(["scenario", "phase", "method"]).selections.transform("sum")
    for name, frame in [("full_methods", scenario_metrics), ("full_dialogues", dialogue_metrics),
                        ("full_effects", effects), ("full_phases", phase_metrics), ("full_routing", routing)]:
        write_csv(frame, output / (name + ".csv"))
    write_csv(replay, output / "full_replay.csv.gz")
    summary.update(question_count=len(outcomes) // len(ARMS), dialogue_counts={s: len(plan["dialogue_seeds"][s]) for s in SCENARIOS},
                   verified_replay_rows=len(replay), notebook_parity_dialogues=len(checks),
                   usable_token_responses=int(outcomes.usage_ok.sum()),
                   primary_effects=json.loads(effects[effects.primary].to_json(orient="records")),
                   inference_unit="dialogue; algorithm seeds averaged within dialogue",
                   inference="paired percentile bootstrap, adjusted to 97.5% for the two primary scenario contrasts")


def analyze(run, workers):
    plan = read_json(run / "plan.json")
    execution = read_json(run / "execution_summary.json")
    requests_path = run / "requests.jsonl"
    if digest(requests_path) != plan["requests_sha256"]:
        raise ValueError("Request archive changed after planning")
    response_path = run / "responses.jsonl"
    response_hash = digest(response_path)
    for key in ("mode", "model", "requests_sha256", "request_count"):
        if execution[key] != plan[key]:
            raise ValueError(f"Execution ledger disagrees with the plan field {key}")
    if execution["responses_sha256"] != response_hash:
        raise ValueError("Response archive differs from the exported ledger")
    requests = read_jsonl(requests_path)
    outcomes = build_outcomes(requests, read_jsonl(response_path), plan)
    output = run / "analysis"
    output.mkdir(exist_ok=True)
    summary = dict(mode=plan["mode"], model=plan["model"], request_count=len(outcomes),
                   requests_sha256=plan["requests_sha256"], responses_sha256=response_hash,
                   plan_sha256=digest(run / "plan.json"),
                   api_status=dict(Counter(outcomes.api_status)), answer_status=dict(Counter(outcomes.answer_status)),
                   execution=execution)
    if execution["resolved_count"] != len(outcomes) or execution["success_count"] != summary["api_status"].get("ok", 0):
        raise ValueError("Execution ledger disagrees with observed response counts")
    present = outcomes[outcomes.api_status.eq("ok") & outcomes.usage_ok]
    summary["successful_terminal_attempts"] = dict(
        with_token_usage=len(present), prompt_tokens=int(present.prompt_tokens.sum()),
        completion_tokens=int(present.completion_tokens.sum()),
        latency_ms={f"p{p}": float(present.elapsed_ms.quantile(p / 100)) for p in (50, 90, 95)}
        if present.elapsed_ms.notna().any() else None,
    )
    if plan["mode"] == "pilot":
        analyze_pilot(outcomes, summary, output)
    elif plan["mode"] == "full":
        analyze_full(outcomes, requests, plan, summary, run, output, workers)
    else:
        raise ValueError("Unsupported experiment mode")
    write_csv(outcomes, output / "outcomes.csv.gz")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                                         encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", required=True, type=Path)
    parser.add_argument("--workers", type=int, default=6, choices=range(1, 17), metavar="1-16")
    args = parser.parse_args()
    print(json.dumps(analyze(args.run.resolve(), args.workers), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
