import { lstatSync, realpathSync } from 'node:fs';
import path from 'node:path';

const allowed = new Set(['read', 'edit', 'write']);
const secret = /^(?:\.env(?:\..*)?|\.git|\.pi|\.aws|\.ssh|\.npmrc|credentials(?:\..*)?|secrets?(?:\..*)?|.*\.(?:pem|key|p12|pfx))$/i;

export function classifyPath(root, supplied, policy, allowMissing = false) {
  if (typeof supplied !== 'string' || !/^[A-Za-z0-9_./ -]+$/.test(supplied) || supplied.trim() !== supplied) {
    throw new Error('A plain workspace path is required');
  }
  const base = realpathSync(root);
  const relative = path.relative(base, path.resolve(base, supplied));
  const parts = relative.split(path.sep);
  if (!relative || parts[0] === '..' || path.isAbsolute(relative) ||
      supplied.split('/').some(part => part === '..' || secret.test(part)) ||
      parts.some(part => secret.test(part) || /[. ]$/.test(part))) {
    throw new Error('Path outside tool scope');
  }
  let cursor = base;
  for (const [index, part] of parts.entries()) {
    cursor = path.join(cursor, part);
    let stat;
    try {
      stat = lstatSync(cursor);
    } catch (error) {
      if (error.code === 'ENOENT' && allowMissing) break;
      throw new Error('Path unavailable');
    }
    if (stat.isSymbolicLink() || (index === parts.length - 1 ?
      !stat.isFile() || stat.nlink !== 1 : !stat.isDirectory())) {
      throw new Error('Unsupported workspace path type');
    }
  }
  const words = parts.flatMap(part => part.toLowerCase().split(/[^a-z0-9]+/));
  return { canonical: path.join(base, relative),
    sensitive: words.some(word => policy.sensitiveComponents.includes(word)) };
}

export function guardTool({ cwd, name, input, policy, tier }) {
  if (!allowed.has(name)) return { block: true, reason: 'Tool outside routed file scope' };
  try {
    const target = classifyPath(cwd, input?.path, policy, name === 'write');
    if (tier === null || (target.sensitive && tier < 1)) {
      return { ...target, block: true, reason: 'Target requires an authorized review-tier request' };
    }
    return { ...target, block: false };
  } catch (error) {
    return { block: true, reason: error.message };
  }
}
