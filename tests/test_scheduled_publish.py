import os
import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from hf_scout.scheduled_publish import main, publish_slot, resolve_slot


class ScheduledPublishingTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 18, 9, 44, tzinfo=timezone.utc)
        printer = patch('builtins.print')
        printer.start()
        self.addCleanup(printer.stop)

    def test_both_providers_resolve_to_the_same_slot(self):
        expected = (2, '2026-11-18')
        self.assertEqual(resolve_slot('github', '', '', '43 9 * * *', self.now), expected)
        self.assertEqual(resolve_slot('cloudflare', '2', '2026-11-18T13:13:00+03:30', '', self.now), expected)

    def test_rejects_old_future_wrong_or_naive_timestamps(self):
        for slot, at in [('2', '2026-11-17T09:43:00Z'), ('2', '2026-11-18T09:42:00Z'),
                         ('2', '2026-11-18T09:43:00'), ('3', '2026-11-18T13:23:00Z'),
                         ('9', '2026-11-18T09:43:00Z')]:
            with self.subTest(at=at), self.assertRaises(ValueError):
                resolve_slot('cloudflare', slot, at, '', self.now)
        with self.assertRaises(ValueError):
            resolve_slot('github', '', '', '43 9 * * *', self.now + timedelta(hours=2))

    def test_disabled_or_inactive_provider_cannot_send(self):
        for provider, enabled in [('github', 'true'), ('cloudflare', 'false')]:
            env = {'HF_SCOUT_TRIGGER_SOURCE': 'cloudflare', 'HF_SCOUT_SCHEDULER': provider, 'HF_SCOUT_PUBLISH': enabled}
            with patch('hf_scout.scheduled_publish.load_env'), patch.dict(os.environ, env), patch('hf_scout.scheduled_publish.check_channel') as check:
                main()
                check.assert_not_called()

    def test_repeated_slot_sends_only_once(self):
        with sqlite3.connect(':memory:') as db, patch('hf_scout.scheduled_publish.run_cycle', side_effect=[None, {'message_id': 42}]) as cycle:
            publish_slot(db, '@test', '2026-11-18', 2, Path('.'), None)
            publish_slot(db, '@test', '2026-11-18', 2, Path('.'), None)
            self.assertEqual(cycle.call_count, 2)
            self.assertEqual(db.execute('SELECT status,message_id FROM scheduled_posts').fetchone(), ('sent', 42))

    def test_uncertain_send_is_not_retried(self):
        with sqlite3.connect(':memory:') as db, patch('hf_scout.scheduled_publish.run_cycle', side_effect=[None, RuntimeError('uncertain delivery')]) as cycle:
            with self.assertRaises(RuntimeError):
                publish_slot(db, '@test', '2026-11-18', 2, Path('.'), None)
            publish_slot(db, '@test', '2026-11-18', 2, Path('.'), None)
            self.assertEqual(cycle.call_count, 2)
            self.assertEqual(db.execute('SELECT status FROM scheduled_posts').fetchone()[0], 'pending')

    def test_preparation_failure_does_not_reserve_the_slot(self):
        with sqlite3.connect(':memory:') as db, patch('hf_scout.scheduled_publish.run_cycle', side_effect=RuntimeError('no candidates')):
            with self.assertRaises(RuntimeError):
                publish_slot(db, '@test', '2026-11-18', 2, Path('.'), None)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM scheduled_posts').fetchone()[0], 0)
