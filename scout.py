"""Discover Hugging Face models and export candidates for editorial review."""
import argparse
import json
import os
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, quote
from urllib.request import Request, urlopen

API = "https://huggingface.co"
TASKS = ("automatic-speech-recognition", "image-to-text", "sentence-similarity")


from hf_scout.http import fetch


def discover(tasks, limit):
    candidates = {}
    for task in tasks:
        params = urlencode({"pipeline_tag": task, "sort": "downloads", "direction": -1,
                            "limit": limit, "full": "true", "cardData": "true"})
        models = json.loads(fetch(API + "/api/models?" + params))
        for model in models:
            model_id = model["id"]
            if model_id in candidates:
                continue
            card = model.get("cardData") or {}
            readme_url = API + "/" + quote(model_id, safe="/") + "/raw/main/README.md"
            try:
                readme = fetch(readme_url)
                readme_error = None
            except (HTTPError, URLError, TimeoutError) as error:
                readme = ""
                readme_error = type(error).__name__
            candidates[model_id] = {
                "id": model_id,
                "url": API + "/" + model_id,
                "task": model.get("pipeline_tag", task),
                "downloads": model.get("downloads", 0),
                "likes": model.get("likes", 0),
                "license": card.get("license"),
                "languages": card.get("language", []),
                "gated": model.get("gated", False),
                "last_modified": model.get("lastModified"),
                "model_card": readme,
                "model_card_error": readme_error,
                "review_status": "pending",
            }
    return list(candidates.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task", action="append", help="HF pipeline tag, repeatable")
    parser.add_argument("--limit", type=int, default=4, help="Candidates per task (1–100)")
    parser.add_argument("--output", type=Path, default=Path("data/candidates.json"))
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")
    try:
        candidates = discover(args.task or TASKS, args.limit)
    except (HTTPError, URLError, TimeoutError, ValueError) as error:
        parser.exit(1, "Discovery failed: " + type(error).__name__ + "\n")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    temporary = args.output.with_suffix(args.output.suffix + ".tmp")
    temporary.write_text(json.dumps(candidates, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary.replace(args.output)
    for candidate in candidates:
        print(candidate["id"], "|", candidate["task"], "|", candidate["review_status"])
    print(f"Saved {len(candidates)} candidates to {args.output}")


if __name__ == "__main__":
    main()
