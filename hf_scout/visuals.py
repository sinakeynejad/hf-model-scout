"""Select documented artwork or render a model introduction cover."""
from html import escape
import re
import os
from html.parser import HTMLParser
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

from .discovery import API, TASKS

COLORS = {
    'image-to-text': '#5eead4',
    'document-question-answering': '#5eead4',
    'text-to-image': '#f0abfc',
    'image-to-image': '#f0abfc',
    'automatic-speech-recognition': '#fdba74',
    'text-to-speech': '#fdba74',
}


class CardImages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == 'img':
            attrs = dict(attrs)
            self.images.append((attrs.get('alt') or '', attrs.get('src') or ''))


def artwork_sources(model_id, card):
    banners, demos = [], []
    parser = CardImages()
    parser.feed(card)
    markdown = re.findall(r'!\[([^\]]*)\]\(([^\s)]+)\)', card)
    for alt, source in markdown + parser.images:
        label = (alt + ' ' + urlsplit(source).path.rsplit('/', 1)[-1]).lower()
        if re.search(r'(?:^|[\s_.-])(badge|logo|icon|avatar)(?:$|[\s_.-])', label):
            continue
        if re.fullmatch(r'(?:\./)?[\w./-]+', source) and '..' not in source.split('/'):
            source = f'{API}/{model_id}/resolve/main/{quote(source.removeprefix("./"))}'
        url = urlsplit(source)
        same_repo = url.netloc == 'huggingface.co' and url.path.startswith(f'/{model_id}/resolve/')
        qwen_assets = (model_id.startswith('Qwen/') and
                       url.netloc == 'qianwen-res.oss-cn-beijing.aliyuncs.com' and
                       url.path.startswith('/' + model_id.split('/', 1)[1] + '/'))
        if (url.scheme != 'https' or not (same_repo or qwen_assets)
                or not re.search(r'\.(png|jpe?g|webp)$', url.path, re.I)):
            continue
        if re.search(r'\b(banner|cover|hero)\b', label):
            banners.append((source, 'Model card banner'))
        elif qwen_assets and re.fullmatch(r'merge\d*\.jpg', url.path.rsplit('/', 1)[-1]) or re.search(r'\b(demo|screenshot|output|before.after|generated image)\b', label):
            demos.append((source, 'Model card demo'))
    return list(dict.fromkeys(banners + demos))


def publisher_avatar(publisher):
    if not re.fullmatch(r'[A-Za-z0-9_-]+', publisher):
        return None
    try:
        with urlopen(f'{API}/{publisher}', timeout=5) as response:
            profile = response.read(2_000_000).decode('utf-8', errors='replace')
    except (OSError, TimeoutError):
        return None
    for tag in re.findall(r'<img\b[^>]+>', profile):
        classes = re.search(r'class="([^"]+)"', tag)
        if not classes or not ({'h-32', 'w-32'} <= set(classes[1].split())
                               or 'h-full w-full rounded-lg object-cover' in classes[1]):
            continue
        parser = CardImages()
        parser.feed(tag)
        if not parser.images:
            continue
        source = parser.images[0][1]
        if source.startswith('/avatars/'):
            return API + source
        if urlsplit(source).netloc == 'cdn-avatars.huggingface.co' and source.startswith('https://'):
            return source
    return None


def render_model_visual(model, card, photo, headline):
    from playwright.sync_api import TimeoutError, sync_playwright

    model_id = model['id']
    publisher, _, name = model_id.rpartition('/')
    task = model['pipeline_tag']
    accent = COLORS.get(task, '#a5b4fc')
    metadata = model.get('cardData') or {}
    tags = model.get('tags') or []
    bases = metadata.get('base_model') or [tag.split(':', 1)[1] for tag in tags if tag.startswith('base_model:') and tag.count(':') == 1]
    if isinstance(bases, str):
        bases = [bases]
    license_name = metadata.get('license') or next((tag.split(':', 1)[1] for tag in tags if tag.startswith('license:')), None)
    facts = []
    if isinstance(model.get('downloads'), int):
        facts.append(f'{model["downloads"]:,} downloads / 30 days')
    if bases:
        facts.append('Base · ' + str(bases[0])[:75] + (f' +{len(bases)-1}' if len(bases) > 1 else ''))
    if isinstance(license_name, str):
        facts.append('License · ' + license_name[:40])
    facts_html = ''.join(f'<span>{escape(fact)}</span>' for fact in facts)
    with sync_playwright() as engine:
        channel = os.getenv('PLAYWRIGHT_CHANNEL', 'msedge' if os.name == 'nt' else 'chromium')
        browser = engine.chromium.launch(channel=channel)
        page = browser.new_page(viewport={'width': 1080, 'height': 608})
        sources = artwork_sources(model_id, card)
        for source, kind in sources[:4]:
            page.set_content(f'''<style>
                body {{margin:0;background:#111827;display:grid;place-items:center;height:100vh}}
                img {{max-width:100vw;max-height:100vh;object-fit:contain}}
                </style><img src="{escape(source, quote=True)}" alt="">''',
                wait_until='domcontentloaded')
            try:
                page.wait_for_function(
                    'document.images[0].complete && document.images[0].naturalWidth >= 480 && document.images[0].naturalHeight >= 220',
                    timeout=20000,
                )
            except TimeoutError:
                continue
            page.locator('img').evaluate('image => image.decode()')
            page.locator('img').screenshot(path=str(photo), timeout=8000)
            return kind

        avatar = publisher_avatar(publisher)
        avatar_html = (f'<img class="avatar" src="{escape(avatar, quote=True)}" alt="">'
                       if avatar else '')
        page.set_content(f"""<!doctype html><meta charset="utf-8"><style>
        * {{box-sizing:border-box}}
        body {{margin:0;height:608px;padding:43px 58px;color:#f8fafc;
               font-family:"Segoe UI","DejaVu Sans",sans-serif;
               background:radial-gradient(ellipse at 100% 0%, #27354a, transparent 58%), #101726;
               border-top:7px solid {accent};
               display:flex;flex-direction:column;justify-content:space-between}}
        header {{display:flex;justify-content:space-between;align-items:center;
                 color:{accent};font-size:20px;font-weight:650}}
        header b {{border:1px solid #506077;border-radius:999px;padding:8px 15px}}
        main {{display:grid;grid-template-columns:minmax(0,1fr) 190px;gap:30px;align-items:center}}
        h1 {{margin:0;font-size:{'44px' if len(name)>34 else '62px'};line-height:1.06;
             letter-spacing:-.035em;overflow-wrap:anywhere}}
        aside {{display:grid;justify-items:center;gap:10px;padding:16px 12px;
                border:1px solid #45546b;border-radius:18px;background:#182235}}
        .portrait {{position:relative;display:grid;place-items:center;width:68px;height:68px;
                    background:#2b3954;border-radius:16px;color:{accent};font-size:30px;font-weight:700}}
        .avatar {{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;border-radius:inherit}}
        small {{color:#e2e8f0;font-size:19px;overflow-wrap:anywhere;max-width:100%}}
        footer {{display:flex;flex-wrap:wrap;gap:10px;margin-top:16px}}
        footer span {{background:#202d42;border-radius:8px;padding:9px 13px;
                     font-size:17px;overflow-wrap:anywhere}}
        p {{margin:0;border-top:1px solid #3b465f;padding-top:17px;
            font-size:28px;font-weight:600;line-height:1.6;text-align:left;overflow-wrap:anywhere}}
        </style><header><strong>HF Model Scout</strong><b>#{TASKS[task]}</b></header>
        <main><h1>{escape(name)}</h1><aside>
        <div class="portrait">{escape(publisher[:1].upper())}{avatar_html}</div>
        <small>@{escape(publisher)}</small></aside></main>
        <div><p dir="ltr">{escape(headline)}</p><footer>{facts_html}</footer></div>""",
                         wait_until='domcontentloaded')
        if avatar:
            try:
                page.wait_for_function('document.querySelector(".avatar").complete', timeout=4000)
            except TimeoutError:
                pass
            page.locator('.avatar').evaluate("""async img => {
                try { await Promise.race([img.decode(), new Promise((_, reject) => setTimeout(reject, 1000))]); }
                catch { img.remove(); }
            }""")
        page.screenshot(path=str(photo))
    return 'Generated introduction cover'
