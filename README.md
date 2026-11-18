# HF Model Scout

English model introductions with topic hashtags, publisher artwork when available,
and a branded model cover as the fallback. Posts link to the model and include a
Try it out button when its card links to a Hugging Face Space.

## Setup

Python 3.10+ and a Playwright-compatible browser are required.

    python -m pip install -r requirements.txt
    python -m playwright install chromium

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
- hf_scout/content.py — Groq English summaries
- hf_scout/screenshots.py — real model-page screenshots
- hf_scout/telegram.py — channel checks and photo delivery
- hf_scout/pipeline.py — selection, drafts and delivery history
- hf_scout/schedule.py — persistent daily scheduling
- hf_scout/timed_test.py — two-post cloud smoke test with Telegram delivery receipts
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
TELEGRAM_CHAT_ID as an Actions variable. The manual Model Scout workflow defaults
to `preview`, which uploads an `english-preview` artifact without posting.
Scheduled runs post only when HF_SCOUT_PUBLISH is set to true.
Set HF_SCOUT_DAILY_POSTS to 3, 4 (default), or 5. Each enabled slot attempts one
post. Cron runs can be delayed or skipped, and quotas can reduce actual output.
Schedules run from the default branch. The publishing history is restored from
an Actions cache, which can be evicted. Keep a backup of the SQLite history if
duplicate prevention across cache loss is important. Hosted runner usage is
subject to the repository plan and minutes quota.

| Slot | UTC | Tehran | Enabled for daily posts |
| --- | --- | --- | --- |
| 1 | 06:17 | 09:47 | 3, 4, 5 |
| 2 | 09:43 | 13:13 | 3, 4, 5 |
| 3 | 13:23 | 16:53 | 3, 4, 5 |
| 4 | 15:47 | 19:17 | 4, 5 |
| 5 | 17:29 | 20:59 | 5 |

These are fixed cron targets, not random times or guaranteed delivery times.
GitHub can delay or skip scheduled events. If a run is absent from Actions,
the Python bot has not started; changing Telegram credentials cannot fix a
missing scheduled event. Check that the workflow is enabled and the YAML is
on the default branch. A successful manual run verifies the delivery path,
but does not prove that GitHub's scheduled trigger is working.

### Two-post test on GitHub

1. Open Actions > Model Scout > Run workflow, using the `main` branch.
2. Choose `two_test_posts` in `mode`.
3. Leave `test_times` blank to send the first post after preparation, then prepare
   the second in advance and send it three minutes later. For wall-clock targets,
   provide **today's** two ISO timestamps, separated by a comma, including the
   timezone offset. For example, `YYYY-MM-DDT11:15:00+03:30,YYYY-MM-DDT11:20:00+03:30`
   (replace YYYY-MM-DD with today's date).
4. Launch several minutes early so runner startup, installation and model
   preparation can finish. Explicit targets must be within 20 minutes; a run
   arriving more than 15 minutes after either target is rejected. Shorter delays
   are logged and the post is sent as soon as preparation finishes.
5. Open the run's `Send exactly two timed test posts` step. `DELIVERED` lines
   contain Telegram's actual message timestamps and message links. Download the
   `test-delivery-receipts` artifact for the same confirmation.

This mode always targets `@sina_hf_test`, even if the normal channel variable
points elsewhere. It sends exactly two posts and exits. It does not require
HF_SCOUT_PUBLISH=true; that switch controls daily scheduled publishing only.
History is restored and saved for both test and scheduled posts, with model
deduplication scoped to the channel. An uncertain send is not retried automatically.
Do not rerun a test with old timestamps: choose new targets instead.

## Cloudflare clock

The optional Worker in [cloudflare/](cloudflare/) sends authenticated GitHub
workflow-dispatch requests at the five daily slots. GitHub still runs Python,
Groq, artwork generation, and Telegram delivery. The laptop can remain off.
This removes reliance on GitHub's cron event delivery, but runner startup and
model preparation can still delay a post. No paid Worker plan or domain is needed
for this small scheduler; GitHub and Groq usage remain subject to their quotas.

1. Create a free Cloudflare account and verify its email. Open Workers & Pages
   once to initialize the account's free workers.dev subdomain; a purchased
   domain is not required even though this account setup step is necessary.
2. Create a **fine-grained GitHub personal access token** restricted to this
   repository, with **Actions: Read and write**. Choose an expiration date and
   rotate the Worker secret before it expires. Never commit or paste the token
   into a chat. It belongs in the Cloudflare secret `GITHUB_DISPATCH_TOKEN`.
3. In the `cloudflare` directory run `npx wrangler@4 login`, then
   `npx wrangler@4 deploy` and `npx wrangler@4 secret put GITHUB_DISPATCH_TOKEN`.
   The committed Worker configuration starts in `DISPATCH_MODE=preview`, so it
   cannot publish a Telegram post while configuring the connection.
4. Verify a Worker cron invocation and the corresponding GitHub preview run.
   Trigger changes can take up to 15 minutes to propagate on Cloudflare. Manage
   cron settings in `wrangler.jsonc` when using Wrangler.
5. To enable publishing, set the GitHub Actions variable `HF_SCOUT_SCHEDULER` to
   `cloudflare`; retain `HF_SCOUT_PUBLISH=true`, `HF_SCOUT_DAILY_POSTS=3`, and the
   test channel until the integration is verified. Deploy the publishing
   configuration with `npx wrangler@4 deploy --env production`.
   Use that same command for future publishing updates; deploying without
   `--env production` intentionally returns the Worker to preview mode.

`HF_SCOUT_SCHEDULER` defaults to `github`. Choosing `cloudflare` disables the native
GitHub cron publishing path, preventing two active schedulers from posting the
same slot. Publishing also records a slot key (channel, Tehran date, slot number)
in SQLite. Repeated dispatches skip sent or pending slots while that history is
preserved. Cache loss can lose those keys; this is not an exactly-once guarantee.
Events more than one hour late are rejected instead of publishing stale slots.
An uncertain Telegram send is retained as pending for manual inspection.

The Worker has no public HTTP publishing endpoint and does not receive Telegram
or Groq credentials. Its one cron expression wakes 25 times/day and filters out
20 nonmatching combinations without making any network requests. Only the five
intended slots dispatch a GitHub workflow; the configured daily count determines
which slots may publish.

Local checks (no posts):

    python -m unittest discover -s tests -v
    node --test cloudflare/worker.test.mjs
    cd cloudflare
    npx wrangler@4 deploy --dry-run
