import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from hf_scout.timed_test import TEST_CHANNEL, main, targets


class TimedTestTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 18, 7, 44, tzinfo=timezone.utc)
        # Simulated delivery receipts must not look like real sends in CI logs.
        printer = patch('builtins.print')
        printer.start()
        self.addCleanup(printer.stop)

    def test_tehran_times_match_utc(self):
        result = targets('2026-11-18T11:15:00+03:30,2026-11-18T11:20:00+03:30', self.now)
        self.assertEqual(result[0], self.now + timedelta(minutes=1))
        self.assertEqual(result[1], self.now + timedelta(minutes=6))

    def test_rejects_ambiguous_expired_or_unbounded_times(self):
        for value in (
            '2026-11-18T11:15:00,2026-11-18T11:20:00',
            '2026-11-18T11:15:00+03:30',
            '2026-11-18T11:20:00+03:30,2026-11-18T11:15:00+03:30',
            '2026-11-17T11:15:00+03:30,2026-11-17T11:20:00+03:30',
            '2026-11-19T11:15:00+03:30,2026-11-19T11:20:00+03:30',
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                targets(value, self.now)

    def test_production_channel_is_rejected_before_network_access(self):
        with patch('hf_scout.timed_test.load_env'), patch.dict(os.environ, {'TELEGRAM_CHAT_ID': '@production'}), patch('hf_scout.timed_test.check_channel') as check:
            with self.assertRaises(RuntimeError):
                main()
            check.assert_not_called()

    def test_prepares_then_waits_and_sends_exactly_twice(self):
        clock = [self.now]
        calls = []

        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return clock[0].astimezone(tz or timezone.utc)

        def sleep(seconds):
            clock[0] += timedelta(seconds=seconds)

        def cycle(db, preview, root, summarize):
            calls.append((preview, clock[0]))
            if not preview:
                return {'message_id': len(calls), 'date': int(clock[0].timestamp())}

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            env = {'TELEGRAM_CHAT_ID': TEST_CHANNEL, 'HF_SCOUT_TEST_TIMES': '2026-11-18T11:15:00+03:30,2026-11-18T11:20:00+03:30'}
            with patch('hf_scout.timed_test.ROOT', root), patch('hf_scout.timed_test.load_env'), patch.dict(os.environ, env), patch('hf_scout.timed_test.check_channel'), patch('hf_scout.timed_test.datetime', Clock), patch('hf_scout.timed_test.time.sleep', side_effect=sleep), patch('hf_scout.timed_test.run_cycle', side_effect=cycle):
                main()
            self.assertEqual([preview for preview, _ in calls], [True, False, True, False])
            self.assertEqual(calls[1][1], self.now + timedelta(minutes=1))
            self.assertEqual(calls[3][1], self.now + timedelta(minutes=6))
            receipts = json.loads((root / 'data' / 'test-receipts.json').read_text())
            self.assertEqual(len(receipts), 2)
            self.assertEqual(receipts[1]['sent_at'], '2026-11-18T11:20:00+03:30')

    def test_failure_does_not_send_or_retry_a_second_post(self):
        with tempfile.TemporaryDirectory() as directory:
            env = {'TELEGRAM_CHAT_ID': TEST_CHANNEL, 'HF_SCOUT_TEST_TIMES': ''}
            with patch('hf_scout.timed_test.ROOT', Path(directory)), patch('hf_scout.timed_test.load_env'), patch.dict(os.environ, env), patch('hf_scout.timed_test.check_channel'), patch('hf_scout.timed_test.run_cycle', side_effect=[None, RuntimeError('delivery uncertain')]) as cycle:
                with self.assertRaises(RuntimeError):
                    main()
                self.assertEqual(cycle.call_count, 2)


if __name__ == '__main__':
    unittest.main()
