import hashlib
import json
import os
from urllib.request import Request, urlopen
from .http import post

def telegram(method, payload):
    result = post('https://api.telegram.org/bot' + os.environ['TELEGRAM_BOT_TOKEN'] + '/' + method, payload)
    if not result.get('ok'):
        raise RuntimeError('Telegram rejected the request.')
    return result['result']

def send_photo(draft):
    boundary = 'scout' + hashlib.sha256(os.urandom(16)).hexdigest()
    pieces = []
    for key, value in {'chat_id':draft['channel'], 'caption':draft['text']}.items():
        pieces.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode())
    from pathlib import Path
    pieces.append(f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="model.png"\r\nContent-Type: image/png\r\n\r\n'.encode())
    pieces.append(Path(draft['photo']).read_bytes())
    pieces.append(f'\r\n--{boundary}--\r\n'.encode())
    request = Request('https://api.telegram.org/bot'+os.environ['TELEGRAM_BOT_TOKEN']+'/sendPhoto',
                      b''.join(pieces), {'Content-Type':'multipart/form-data; boundary='+boundary, 'User-Agent':'hf-model-scout/1.0'})
    with urlopen(request, timeout=60) as response:
        result = json.load(response)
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

