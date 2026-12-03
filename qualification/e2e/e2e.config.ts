import type { E2EConfig } from 'e2e';
import { web } from '@e2e-dev/web';

const python = process.env.RECOURSE_PYTHON;
const mode = process.env.RECOURSE_SMOKE_MODE ?? 'reference';
const suite = process.env.RECOURSE_SUITE ?? 'g0';
const database = process.env.RECOURSE_G1_DB;
if (!python) throw new Error('RECOURSE_PYTHON must identify the local venv executable');
if (!['reference', 'duplicate_commit'].includes(mode)) throw new Error('Invalid smoke mode');
if (!['g0', 'g1', 'g2', 'g3', 'g4'].includes(suite)) throw new Error('Invalid suite');
if (suite !== 'g0' && !database) throw new Error('RECOURSE_G1_DB required');
if (suite === 'g2' && !process.env.RECOURSE_G2_EVIDENCE) throw new Error('RECOURSE_G2_EVIDENCE required');
if (suite === 'g3' && !process.env.RECOURSE_G3_EVIDENCE) throw new Error('RECOURSE_G3_EVIDENCE required');

if (suite === 'g4' && !process.env.RECOURSE_G4_EVIDENCE) throw new Error('RECOURSE_G4_EVIDENCE required');

export default {
  tests: suite === 'g0' ? 'tests/recovery.e2e.ts' : `tests/${suite}.e2e.ts`,
  workers: 1,
  retries: 0,
  targets: [{
    engine: web(),
    app: {
      url: 'http://127.0.0.1:0',
      command: {
        executable: python,
        args: suite !== 'g0'
          ? ['g1_server.py', '--port', '{port}', '--database', database!]
          : ['smoke_server.py', '--port', '{port}', '--mode', mode],
        log: '.e2e/logs/smoke-server.log',
      },
    },
  }],
} satisfies E2EConfig;
