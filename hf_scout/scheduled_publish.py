"""Publish an eligible daily slot once, regardless of the scheduling provider."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone

from .config import ROOT, load_env
from .content import summarize
from .pipeline import run_cycle
from .telegram import check_channel

SLOTS = {1: (6, 17), 2: (9, 43), 3: (13, 23), 4: (15, 47), 5: (17, 29)}
TEHRAN = timezone(timedelta(hours=3, minutes=30))


def resolve_slot(source, slot, scheduled_at, cron, now):
    if source == 'github':
        matches = [number for number, (hour, minute) in SLOTS.items()
                   if cron == f'{minute} {hour} * * *']
        if not matches:
            raise ValueError('Unknown GitHub publishing schedule.')
        slot = matches[0]
        hour, minute = SLOTS[slot]
        scheduled = now.astimezone(timezone.utc).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if scheduled > now:
            scheduled -= timedelta(days=1)
    elif source == 'cloudflare':
        slot = int(slot)
        scheduled = datetime.fromisoformat(scheduled_at.replace('Z', '+00:00'))
        if slot not in SLOTS or scheduled.tzinfo is None:
            raise ValueError('Invalid slot or timestamp without timezone.')
        scheduled = scheduled.astimezone(timezone.utc)
        if (scheduled.hour, scheduled.minute) != SLOTS[slot] or scheduled.second or scheduled.microsecond:
            raise ValueError('Timestamp does not match the publishing slot.')
    else:
        raise ValueError('Unknown scheduler source.')
    age = (now - scheduled).total_seconds()
    if age < 0 or age > 3600:
        raise ValueError('Publishing slot is in the future or over one hour late.')
    return slot, scheduled.astimezone(TEHRAN).date().isoformat()


def publish_slot(db, channel, day, slot, root, summarizer):
    db.execute('CREATE TABLE IF NOT EXISTS scheduled_posts (channel TEXT, day TEXT, slot INTEGER, status TEXT, message_id INTEGER, PRIMARY KEY(channel, day, slot))')
    row = db.execute('SELECT status FROM scheduled_posts WHERE channel=? AND day=? AND slot=?', (channel, day, slot)).fetchone()
    if row:
        print(f'Skipped slot {day}/{slot}: already {row[0]}.', flush=True)
        return
    # Prepare first; a failed model lookup does not consume the daily slot.
    run_cycle(db, True, root, summarizer)
    with db:
        inserted = db.execute('INSERT OR IGNORE INTO scheduled_posts VALUES (?,?,?,?,?)',
                              (channel, day, slot, 'pending', None)).rowcount
    if not inserted:
        print('Slot was claimed by another execution; skipped.', flush=True)
        return
    # An ambiguous send remains pending and must be checked, not auto-retried.
    message = run_cycle(db, False, root, summarizer)
    with db:
        db.execute('UPDATE scheduled_posts SET status=?,message_id=? WHERE channel=? AND day=? AND slot=?',
                   ('sent', message['message_id'], channel, day, slot))
    print(f'Completed daily slot {day}/{slot}.', flush=True)


def main():
    load_env()
    source = os.getenv('HF_SCOUT_TRIGGER_SOURCE', '')
    provider = os.getenv('HF_SCOUT_SCHEDULER', 'github') or 'github'
    if os.getenv('HF_SCOUT_PUBLISH') != 'true' or source != provider:
        print('Publishing is disabled or this scheduler is inactive.', flush=True)
        return
    daily = int(os.getenv('HF_SCOUT_DAILY_POSTS', '4') or '4')
    if daily not in (3, 4, 5):
        raise ValueError('HF_SCOUT_DAILY_POSTS must be 3, 4, or 5.')
    slot, day = resolve_slot(source, os.getenv('HF_SCOUT_SLOT', ''),
                             os.getenv('HF_SCOUT_SCHEDULED_AT', ''),
                             os.getenv('HF_SCOUT_CRON', ''), datetime.now(timezone.utc))
    if slot > daily:
        print(f'Skipped slot {slot}: daily limit is {daily}.', flush=True)
        return
    check_channel()
    (ROOT / 'data').mkdir(exist_ok=True)
    with closing(sqlite3.connect(ROOT / 'data' / 'posts.db')) as db:
        db.execute('CREATE TABLE IF NOT EXISTS posts (channel TEXT, model TEXT, status TEXT, message_id INTEGER, PRIMARY KEY(channel, model))')
        publish_slot(db, os.environ['TELEGRAM_CHAT_ID'], day, slot, ROOT, summarize)


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print(f'Scheduled publishing failed: {type(error).__name__}: {error}', flush=True)
        raise SystemExit(1)
