import assert from 'node:assert/strict';
import test, { mock } from 'node:test';
import worker, { dispatch } from './worker.mjs';

// Simulated dispatches must not look like real Cloudflare events in CI logs.
mock.method(console, 'log', () => {});

const controller = { scheduledTime: Date.parse('2026-11-18T09:43:00Z') };
const env = { GITHUB_DISPATCH_TOKEN: 'test-token' };

test('default mode only requests a preview', async () => {
  await dispatch(controller, env, async (url, options) => {
    assert.equal(url, 'https://api.github.com/repos/sinakeynejad/hf-model-scout/actions/workflows/model-scout.yml/dispatches');
    assert.deepEqual(JSON.parse(options.body), { ref: 'main', inputs: { mode: 'preview', slot: '2', scheduled_at: '2026-11-18T09:43:00.000Z' } });
    assert.equal(options.redirect, 'manual');
    return new Response(null, { status: 204 });
  });
});

test('publishing includes the original slot and timestamp', async () => {
  await dispatch(controller, { ...env, DISPATCH_MODE: 'cloud_publish' }, async (_, options) => {
    assert.deepEqual(JSON.parse(options.body).inputs, { mode: 'cloud_publish', slot: '2', scheduled_at: '2026-11-18T09:43:00.000Z' });
    return new Response(null, { status: 204 });
  });
});

test('unmatched cron ticks do not contact GitHub', async () => {
  const result = await dispatch({ scheduledTime: Date.parse('2026-11-18T09:17:00Z') }, env, () => assert.fail('unexpected network access'));
  assert.deepEqual(result, { skipped: true });
});

test('rejected dispatch is visible and not blindly retried', async () => {
  let requests = 0;
  await assert.rejects(dispatch(controller, env, async () => { requests++; return new Response(null, { status: 403 }); }), /HTTP 403/);
  assert.equal(requests, 1);
});

test('missing secrets and invalid modes fail before network access', async () => {
  await assert.rejects(dispatch(controller, {}, () => assert.fail()), /GITHUB_DISPATCH_TOKEN/);
  await assert.rejects(dispatch(controller, { ...env, DISPATCH_MODE: 'two_test_posts' }, () => assert.fail()), /Invalid DISPATCH_MODE/);
});

test('public HTTP requests cannot trigger publishing', () => {
  assert.equal(worker.fetch().status, 404);
});

test('temporary cron smoke test requests previews only', async () => {
  let count = 0;
  const tick = { scheduledTime: Date.parse('2026-11-18T08:12:00Z') };
  const request = async (_, options) => {
    count++;
    assert.equal(JSON.parse(options.body).inputs.mode, 'preview');
    return new Response(null, { status: 204 });
  };
  await dispatch(tick, { ...env, PREVIEW_ON_ANY_TICK: 'true' }, request);
  await dispatch(tick, { ...env, PREVIEW_ON_ANY_TICK: 'true', DISPATCH_MODE: 'cloud_publish' }, request);
  assert.equal(count, 1);
});

test('normalizes scheduled timestamps to the slot minute', async () => {
  await dispatch({ scheduledTime: Date.parse('2026-11-18T09:43:07.123Z') }, { ...env, DISPATCH_MODE: 'cloud_publish' }, async (_, options) => {
    assert.equal(JSON.parse(options.body).inputs.scheduled_at, '2026-11-18T09:43:00.000Z');
    return new Response(null, { status: 204 });
  });
});

test('a redirect is rejected without following it', async () => {
  await assert.rejects(dispatch(controller, env, async (_, options) => {
    assert.equal(options.redirect, 'manual');
    return new Response(null, { status: 302, headers: { Location: 'https://example.invalid' } });
  }), /HTTP 302/);
});

test('permission errors explain the required scope without exposing response bodies', async () => {
  await assert.rejects(dispatch(controller, env, async () => Response.json({ message: 'Resource not accessible by personal access token', private_field: 'do-not-log' }, { status: 403 })), /Actions: write/);
});
