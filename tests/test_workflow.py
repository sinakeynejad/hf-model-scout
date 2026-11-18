import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from hf_scout.pipeline import run_cycle
from hf_scout.schedule import due


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        printer = patch('builtins.print')
        printer.start()
        self.addCleanup(printer.stop)

    def test_saved_draft_and_delivery_history(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'data').mkdir()
            draft = {'channel': '@test', 'id': 'org/model', 'category': 'image-to-text',
                     'text': 'Exact approved text', 'photo': 'model.png'}
            path = root / 'data' / 'draft.json'
            path.write_text(json.dumps(draft), encoding='utf-8')
            db = sqlite3.connect(':memory:')
            db.execute('CREATE TABLE posts(channel,model,status,message_id,PRIMARY KEY(channel,model))')
            with patch.dict(os.environ, {'TELEGRAM_CHAT_ID': '@test'}),                  patch('hf_scout.pipeline.prepare') as prepare,                  patch('hf_scout.pipeline.send_photo', return_value={'message_id': 7}) as send:
                run_cycle(db, True, root, None)
                send.assert_not_called()
                run_cycle(db, False, root, None)
                prepare.assert_not_called()
                send.assert_called_once_with(draft)
                self.assertEqual(db.execute('SELECT status,message_id FROM posts').fetchone(), ('sent', 7))
                self.assertFalse(path.exists())
            db.close()

    def test_schedule_survives_repeated_checks(self):
        db = sqlite3.connect(':memory:')
        due(db)
        before = db.execute('SELECT * FROM schedule').fetchall()
        due(db)
        self.assertEqual(before, db.execute('SELECT * FROM schedule').fetchall())
        db.close()


if __name__ == '__main__':
    unittest.main()
