import argparse
import os
import sqlite3
import time
from .config import ROOT, load_env
from .content import summarize
from .pipeline import run_cycle
from .telegram import telegram, check_channel

def cycle(db, preview):
    run_cycle(db, preview, ROOT, summarize)

def main():
    load_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='Check Telegram channel permissions without publishing')
    parser.add_argument('--preview', action='store_true')
    parser.add_argument('--refresh', action='store_true', help='Generate a fresh preview instead of reusing the stored draft')
    parser.add_argument('--watch', action='store_true')
    parser.add_argument('--interval', type=int, default=3600, help='Legacy option; watch now uses one persisted random daily slot')
    args = parser.parse_args()
    if args.refresh and not args.preview:
        parser.error('--refresh requires --preview')
    if args.preview and args.watch:
        parser.error('--preview and --watch cannot be combined')
    if args.interval < 30:
        parser.error('--interval must be at least 30 seconds')
    if args.check:
        check_channel()
        return
    required = ['GROQ_API_KEY']
    if not args.preview:
        required += ['TELEGRAM_BOT_TOKEN', 'TELEGRAM_CHAT_ID']
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        parser.exit(1, 'Set these in .env: ' + ', '.join(missing) + '\n')
    (ROOT / 'data').mkdir(exist_ok=True)
    with sqlite3.connect(ROOT / 'data' / 'posts.db') as db:
        db.execute('CREATE TABLE IF NOT EXISTS posts (channel TEXT, model TEXT, status TEXT, message_id INTEGER, PRIMARY KEY(channel, model))')
        if not args.preview:
            telegram('getMe', {})
            telegram('getChat', {'chat_id': os.environ['TELEGRAM_CHAT_ID']})
        if args.refresh:
            (ROOT / 'data' / 'draft.json').unlink(missing_ok=True)
        while True:
            if args.watch and not args.preview:
                from .schedule import due
                ready, day = due(db)
                if not ready:
                    time.sleep(30)
                    continue
            cycle(db, args.preview)
            if args.watch and not args.preview:
                with db:
                    db.execute('UPDATE schedule SET done=1 WHERE day=?', (day,))
            if not args.watch:
                break
            time.sleep(30)

def entrypoint():
    try:
        main()
    except KeyboardInterrupt:
        print('Stopped.')
    except RuntimeError as error:
        print(str(error))
        raise SystemExit(1)
    except Exception as error:
        print('Run failed (' + type(error).__name__ + '). Check network and configuration. Delivery history: data/posts.db')
        raise SystemExit(1)

