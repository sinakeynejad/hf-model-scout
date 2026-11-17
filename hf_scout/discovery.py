import json
import math
import random
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.error import URLError
from urllib.parse import urlencode, quote
from .http import fetch

API = 'https://huggingface.co'

TASKS = {
    'automatic-speech-recognition': 'SpeechToText',
    'text-to-speech': 'TextToSpeech', 'image-to-text': 'OCR',
    'document-question-answering': 'DocumentAI',
    'sentence-similarity': 'SemanticSearch', 'feature-extraction': 'Embeddings',
    'text-generation': 'LLM', 'translation': 'Translation',
    'summarization': 'Summarization', 'text-classification': 'TextClassification',
    'token-classification': 'NER', 'text-to-image': 'ImageGeneration',
    'image-to-image': 'ImageEditing', 'image-segmentation': 'Segmentation',
    'object-detection': 'ObjectDetection', 'image-text-to-text': 'VisionLanguage',
    'text-to-video': 'VideoGeneration', 'video-classification': 'VideoUnderstanding',
    'audio-classification': 'AudioClassification', 'time-series-forecasting': 'TimeSeries',
}

def candidates(db, channel):
    counts = dict(db.execute('SELECT category, COUNT(*) FROM editions WHERE channel=? GROUP BY category', (channel,)))
    categories = sorted(TASKS, key=lambda task: (counts.get(task, 0), random.random()))[:4]
    queries = [(task, order) for task in categories for order in ('lastModified', 'downloads', 'trendingScore')]
    def search(query):
        task, order = query
        url = API + '/api/models?' + urlencode({'pipeline_tag': task, 'sort': order, 'direction': -1, 'limit': 6, 'full': 'true', 'cardData': 'true'})
        try:
            return json.loads(fetch(url))
        except (URLError, TimeoutError):
            print(f'Hugging Face search unavailable: {task} / {order}', flush=True)
            return []
    unique = {}
    with ThreadPoolExecutor(max_workers=3) as pool:
        for models in pool.map(search, queries):
            for model in models:
                unique[model['id']] = model
    if not unique:
        raise RuntimeError("Hugging Face returned no candidates. Check connectivity and retry.")
    eligible = []
    for model in unique.values():
        if model.get('private') or model.get('gated') or model.get('pipeline_tag') not in TASKS:
            continue
        if db.execute('SELECT 1 FROM posts WHERE channel=? AND model=?', (channel, model['id'])).fetchone():
            continue
        if re.search(r'gguf|gptq|awq|uncensored|abliterat|heretic', model['id'], re.I):
            continue
        files = [item.get('rfilename','') for item in model.get('siblings', [])]
        if not any(name.endswith(('.safetensors', '.bin', '.onnx', '.pt', '.pth', '.h5')) for name in files):
            continue
        eligible.append(model)
    # Limit card downloads and balance tasks before reading candidates.
    random.shuffle(eligible)
    return eligible[:20]
