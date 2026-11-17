# HF Model Scout

Persian conversational model introductions with English topic tags and a real Hugging Face page screenshot.

## Setup

Python 3.10+ and Microsoft Edge are required.

    python -m pip install -r requirements.txt

Configure .env with GROQ_API_KEY, optional GROQ_MODEL (default openai/gpt-oss-20b), TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID. The Telegram bot needs Post Messages permission.

    python bot.py --preview

Inspect data/preview.txt and data/preview.png. A preview is reused until published. To discard it and discover again, delete only data/draft.json.

    python bot.py

Publishes the saved photo and exact caption. Keep data/posts.db for history.

    python bot.py --watch

One post daily at a persisted random minute in 12–14 or 19–22 Tehran time. A missed slot is delivered when the running program checks again that day. Keep the process running. --interval is retained for CLI compatibility and no longer controls scheduling.

Discovery rotates among 20 task categories, combines recent, popular and trending task-specific lists, and reviews up to 20 cards. Scores reflect documented usage, code, demos and evaluation, with a small popularity component. This is a documentation heuristic, not a model performance benchmark. Selection details are in data/selection.json.

Screenshot capture uses local Edge through Playwright. Groq Free quotas apply. Errors currently stop the process. Ambiguous Telegram delivery is retained as pending and skipped to prevent duplicates. Verify the channel before resolving pending rows in the database.

The subscriber-facing archive bot, weekly digest, pinned index and analytics are future work.

## Project layout

- hf_scout/config.py — environment configuration and project paths
- hf_scout/http.py — shared HTTP calls
- hf_scout/discovery.py — categories and candidate discovery
- hf_scout/content.py — Groq Persian summaries
- hf_scout/screenshots.py — real model-page screenshots
- hf_scout/telegram.py — channel checks and photo delivery
- hf_scout/pipeline.py — selection, drafts and delivery history
- hf_scout/schedule.py — persistent daily scheduling
- hf_scout/cli.py — command-line workflow
- tests/test_workflow.py — draft and schedule regression checks
- bot.py — backwards-compatible launcher
- scout.py — standalone candidate export
- data/ — private runtime files, ignored by Git

## Telegram test

    python -m hf_scout --check
    python -m hf_scout --preview
    notepad data\preview.txt
    Start-Process data\preview.png
    python -m hf_scout

The final command sends the stored draft and photo to TELEGRAM_CHAT_ID.
The permission check performs read-only Telegram API requests.

    python -m unittest discover -s tests -v

preview.txt is a view of the draft. The published caption is stored in data/draft.json.

## Cloud preview and publishing

GitHub Actions runs the bot on a Linux runner without keeping a computer on.
Add GROQ_API_KEY and TELEGRAM_BOT_TOKEN as repository Actions secrets, and
TELEGRAM_CHAT_ID as an Actions variable. The manual Model Scout workflow
only builds an English preview and uploads it as the english-preview artifact.
Only scheduled runs can post, and only when HF_SCOUT_PUBLISH is set to true.
Set HF_SCOUT_DAILY_POSTS to 3, 4 (default), or 5. Each enabled slot attempts one
post. Cron runs can be delayed or skipped, and quotas can reduce actual output.
Schedules run from the default branch. The publishing history is restored from
an Actions cache, which can be evicted. Keep a backup of the SQLite history if
duplicate prevention across cache loss is important. Hosted runner usage is
subject to the repository plan and minutes quota.
