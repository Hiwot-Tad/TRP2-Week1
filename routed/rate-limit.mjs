import { setTimeout as sleep } from 'node:timers/promises';

export const defaultGoogleQuota = Object.freeze({
  maxRequests: 14, maxInputTokens: 240000, windowMs: 65000, initialOverheadTokens: 8192
});

// Coordinates only this process's serial runner; task resets retain quota history.
export function createGoogleQuotaGate({ policy = {}, clock = Date.now, sleep: pause = (ms, { signal }) => sleep(ms, undefined, { signal }) } = {}) {
  const limits = { ...defaultGoogleQuota, ...policy.googleQuota };
  for (const key of Object.keys(defaultGoogleQuota)) {
    if (!Number.isSafeInteger(limits[key]) || limits[key] <= 0) throw new Error('Invalid Google quota ' + key);
  }
  let calls = [];
  let previous = null;

  async function wait(ms, signal) {
    signal?.throwIfAborted();
    let abort;
    try {
      await Promise.race([
        pause(ms, { signal }),
        new Promise((_, reject) => {
          if (signal) {
            abort = () => reject(signal.reason);
            signal.addEventListener('abort', abort, { once: true });
            if (signal.aborted) abort();
          }
        })
      ]);
    } finally {
      if (abort) signal.removeEventListener('abort', abort);
    }
    signal?.throwIfAborted();
  }

  return {
    resetEstimate() { previous = null; },
    async acquire({ provider, model, messages, signal, onWait } = {}) {
      if (provider !== 'google') return { settle() {} };
      signal?.throwIfAborted();
      const bytes = Buffer.byteLength(JSON.stringify(messages), 'utf8');
      const estimate = previous?.model === model ?
        previous.tokens + Math.max(0, bytes - previous.bytes) : bytes + limits.initialOverheadTokens;
      if (estimate > limits.maxInputTokens) throw new Error('Google quota single input exceeds token limit');
      for (;;) {
        signal?.throwIfAborted();
        const now = clock();
        calls = calls.filter(call => now - call.at < limits.windowMs);
        const tokens = calls.reduce((total, call) => total + call.tokens, 0);
        if (calls.length < limits.maxRequests && tokens + estimate <= limits.maxInputTokens) break;
        const waitMs = Math.max(1, calls[0].at + limits.windowMs - now);
        onWait?.({ provider, model, waitMs, estimatedInputTokens: estimate,
          calls: calls.length, reservedInputTokens: tokens, ...limits });
        await wait(waitMs, signal);
      }
      signal?.throwIfAborted();
      const reservation = { at: clock(), tokens: estimate };
      calls.push(reservation);
      let settled = false;
      return {
        settle(message) {
          if (settled) return;
          settled = true;
          const usage = message?.usage;
          if (message?.provider !== provider || message?.model !== model ||
              !['input', 'cacheRead', 'cacheWrite'].every(key => Number.isFinite(usage?.[key]) && usage[key] >= 0)) return;
          const tokens = usage.input + usage.cacheRead + usage.cacheWrite;
          if (!Number.isFinite(tokens)) return;
          const success = ['stop', 'length', 'toolUse'].includes(message.stopReason);
          reservation.tokens = success ? tokens : Math.max(estimate, tokens);
          if (success) previous = { model, bytes, tokens };
        }
      };
    }
  };
}

let processGate;
export function getGoogleQuotaGate(policy) {
  return processGate ??= createGoogleQuotaGate({ policy });
}
