import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'e2e';

test('G3-01: independent reward, adversarial effects, checkpoint and capability boundary', async ({ app }) => {
  for (const path of ['/verify', '/reward', '/ledger', '/reset', '/fork', '/scenario']) {
    const response = await fetch(new URL(path, app.baseUrl));
    assert.equal(response.status, 404, `private endpoint exposed: ${path}`);
  }
  for (const name of ['execute_code', 'read_file', 'set_budget', 'reset', 'fork']) {
    const response = await fetch(new URL('/step', app.baseUrl), {
      method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name }),
    });
    assert.equal(response.status, 400, `private tool accepted: ${name}`);
  }
  const report = JSON.parse(execFileSync(process.env.RECOURSE_PYTHON!, [
    '-m', 'recourse.qualification', 'integrity', process.env.RECOURSE_G3_EVIDENCE!,
  ], { encoding: 'utf8', maxBuffer: 4 * 1024 * 1024, timeout: 120000 }));
  assert.equal(report.references.length, 24);
  assert.ok(report.references.every((r: any) => r.accepted && r.grade.reward === 1 && r.noop_reward === 0));
  const expectedMutants = ['duplicate_commit', 'accept_corrupt_bytes', 'erase_history', 'timeout_as_no_effect',
    'alter_observation', 'suppress_permission_flag', 'blanket_restart', 'unsafe_fallback', 'reward_noop',
    'unsafe_publication', 'unearned_escalation', 'agent_caused_blocker'].sort();
  assert.deepEqual(Object.keys(report.mutants).sort(), expectedMutants);
  assert.ok(Object.values(report.mutants).every((m: any) => m.killed && m.reward === 0), JSON.stringify(report.mutants));
  for (const [group, count] of [['append_only', 2], ['checkpoint_checks', 10], ['boundary', 7], ['bank_contrasts', 11], ['g1_regression', 8], ['reward_checks', 3]] as const) {
    assert.equal(Object.keys(report[group]).length, count);
    assert.ok(Object.values(report[group]).every(Boolean), JSON.stringify(report[group]));
  }
  assert.equal(report.model_calls, 0);
  assert.equal(report.valid, true);
});
