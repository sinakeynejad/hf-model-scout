import hashlib
import json
import os
import time
from urllib.error import URLError
from urllib.request import Request, urlopen
from .http import post

def telegram(method, payload):
    for attempt in range(3):
        try:
            result = post('https://api.telegram.org/bot' + os.environ['TELEGRAM_BOT_TOKEN'] + '/' + method, payload)
            break
        except (URLError, TimeoutError):
            if attempt == 2 or method not in {'getMe', 'getChat', 'getChatMember'}:
                raise RuntimeError(f'Telegram connection interrupted during {method}. Check access to api.telegram.org.') from None
            time.sleep(2 ** attempt)
    if not result.get('ok'):
        raise RuntimeError('Telegram rejected the request.')
    return result['result']

def send_photo(draft):
    boundary = 'scout' + hashlib.sha256(os.urandom(16)).hexdigest()
    pieces = []
    fields = {'chat_id': draft['channel'], 'caption': draft['text']}
    if draft.get('headline_length'):
        fields['caption_entities'] = json.dumps([{
            'type': 'bold', 'offset': 0, 'length': draft['headline_length'],
        }])
    if draft.get('button'):
        fields['reply_markup'] = json.dumps({'inline_keyboard': [[draft['button']]]})
    for key, value in fields.items():
        pieces.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    from pathlib import Path
    pieces.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="model.png"\r\nContent-Type: image/png\r\n\r\n'.encode())
    pieces.append(Path(draft['photo']).read_bytes())
    pieces.append(f'\r\n--{boundary}--\r\n'.encode())
    request = Request('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/sendPhoto',
                      b''.join(pieces), {'Content-Type':'multipart/form-data; boundary='+boundary, 'User-Agent':'hf-model-scout/1.0'})
    try:
        with urlopen(request, timeout=60) as response:
            result = json.load(response)
    except (URLError, TimeoutError):
        raise RuntimeError('Telegram photo delivery failed or could not be confirmed. Check the channel; the attempt is recorded as pending.') from None
    if not result.get('ok'):
        raise RuntimeError('Telegram rejected photo delivery.')
    return result['result']

def check_channel():
    me = telegram('getMe', {})
    chat = telegram('getChat', {'chat_id': os.environ['TELEGRAM_CHAT_ID']})
    member = telegram('getChatMember', {'chat_id': chat['id'], 'user_id': me['id']})
    if chat['type'] != 'channel':
        raise RuntimeError('TELEGRAM_CHAT_ID must identify a channel.')
    if not member.get('can_post_messages'):
        raise RuntimeError('Give the bot administrator permission to post messages.')
    print('Telegram OK: @' + me['username'] + ' -> ' + chat['title'])

