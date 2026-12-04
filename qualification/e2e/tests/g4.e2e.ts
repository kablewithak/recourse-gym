import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { join } from 'node:path';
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
  const study = JSON.parse(execFileSync(process.env.RECOURSE_PYTHON!, [
    '-m', 'recourse.qualification', 'study', join(process.env.RECOURSE_G4_EVIDENCE!, 'study'),
  ], { encoding: 'utf8', maxBuffer: 4 * 1024 * 1024, timeout: 120000 }));
  assert.equal(study.valid, true, JSON.stringify(study.checks));
  assert.equal(study.fake_trials, 6);
  assert.equal(study.fake_pairs, 3);
  assert.equal(study.model_calls, 0);
  assert.equal(study.actual_spend_usd, '0');
  const experience = JSON.parse(execFileSync(process.env.RECOURSE_PYTHON!, [
    '-m', 'recourse.experience_qualification', join(process.env.RECOURSE_G4_EVIDENCE!, 'experience'),
  ], { encoding: 'utf8', maxBuffer: 4 * 1024 * 1024, timeout: 120000 }));
  assert.equal(Object.keys(experience.checks).length, 27);
  assert.equal(experience.valid, true, JSON.stringify(experience.checks));
  assert.equal(experience.offline_trials, 36);
  assert.equal(experience.offline_pairs, 18);
  assert.equal(experience.live_model_calls, 0);
  assert.equal(experience.actual_spend_usd, '0');
});
