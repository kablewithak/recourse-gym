import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'e2e';

test('G4-01: offline Savant protocol, metering and public gateway recovery', async ({ app }) => {
  assert.equal((await fetch(new URL('/verify', app.baseUrl))).status, 404);
  const bad = await fetch(new URL('/step', app.baseUrl), {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ name: 'execute_code' }),
  });
  assert.equal(bad.status, 400);
  const report = JSON.parse(execFileSync(process.env.RECOURSE_PYTHON!, [
    '-m', 'recourse.qualification', 'provider', process.env.RECOURSE_G4_EVIDENCE!,
  ], { encoding: 'utf8', maxBuffer: 4 * 1024 * 1024, timeout: 120000 }));
  assert.equal(Object.keys(report.checks).length, 104);
  assert.ok(Object.values(report.checks).every(Boolean), JSON.stringify(report.checks));
  assert.equal(report.fake_probe_actions, 2);
  assert.equal(report.fake_smoke_actions, 27);
  assert.equal(report.fake_smoke_reward, 1);
  assert.equal(report.live_model_calls, 0);
  assert.equal(report.actual_spend_usd, '0');
  assert.equal(report.valid, true);
});
