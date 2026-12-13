import { readFileSync, statSync } from 'node:fs';

export function readSpec(file) {
  const limit = 4096;
  const stat = statSync(file);
  if (!stat.isFile() || stat.size > limit) throw new Error('Subtask spec must be a regular file of at most 4096 bytes');
  const raw = readFileSync(file);
  if (raw.length > limit) throw new Error('Subtask spec exceeds 4096 bytes');
  const spec = JSON.parse(raw.toString('utf8'));
  for (const field of ['objective', 'acceptance']) {
    if (typeof spec?.[field] !== 'string' || !spec[field].trim() || spec[field].includes('\0')) {
      throw new Error('Subtask requires objective and acceptance text');
    }
  }
  if (!Array.isArray(spec.files) || !spec.files.length || spec.files.length > 12 ||
      !spec.files.every(path => typeof path === 'string' && path.length > 0 && path.length <= 240)) {
    throw new Error('Subtask requires 1 to 12 workspace file paths');
  }
  return { files: spec.files, prompt: [
    'Complete this bounded subtask. Only the listed files are available to tools.',
    'Objective: ' + spec.objective,
    'Files: ' + JSON.stringify(spec.files),
    'Acceptance: ' + spec.acceptance,
    'Report what changed and any acceptance checks that remain.'
  ].join('\n') };
}
