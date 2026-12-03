import type { E2EConfig } from 'e2e';
import { web } from '@e2e-dev/web';

const python = process.env.RECOURSE_PYTHON;
const mode = process.env.RECOURSE_SMOKE_MODE ?? 'reference';
if (!python) throw new Error('RECOURSE_PYTHON must identify the local venv executable');
if (!['reference', 'duplicate_commit'].includes(mode)) throw new Error('Invalid smoke mode');

export default {
  tests: 'tests/*.e2e.ts',
  workers: 1,
  retries: 0,
  targets: [{
    engine: web(),
    app: {
      url: 'http://127.0.0.1:0',
      command: {
        executable: python,
        args: ['smoke_server.py', '--port', '{port}', '--mode', mode],
        log: '.e2e/logs/smoke-server.log',
      },
    },
  }],
} satisfies E2EConfig;
