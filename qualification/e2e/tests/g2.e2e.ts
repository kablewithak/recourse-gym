import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { test } from 'e2e';

test('G2-01: qualify the frozen 24-case bank through isolated HTTP gateways', async ({ app }) => {
  const privateEndpoint = await fetch(new URL('/verify', app.baseUrl));
  assert.equal(privateEndpoint.status, 404);
  const malformed = await fetch(new URL('/step', app.baseUrl), {
    method: 'POST', headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ name: 'reset' }),
  });
  assert.equal(malformed.status, 400);
  const report = JSON.parse(execFileSync(process.env.RECOURSE_PYTHON!, [
    '-m', 'recourse.qualification', 'bank', process.env.RECOURSE_G2_EVIDENCE!,
  ], { encoding: 'utf8', maxBuffer: 4 * 1024 * 1024, timeout: 120000 }));
  assert.equal(report.cases.length, 24);
  assert.equal(new Set(report.cases.map((c: any) => c.family)).size, 8);
  assert.equal(report.cases.filter((c: any) => c.split === 'held_out_family').length, 6);
  assert.equal(report.cases.filter((c: any) => c.outcome === 'escalation').length, 3);
  assert.ok(report.cases.every((c: any) => c.valid && c.noop_rejected), JSON.stringify(report.cases));
  assert.equal(Object.keys(report.contrasts).length, 11);
  assert.ok(Object.values(report.contrasts).every(Boolean), JSON.stringify(report.contrasts));
  assert.equal(report.model_calls, 0);
  assert.equal(report.valid, true);
});
