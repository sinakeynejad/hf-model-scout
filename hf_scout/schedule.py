import random
from datetime import datetime, timedelta, timezone

TEHRAN = timezone(timedelta(hours=3, minutes=30))

def due(db):
    db.execute('CREATE TABLE IF NOT EXISTS schedule(day TEXT PRIMARY KEY, at TEXT, done INTEGER DEFAULT 0)')
    now = datetime.now(TEHRAN)
    day = now.date().isoformat()
    row = db.execute('SELECT at,done FROM schedule WHERE day=?', (day,)).fetchone()
    if not row:
        hour = random.choice([12,13,19,20,21])
        at = now.replace(hour=hour,minute=random.randrange(60),second=0,microsecond=0)
        with db:
            db.execute('INSERT INTO schedule(day,at) VALUES (?,?)', (day,at.isoformat()))
        row = (at.isoformat(),0)
    return not row[1] and now >= datetime.fromisoformat(row[0]), day
