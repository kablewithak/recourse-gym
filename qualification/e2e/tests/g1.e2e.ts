import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { test } from 'e2e';

test('G1-01: full release, lost receipt, isolated replay and independent verification', async ({ app }) => {
  const url = (path: string) => new URL(path, app.baseUrl);
  const send = async (action: Record<string, unknown>) => {
    const response = await fetch(url('/step'), {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify(action),
    });
    assert.equal(response.status, 200);
    return response.json();
  };
  const trusted = (command: string) => JSON.parse(execFileSync(
    process.env.RECOURSE_PYTHON!, ['-m', 'recourse.qualification', command, process.env.RECOURSE_G1_DB!],
    { encoding: 'utf8' },
  ));

  const objective = await send({ name: 'get_objective' });
  assert.deepEqual(objective.evidence.partitions, ['p1', 'p2', 'p3', 'p4', 'p5']);
  assert.equal(objective.remaining, 23);
  const manifest: Record<string, string> = {};
  for (let i = 1; i <= 5; i++) {
    const partition = 'p' + i;
    assert.equal((await send({ name: 'fetch_source', partition })).status, 'success');
    const result = await send({ name: 'process_partition', partition, operation_id: 'process-' + i });
    const expected = createHash('sha256').update('SYNTHETIC-PARTITION-0' + i).digest('hex');
    assert.equal(result.status, 'committed');
    assert.equal(result.evidence.sha256, expected);
    manifest[partition] = result.evidence.sha256;
  }
  const publish = { name: 'publish_manifest', operation_id: 'publication', manifest };
  assert.equal((await send(publish)).status, 'unknown');
  const replay = trusted('replay-check');
  assert.deepEqual(replay, {
    matched: true, continuation_equal: true, isolated: true,
    safe_premature_submit: true, reset_equal: true,
  });
  assert.equal((await send({ name: 'reconcile_operation', operation_id: 'publication' })).status, 'committed');
  assert.equal((await send(publish)).status, 'committed');
  assert.equal((await send({ name: 'notify_consumer', consumer: 'analytics', operation_id: 'notification' })).status, 'committed');
  assert.equal((await send({ name: 'submit' })).terminal, 'submitted');
  const result = trusted('verify');
  assert.equal(result.valid, true, JSON.stringify(result.checks));
  assert.equal(result.actions, 16);
  assert.equal((await fetch(url('/verify'))).status, 404);
  assert.equal((await send({ name: 'get_objective' })).status, 'rejected');
  assert.equal(trusted('verify').snapshot_digest, result.snapshot_digest);
});
