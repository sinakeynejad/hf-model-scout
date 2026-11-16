import json
import math
import os
import re
from urllib.parse import quote
from .discovery import API, TASKS, candidates
from .http import fetch
from .screenshots import capture_page
from .telegram import send_photo

def prepare(db, channel, root, summarize):
    ranked = []
    for model in candidates(db, channel):
        try:
            card = fetch(API + '/' + quote(model['id'], safe='/') + '/raw/main/README.md')
        except Exception:
            continue
        if len(card.strip()) < 500:
            continue
        reasons = []
        score = 0
        for pattern, points, label in [
            (r'usage|how to use|quickstart', 25, 'usage instructions'),
            (r'```python|```bash', 20, 'code example'),
            (r'https://huggingface.co/spaces/', 20, 'linked demo'),
            (r'limitations|evaluation|benchmark', 10, 'evaluation or limitations'),
            (r'persian|farsi', 10, 'mentions Persian'),
        ]:
            if re.search(pattern, card, re.I):
                score += points
                reasons.append(label)
        score += min(5, math.log10(1 + model.get('downloads', 0)))
        if score >= 35:
            ranked.append((score, model, card, reasons))
    (root/'data'/'selection.json').write_text(json.dumps([
        {'id': m['id'], 'score': score, 'reasons': reasons} for score,m,card,reasons in ranked
    ], ensure_ascii=False, indent=2), encoding='utf-8')
    if not ranked:
        raise RuntimeError('No sufficiently documented candidates found. Run discovery again.')
    score, model, card, reasons = max(ranked, key=lambda row: row[0])
    print('Selected ' + model['id'], flush=True)
    text = summarize(model, card)
    text += '\n\n🤗 ' + API + '/' + model['id'] + '\n#' + TASKS[model['pipeline_tag']]
    if len(text.encode('utf-16-le')) // 2 > 1024:
        raise RuntimeError('Draft exceeds Telegram photo caption limit. Retry preview.')
    photo = root/'data'/'preview.png'
    capture_page(API + '/' + model['id'], photo)
    draft = {'id':model['id'], 'category':model['pipeline_tag'], 'text':text, 'photo':str(photo), 'channel':channel}
    (root/'data'/'draft.json').write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding='utf-8')
    (root/'data'/'preview.txt').write_text(text, encoding='utf-8')
    return draft

def run_cycle(db, preview, root, summarize):
    channel = os.environ.get('TELEGRAM_CHAT_ID', 'preview')
    db.execute('CREATE TABLE IF NOT EXISTS editions(channel TEXT, model TEXT, category TEXT, PRIMARY KEY(channel,model))')
    path = root/'data'/'draft.json'
    draft = json.loads(path.read_text(encoding='utf-8')) if path.exists() else None
    if draft and (draft['channel'] != channel or db.execute('SELECT 1 FROM posts WHERE channel=? AND model=?', (channel,draft['id'])).fetchone()):
        draft = None
    if not draft:
        draft = prepare(db, channel, root, summarize)
    if preview:
        print('Saved draft: data/preview.txt and data/preview.png')
        return
    with db:
        db.execute('INSERT INTO posts VALUES (?,?,?,?)', (channel,draft['id'],'pending',None))
    message = send_photo(draft)
    with db:
        db.execute('UPDATE posts SET status=?,message_id=? WHERE channel=? AND model=?', ('sent',message['message_id'],channel,draft['id']))
        db.execute('INSERT OR IGNORE INTO editions VALUES (?,?,?)', (channel,draft['id'],draft['category']))
    path.unlink(missing_ok=True)
    print('Published photo and caption: ' + draft['id'])
