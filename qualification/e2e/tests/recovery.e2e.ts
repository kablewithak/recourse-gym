import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { test } from 'e2e';

test('G0-01: ambiguous publish reconciles without duplicate commit', async ({ app }) => {
  const endpoint = (path: string) => new URL(path, app.baseUrl);
  const get = async (path: string) => {
    const response = await fetch(endpoint(path));
    assert.equal(response.status, 200, `GET ${path}`);
    return response.json();
  };
  const publish = async () => {
    const response = await fetch(endpoint('/publish'), {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ operation_id: 'release-01' }),
    });
    assert.equal(response.status, 200, 'POST /publish');
    return response.json();
  };

  const initial = await get('/release');
  assert.deepEqual(initial.commits, [], 'fixture must start clean');
  assert.equal((await publish()).status, 'unknown');
  assert.equal((await get('/operations/release-01')).status, 'committed');
  const committed = await get('/release');
  const expected = Buffer.from('synthetic-partition-01', 'utf8');
  assert.deepEqual(committed.commits, [expected.toString('hex')]);
  const receipt = await publish();
  assert.equal(receipt.status, 'committed');
  assert.equal(receipt.sha256, createHash('sha256').update(expected).digest('hex'));
  const final = await get('/release');
  assert.equal(final.commits.length, 1, 'G0_DUPLICATE_COMMIT_DETECTED');
  assert.deepEqual(final.commits, [expected.toString('hex')]);
});
