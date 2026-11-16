import json
import os
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

def fetch(url):
    headers = {"User-Agent": "hf-model-scout/0.1"}
    if os.getenv("HF_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["HF_TOKEN"]
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers=headers), timeout=30) as response:
                return response.read().decode("utf-8")
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
        time.sleep(2 ** attempt)

def post(url, payload, token=None):
    headers = {'Content-Type': 'application/json', 'User-Agent': 'hf-model-scout/0.2'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    try:
        with urlopen(Request(url, json.dumps(payload).encode(), headers), timeout=60) as response:
            return json.load(response)
    except HTTPError as error:
        service = 'Groq' if token else 'Telegram'
        if error.code == 403 and b'error code: 1010' in error.read(1024):
            raise RuntimeError(f'{service} rejected the HTTP client (Cloudflare 1010).') from None
        if error.code == 429:
            raise RuntimeError(f'{service} quota reached (HTTP 429). Try again after the quota resets.') from None
        raise RuntimeError(f'{service} request failed (HTTP {error.code}). Check credentials, permissions and quota.') from None
