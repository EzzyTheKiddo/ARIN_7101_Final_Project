"""Budget and resume regressions for the Qwen executor. No API access."""

from argparse import Namespace
from contextlib import ExitStack, closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from run_qwen_experiment import (
    MODEL, RESERVED, book_response, latest_attempts, open_ledger,
    recover_pending, schedule, validate_plan,
)


class BudgetRunnerTests(unittest.TestCase):
    def test_request_grid_hash_and_limit_are_checked(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            plan = self.write_grid(root)
            self.assertEqual(validate_plan(root), plan)
            request_path = root / 'requests.jsonl'
            request_path.write_bytes(request_path.read_bytes().replace(b'Question 0', b'Question X'))
            with self.assertRaisesRegex(ValueError, 'frozen plan'):
                validate_plan(root)

    def test_booked_before_send_and_stop_at_budget(self):
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            root = Path(temp)
            plan = self.write_grid(root)
            ledger_path = root / 'attempts.sqlite'
            db = open_ledger(ledger_path, stack)
            seen = []

            def check_booking(_settings, _messages):
                with closing(sqlite3.connect(ledger_path)) as read:
                    booking = read.execute('SELECT id,status,charged_units FROM attempts').fetchone()
                seen.append(booking)
                return {'status': 'ok', 'model': MODEL, 'usage': {'prompt_tokens': 10, 'completion_tokens': 1}}

            config = Namespace(workers=2, budget_cny=RESERVED + 1, max_attempts_per_item=1)
            with patch('run_qwen_experiment.worker', side_effect=check_booking):
                result = schedule(root, db, object(), config, plan, 0)
            self.assertEqual(seen, [('item-0', 'pending', RESERVED)])
            self.assertEqual(result, 'budget_reservation_limit')
            self.assertEqual(db.execute('SELECT charged_units FROM attempts').fetchone(), (28,))

    def test_unknown_crash_is_retained_and_not_automatically_retried(self):
        with tempfile.TemporaryDirectory() as temp, ExitStack() as stack:
            db = open_ledger(Path(temp) / 'attempts.sqlite', stack)
            db.execute("INSERT INTO attempts VALUES ('x',1,0,'pending',?,0,NULL)", (RESERVED,))
            db.commit()
            recover_pending(db)
            self.assertEqual(latest_attempts(db, 3), ({'x': 1}, set()))
            self.assertEqual(db.execute('SELECT charged_units FROM attempts').fetchone(), (RESERVED,))

    def test_no_usage_remains_reserved(self):
        self.assertEqual(book_response({'status': 'transport_error'}), (RESERVED, False, False))
        self.assertEqual(book_response({'status': 'ok'}), (RESERVED, False, True))
        self.assertEqual(book_response({'status': 'ok', 'usage': {
            'prompt_tokens': 10, 'completion_tokens': 1
        }}), (28, True, False))

    @staticmethod
    def write_grid(root):
        rows = []
        for index in range(3):
            rows.append({'id': f'item-{index}', 'messages': [
                {'role': 'system', 'content': 'Return JSON.'},
                {'role': 'user', 'content': f'Question {index}'},
            ]})
        data = ''.join(json.dumps(row) + '\n' for row in rows).encode()
        (root / 'requests.jsonl').write_bytes(data)
        plan = {'mode': 'full', 'request_count': len(rows), 'requests_sha256': sha256(data).hexdigest()}
        (root / 'plan.json').write_text(json.dumps(plan), encoding='utf-8')
        return plan


if __name__ == '__main__':
    unittest.main()
