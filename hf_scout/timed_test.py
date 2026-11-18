"""Send exactly two test-channel posts at explicit, timezone-aware times."""

import json
import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone

from .config import ROOT, load_env
from .content import summarize
from .pipeline import run_cycle
from .telegram import check_channel

TEHRAN = timezone(timedelta(hours=3, minutes=30))
TEST_CHANNEL = '@sina_hf_test'


def targets(value, now):
    if not value.strip():
        return [now, None]
    result = [datetime.fromisoformat(part.strip()) for part in value.split(',')]
    if len(result) != 2 or any(item.tzinfo is None for item in result):
        raise ValueError('Provide exactly two ISO timestamps with timezone offsets.')
    if result[1] <= result[0]:
        raise ValueError('The second post must be later than the first.')
    if any((now - item).total_seconds() > 900 for item in result):
        raise ValueError('Test times are over 15 minutes old; choose new times.')
    if (result[1] - now).total_seconds() > 1200:
        raise ValueError('Test times must be within the next 20 minutes.')
    return result


def main():
    load_env()
    if os.environ.get('TELEGRAM_CHAT_ID') != TEST_CHANNEL:
        raise RuntimeError('Timed smoke tests only publish to ' + TEST_CHANNEL)
    planned = targets(os.getenv('HF_SCOUT_TEST_TIMES', ''), datetime.now(timezone.utc))
    check_channel()
    (ROOT / 'data').mkdir(exist_ok=True)
    receipts = []
    with closing(sqlite3.connect(ROOT / 'data' / 'posts.db')) as db:
        db.execute('CREATE TABLE IF NOT EXISTS posts (channel TEXT, model TEXT, status TEXT, message_id INTEGER, PRIMARY KEY(channel, model))')
        for number, target in enumerate(planned, 1):
            if target is None:
                target = datetime.now(timezone.utc) + timedelta(seconds=180)
            print(f'Post {number}/2 target: {target.astimezone(TEHRAN).isoformat()}', flush=True)
            run_cycle(db, True, ROOT, summarize)
            while True:
                remaining = (target - datetime.now(timezone.utc)).total_seconds()
                if remaining <= 0:
                    break
                print(f'Prepared. Waiting {remaining:.0f}s for post {number}/2.', flush=True)
                time.sleep(min(remaining, 30))
            late = (datetime.now(timezone.utc) - target).total_seconds()
            if late > 5:
                print(f'Runner/preparation delay: {late:.0f}s; sending now.', flush=True)
            message = run_cycle(db, False, ROOT, summarize)
            sent = datetime.fromtimestamp(message['date'], TEHRAN)
            receipt = {'post': number, 'target': target.astimezone(TEHRAN).isoformat(),
                       'sent_at': sent.isoformat(), 'message_id': message['message_id'],
                       'url': f'https://t.me/{TEST_CHANNEL.lstrip("@")}/{message["message_id"]}'}
            receipts.append(receipt)
            (ROOT / 'data' / 'test-receipts.json').write_text(json.dumps(receipts, indent=2), encoding='utf-8')
            print('DELIVERED ' + json.dumps(receipt), flush=True)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Timed test failed: {type(error).__name__}: {error}', flush=True)
        raise SystemExit(1)
