import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { readSpec } from './spec.mjs';

const [mode, arg, ...extra] = process.argv.slice(2);
if (extra.length || !(
  (mode === 'interactive' && arg === undefined) ||
  (['prompt', 'subtask'].includes(mode) && arg)
)) throw new Error('Expected interactive, prompt <text>, or subtask <json-file>');

const policy = JSON.parse(readFileSync(new URL('./policy.json', import.meta.url), 'utf8'));
const config = mkdtempSync(path.join(tmpdir(), 'trp2-pi-'));
writeFileSync(path.join(config, 'settings.json'), JSON.stringify({
  retry: { enabled: policy.workRetries > 0, maxRetries: policy.workRetries, baseDelayMs: policy.retryBaseDelayMs, maxAgentDelayMs: policy.retryMaxAgentDelayMs, provider: { maxRetries: 0 } },
  compaction: { enabled: false },
  images: { blockImages: true },
  enableAnalytics: false
}));

const spec = mode === 'subtask' ? readSpec(arg) : null;
const configuration = process.env.TRP2_CONFIGURATION ?? 'Best';
if (!['A', 'B', 'Best'].includes(configuration)) throw new Error('Unknown configuration');
if (spec && configuration !== 'Best') throw new Error('Subtasks use Best routing');

const selected = configuration === 'Best' ? 'trp2/routed' : (() => {
  const entry = policy.tiers[configuration === 'A' ? policy.tiers.length - 1 : 0];
  return entry.provider + '/' + entry.model;
})();
const args = [
  '--agent-dir', config, '--no-approve', '--offline', '--no-session', '--no-context-files',
  '--no-extensions', '--no-mcp', '--no-skills', '--no-prompt-templates', '--no-themes',
  '--extension', configuration === 'Best' ? '/opt/trp2/routed/extension.ts' : '/opt/trp2/routed/baseline.ts', '--tools', 'read,bash,edit,write',
  '--model', selected, '--models', selected
];
if (mode !== 'interactive') args.push('--print', '--', spec?.prompt ?? 'Task: ' + arg);
const trace = process.env.TRP2_TRACE ?? path.join(config, 'receipts.jsonl');
writeFileSync(trace, '', { flag: 'wx', mode: 0o600 });
const env = { ...process.env, HOME: config, TRP2_TRACE: trace, TRP2_CONFIGURATION: configuration, TRP2_SCOPE: spec ? JSON.stringify(spec.files) : '' };
console.error('TRP2 receipts: ' + trace);
const child = spawnSync('/usr/local/bin/pi', args, { env, stdio: 'inherit' });
if (child.error) throw child.error;
process.exitCode = child.status ?? 1;
if (mode !== 'interactive' && process.exitCode === 0) {
  const records = readFileSync(trace, 'utf8').trim().split('\n').filter(Boolean).map(line => JSON.parse(line));
  const receipt = records.findLast(record => record.type === 'task_receipt');
  if (!receipt || !['stop', 'length'].includes(receipt.lastStopReason) ||
      records.findLast(record => record.type === 'decision')?.blocked) {
    console.error('TRP2 did not record a completed assistant response.');
    process.exitCode = 1;
  }
}
