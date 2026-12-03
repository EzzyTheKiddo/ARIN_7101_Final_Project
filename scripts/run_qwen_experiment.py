"""Run a frozen Qwen request grid with durable booking and a bounded CNY ledger."""

import argparse
from collections import deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import ExitStack, closing
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from time import monotonic, sleep

from m4_qwen_client import ConfigurationError, MAX_COMPLETION_TOKENS, MODEL, load_settings, send_request


# Accounting units are 1e-7 CNY. No cache discount or free quota is assumed.
# Hong Kong standard tier, up to 32,000 input tokens: ¥0.20 input / ¥0.80 output per million.
PRICE_INPUT = 2
PRICE_OUTPUT = 8
INPUT_TIER_LIMIT = 32_000
OUTPUT_CAP = MAX_COMPLETION_TOKENS
PROMPT_BYTE_CAP = 8_192
RESERVED = INPUT_TIER_LIMIT * PRICE_INPUT + OUTPUT_CAP * PRICE_OUTPUT
CNY_UNITS = 10_000_000
HARD_HTTP = {400, 401, 402, 403, 404, 405, 413, 422}
RETRY_HTTP = {408, 425, 429, 500, 502, 503, 504}
MAX_REQUESTS_PER_SECOND = 180


def cost_string(units):
    return f'{Decimal(units) / CNY_UNITS:.7f}'


def budget_value(raw):
    try:
        units = Decimal(raw) * CNY_UNITS
        if not units.is_finite() or not 0 < units <= 20 * CNY_UNITS or units != int(units):
            raise ValueError
    except (InvalidOperation, ValueError, OverflowError):
        raise argparse.ArgumentTypeError('budget must be positive, at most 20 CNY, with up to seven decimal places') from None
    return int(units)


def validate_plan(root):
    plan = json.loads((root / 'plan.json').read_bytes())
    count = plan.get('request_count')
    if type(count) is not int or not 1 <= count <= 72_000:
        raise ValueError('Invalid request count')
    if plan.get('mode') == 'pilot' and count != 200:
        raise ValueError('A pilot must contain exactly 200 requests')

    path = root / 'requests.jsonl'
    digest = sha256()
    ids = set()
    with path.open('rb') as handle:
        for line in handle:
            digest.update(line)
            request = json.loads(line)
            item_id = request['id']
            if not isinstance(item_id, str) or not item_id or len(item_id) > 128 or item_id in ids:
                raise ValueError('Missing or duplicate logical request ID')
            ids.add(item_id)
            messages = request['messages']
            if (not isinstance(messages, list) or len(messages) != 2
                    or any(not isinstance(item, dict) or set(item) != {'role', 'content'}
                           or not isinstance(item['content'], str) for item in messages)
                    or [item['role'] for item in messages] != ['system', 'user']
                    or len(json.dumps(messages, ensure_ascii=False).encode('utf-8')) > PROMPT_BYTE_CAP):
                raise ValueError('Invalid or oversized text-only prompt')
    if len(ids) != count or digest.hexdigest() != plan.get('requests_sha256'):
        raise ValueError('Request grid differs from the frozen plan')
    return plan


def sequential_requests(root):
    with (root / 'requests.jsonl').open(encoding='utf-8') as handle:
        for index, line in enumerate(handle):
            row = json.loads(line)
            yield index, row['id'], row['messages']


def acquire_lock(root, stack):
    # The OS releases the SQLite lock even after an unclean exit. This is separate
    # from the attempt ledger so worker booking can commit to disk while it is held.
    gate = stack.enter_context(closing(sqlite3.connect(root / 'executor.lock.sqlite', timeout=0)))
    try:
        gate.execute('BEGIN EXCLUSIVE')
    except sqlite3.OperationalError:
        raise ValueError('Another executor is active for this run or budget scope') from None


def open_ledger(path, stack):
    db = stack.enter_context(closing(sqlite3.connect(path)))
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA synchronous=FULL')
    db.executescript("""
        CREATE TABLE IF NOT EXISTS metadata (name TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS attempts (
            id TEXT NOT NULL, attempt INTEGER NOT NULL, position INTEGER NOT NULL,
            status TEXT NOT NULL, charged_units INTEGER NOT NULL,
            proven_usage INTEGER NOT NULL, result TEXT,
            PRIMARY KEY (id, attempt)
        );
    """)
    return db


def metadata(db, name):
    row = db.execute('SELECT value FROM metadata WHERE name = ?', (name,)).fetchone()
    return row[0] if row else None


def freeze_metadata(db, fields):
    with db:
        for name, value in fields.items():
            value = str(value)
            existing = metadata(db, name)
            if existing is not None and existing != value:
                raise ValueError(f'Resuming would change frozen setting: {name}')
            db.execute('INSERT OR IGNORE INTO metadata VALUES (?, ?)', (name, value))


def ledger_spend(db):
    return db.execute('SELECT COALESCE(SUM(charged_units), 0) FROM attempts').fetchone()[0]


def prior_spend(root, prior, stack):
    if prior is None:
        return 0
    if root == prior or not (prior / 'attempts.sqlite').is_file():
        raise ValueError('Prior run must have a separate persistent ledger')
    acquire_lock(prior, stack)
    db = open_ledger(prior / 'attempts.sqlite', stack)
    summary_path = prior / 'execution_summary.json'
    if not summary_path.is_file():
        raise ValueError('Prior run needs an execution summary')
    summary = json.loads(summary_path.read_bytes())
    if (summary.get('mode') != 'pilot' or summary.get('request_count') != 200
            or summary.get('attempt_count') != 200 or summary.get('resolved_count') != 200
            or summary.get('success_count', 0) == 0):
        raise ValueError('Prior run must be a resolved 200-attempt pilot with billable results')
    freeze_metadata(db, {'successor': root.as_posix()})
    return ledger_spend(db)


def recover_pending(db):
    with db:
        db.execute(
            """UPDATE attempts SET status='interrupted_unknown', result=?
               WHERE status='pending'""", (json.dumps({'status': 'interrupted_unknown'}),)
        )


def measured_usage(result):
    usage = result.get('usage')
    if not isinstance(usage, dict):
        return None
    prompt = usage.get('prompt_tokens')
    output = usage.get('completion_tokens')
    if type(prompt) is int and type(output) is int and prompt >= 0 and output >= 0:
        return prompt, output
    return None


def book_response(result):
    actual_usage = measured_usage(result)
    if actual_usage is None:
        return RESERVED, False, result.get('status') == 'ok'
    prompt, output = actual_usage
    if prompt <= INPUT_TIER_LIMIT:
        charged = prompt * PRICE_INPUT + output * PRICE_OUTPUT
    elif prompt <= 256_000:
        charged = prompt * 6 + output * 24
    else:
        charged = prompt * 12 + output * 48
    return charged, True, prompt > INPUT_TIER_LIMIT or output > OUTPUT_CAP


def summarize_response(result):
    fields = (
        'status', 'http_status', 'elapsed_ms', 'content', 'usage', 'request_id',
        'finish_reason', 'model', 'error_code', 'raw_response',
    )
    return {name: result[name] for name in fields if name in result}


def worker(settings, messages):
    try:
        return summarize_response(send_request(settings, messages))
    except Exception:
        # External calls might have been sent before the error. Keep the reserve;
        # exception details could contain a credential or provider request data.
        return {'status': 'worker_error'}


def critical_failure(result):
    error = str(result.get('error_code') or '').lower()
    return (result.get('http_status') in HARD_HTTP
            or any(mark in error for mark in ('invalid_api_key', 'payment', 'arrear',
                                               'quotaexhausted', 'quota_exhausted', 'insufficient_quota')))


def can_retry(result):
    return not result.get('validation_failed') and (
        result.get('status') in {'transport_error', 'invalid_response'} or result.get('http_status') in RETRY_HTTP
    )


def latest_attempts(db, max_attempts):
    submitted, retry_ids = {}, set()
    for item_id, attempt, result in db.execute("""
        SELECT a.id, a.attempt, a.result FROM attempts a
        JOIN (SELECT id, MAX(attempt) AS attempt FROM attempts GROUP BY id) latest
        ON a.id=latest.id AND a.attempt=latest.attempt
    """):
        submitted[item_id] = attempt
        if attempt < max_attempts and result and can_retry(json.loads(result)):
            retry_ids.add(item_id)
    return submitted, retry_ids


def export_results(root, db, count, budget, prior, reason, plan):
    response_temp = root / 'responses.jsonl.tmp'
    with response_temp.open('w', encoding='utf-8', newline='\n') as handle:
        rows = db.execute("""
            SELECT a.id, a.attempt, a.status, a.charged_units, a.result
            FROM attempts a
            JOIN (SELECT id, MAX(attempt) AS attempt FROM attempts GROUP BY id) latest
            ON a.id=latest.id AND a.attempt=latest.attempt
            ORDER BY a.position
        """)
        resolved = successful = 0
        for item_id, attempt, status, charged, result in rows:
            info = json.loads(result) if result else {}
            info.update(id=item_id, attempt=attempt, status=status, charged_units=charged)
            handle.write(json.dumps(info, ensure_ascii=False, allow_nan=False) + '\n')
            resolved += 1
            successful += status == 'ok'
    response_temp.replace(root / 'responses.jsonl')

    attempts, usage_known, charged, unknown = db.execute("""
        SELECT COUNT(*), COALESCE(SUM(proven_usage), 0), COALESCE(SUM(charged_units), 0),
               COALESCE(SUM(CASE WHEN proven_usage=0 THEN charged_units ELSE 0 END), 0)
        FROM attempts
    """).fetchone()
    result_hash = sha256()
    with (root / 'responses.jsonl').open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            result_hash.update(block)
    summary = {
        'state': 'complete' if resolved == successful == count and reason is None else 'incomplete',
        'mode': plan.get('mode'),
        'model': MODEL,
        'requests_sha256': plan['requests_sha256'],
        'responses_sha256': result_hash.hexdigest(),
        'request_count': count,
        'attempt_count': attempts,
        'resolved_count': resolved,
        'success_count': successful,
        'attempts_with_provider_usage': usage_known,
        'confirmed_usage_cny': cost_string(charged - unknown),
        'reserved_unknown_cny': cost_string(unknown),
        'this_run_spend_upper_cny': cost_string(charged),
        'prior_spend_upper_cny': cost_string(prior),
        'spend_upper_cny': cost_string(charged + prior),
        'budget_cny': cost_string(budget),
        'stop_reason': reason,
    }
    summary_temp = root / 'execution_summary.json.tmp'
    summary_temp.write_text(json.dumps(summary, indent=2, allow_nan=False) + '\n', encoding='utf-8')
    summary_temp.replace(root / 'execution_summary.json')
    print(json.dumps(summary, ensure_ascii=False), flush=True)
    return 0 if summary['state'] == 'complete' else 1


def schedule(root, db, settings, args, plan, prior):
    submitted, retry_ids = latest_attempts(db, args.max_attempts_per_item)
    charged = ledger_spend(db) + prior
    resolved = len(submitted)
    attempts_done = 0
    total_count = plan['request_count']
    first = (entry for entry in sequential_requests(root)
             if entry[1] not in submitted or entry[1] in retry_ids)
    retries = deque()
    ready = None
    inflight = {}
    first_exhausted = False
    stop_reason = None
    active_workers = args.workers
    defer_until = 0.0
    throttle_windows = 0
    healthy = 0
    consecutive_transport = 0
    dispatch_credit = args.workers
    credit_time = monotonic()
    checkpoint = 50 if plan.get('mode') == 'pilot' else 2_000
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        while True:
            now = monotonic()
            dispatch_credit = min(args.workers, dispatch_credit + (now - credit_time) * MAX_REQUESTS_PER_SECOND)
            credit_time = now
            booked = []
            while (stop_reason is None and len(inflight) + len(booked) < active_workers
                   and now >= defer_until and dispatch_credit >= 1):
                if ready is None:
                    if retries:
                        ready = retries.popleft()
                    elif not first_exhausted:
                        ready = next(first, None)
                        first_exhausted = ready is None
                if ready is None or charged + RESERVED > args.budget_cny:
                    break
                idx, item_id, messages = ready
                attempt = submitted.get(item_id, 0) + 1
                submitted[item_id] = attempt
                booked.append((idx, item_id, messages, attempt))
                charged += RESERVED
                dispatch_credit -= 1
                ready = None
            if booked:
                with db:
                    db.executemany(
                        "INSERT INTO attempts VALUES (?, ?, ?, 'pending', ?, 0, NULL)",
                        [(i, a, x, RESERVED) for x, i, _, a in booked],
                    )
                for idx, item_id, messages, attempt in booked:
                    future = pool.submit(worker, settings, messages)
                    inflight[future] = (idx, item_id, messages, attempt)
            if not inflight:
                if stop_reason is None and monotonic() < defer_until:
                    sleep(min(1.0, max(0, defer_until - monotonic())))
                    continue
                if stop_reason is None and dispatch_credit < 1 and (ready is not None or not first_exhausted or retries):
                    sleep((1 - dispatch_credit) / MAX_REQUESTS_PER_SECOND)
                    continue
                if ready is not None and stop_reason is None:
                    stop_reason = 'budget_reservation_limit'
                break
            finished, _ = wait(inflight, return_when=FIRST_COMPLETED)
            updates = []
            for future in finished:
                idx, item_id, messages, attempt = inflight.pop(future)
                result = future.result()
                booked_cost, has_usage, anomalous = book_response(result)
                charged += booked_cost - RESERVED
                if anomalous or (result.get('status') == 'ok' and result.get('model') != MODEL):
                    result['status'] = 'invalid_response'
                    result['validation_failed'] = True
                    stop_reason = stop_reason or 'unexpected_model_or_usage'
                if critical_failure(result):
                    stop_reason = stop_reason or 'provider_rejected_request'
                if charged > args.budget_cny:
                    stop_reason = stop_reason or 'provider_usage_exceeded_reservation'
                if result.get('http_status') == 429 and monotonic() >= defer_until:
                    # All responses in this throttle window share one backoff;
                    # they must not each create more immediate requests.
                    throttle_windows += 1
                    healthy = 0
                    active_workers = max(1, active_workers // 2)
                    if throttle_windows >= 6:
                        stop_reason = stop_reason or 'persistent_provider_throttling'
                    else:
                        defer_until = monotonic() + min(20, 2 ** throttle_windows)
                        print(f'Provider throttled requests; pausing and reducing active workers to {active_workers}.',
                              flush=True)
                if result['status'] == 'ok':
                    healthy += 1
                    consecutive_transport = 0
                    if healthy >= max(100, 10 * active_workers):
                        active_workers = min(args.workers, active_workers + 4)
                        throttle_windows = 0
                        healthy = 0
                elif result['status'] in {'transport_error', 'worker_error'} or result.get('http_status') in {500, 502, 503, 504}:
                    consecutive_transport += 1
                    if consecutive_transport >= 12:
                        stop_reason = stop_reason or 'persistent_transport_failure'
                if stop_reason is None and attempt < args.max_attempts_per_item and can_retry(result):
                    retries.append((idx, item_id, messages))
                updates.append((result['status'], booked_cost, int(has_usage),
                                json.dumps(result, ensure_ascii=False, allow_nan=False), item_id, attempt))
            with db:
                db.executemany(
                    'UPDATE attempts SET status=?, charged_units=?, proven_usage=?, result=? WHERE id=? AND attempt=?',
                    updates,
                )
            attempts_done += len(updates)
            if attempts_done // checkpoint > (attempts_done - len(updates)) // checkpoint:
                print(f'Attempts completed in this session: {attempts_done} | '
                      f'logical grid: {total_count} | charged plus reserves: ¥{cost_string(charged)}', flush=True)
    if attempts_done == 0 and resolved < total_count and stop_reason is None:
        stop_reason = 'unresolved_prior_attempts'
    return stop_reason


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, default=Path('.env'))
    parser.add_argument('--budget-cny', type=budget_value, default=budget_value('20'))
    parser.add_argument('--workers', type=int, default=16)
    parser.add_argument('--prior-run', type=Path)
    parser.add_argument('--max-attempts-per-item', type=int, choices=(1, 2, 3), default=1)
    args = parser.parse_args()
    if not 1 <= args.workers <= 128:
        parser.error('workers must be between 1 and 128')

    root = args.run.resolve()
    try:
        plan = validate_plan(root)
        if plan.get('mode') == 'pilot' and (args.max_attempts_per_item != 1 or args.prior_run):
            raise ValueError('Pilot execution permits only one attempt per cell and no prior run')
        settings = load_settings(args.env_file)
        with ExitStack() as stack:
            acquire_lock(root, stack)
            prior_root = args.prior_run.resolve() if args.prior_run else None
            prior = prior_spend(root, prior_root, stack)
            db = open_ledger(root / 'attempts.sqlite', stack)
            freeze_metadata(db, {
                'requests_sha256': plan['requests_sha256'], 'budget_units': args.budget_cny,
                'max_attempts': args.max_attempts_per_item, 'prior_run': prior_root or '', 'model': MODEL,
            })
            recover_pending(db)
            reason = schedule(root, db, settings, args, plan, prior)
            return export_results(root, db, plan['request_count'], args.budget_cny, prior, reason, plan)
    except ConfigurationError:
        print('The local Hong Kong API settings could not be loaded.', file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError) as error:
        # File and schema mistakes happen before external calls. Never show key/config details.
        if isinstance(error, (OSError, KeyError, json.JSONDecodeError)):
            print(f'Invalid local run files: {type(error).__name__}', file=sys.stderr)
        else:
            print(str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
