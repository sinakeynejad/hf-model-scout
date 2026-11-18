import assert from 'node:assert/strict';
import test from 'node:test';
import worker, { dispatch } from './worker.mjs';

const controller = { scheduledTime: Date.parse('2026-11-18T09:43:00Z') };
const env = { GITHUB_DISPATCH_TOKEN: 'test-token' };

test('default mode only requests a preview', async () => {
  await dispatch(controller, env, async (url, options) => {
    assert.equal(url, 'https://api.github.com/repos/sinakeynejad/hf-model-scout/actions/workflows/model-scout.yml/dispatches');
    assert.deepEqual(JSON.parse(options.body), { ref: 'main', inputs: { mode: 'preview' } });
    assert.equal(options.redirect, 'error');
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
