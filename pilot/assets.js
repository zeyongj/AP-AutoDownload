// No user input participates in the URL. Cache only verified, encrypted code.
// Keep these entries separate from the archive and other apps on this origin.
const CACHE = 'auto-download-scanner-assets-v1';

export function assetURL(base, name, hash) {
  if (!['engine', 'pdf', 'ocr', 'office'].includes(name) || !/^[a-f0-9]{64}$/.test(hash)) throw Error('Unknown component');
  return new URL('./assets/' + name + '-' + hash + '.bin', base).href;
}

async function verify(bytes, spec) {
  if (bytes.byteLength !== spec.size) throw Error('Incomplete download');
  const hash = await crypto.subtle.digest('SHA-256', bytes);
  const hex = Array.from(new Uint8Array(hash), v => v.toString(16).padStart(2, '0')).join('');
  if (hex !== spec.hash) throw Error('Component mismatch');
  return bytes;
}

async function download(url, spec, progress) {
  const abort = new AbortController();
  let timer;
  const arm = () => {
    clearTimeout(timer);
    timer = setTimeout(() => abort.abort(), 30000);
  };
  try {
    arm();
    const response = await fetch(url, {
      signal: abort.signal, mode: 'same-origin', credentials: 'omit',
      cache: 'no-store', redirect: 'error', referrerPolicy: 'no-referrer'
    });
    if (response.status !== 200 || !response.body) throw Error('Unavailable');
    const reader = response.body.getReader();
    const bytes = new Uint8Array(spec.size);
    let size = 0;
    for (;;) {
      const {done, value} = await reader.read();
      if (done) break;
      arm();
      if (size + value.byteLength > spec.size) throw Error('Unexpected length');
      bytes.set(value, size);
      size += value.byteLength;
      progress(Math.min(99, Math.floor(100 * size / spec.size)));
    }
    if (size !== spec.size) throw Error('Incomplete download');
    return await verify(bytes, spec);
  } finally {
    clearTimeout(timer);
    abort.abort();
  }
}

async function store(cache, url, bytes) {
  try {
    await cache.put(url, new Response(bytes));
    // Only retire older builds of this component under this exact deployment.
    const stem = url.slice(0, url.lastIndexOf('-') + 1);
    for (const item of await cache.keys()) {
      if (item.url !== url && item.url.startsWith(stem) && /^[a-f0-9]{64}\.bin$/.test(item.url.slice(stem.length))) {
        await cache.delete(item.url);
      }
    }
  } catch { /* Disabled storage or limited quota must not block processing. */ }
}

export async function loadAsset(base, name, spec, progress) {
  const url = assetURL(base, name, spec.hash);
  let cache;
  try {
    cache = await globalThis.caches.open(CACHE);
    const hit = await cache.match(url);
    if (hit) {
      try {
        return await verify(new Uint8Array(await hit.arrayBuffer()), spec);
      } catch { await cache.delete(url); }
    }
  } catch { /* Storage is optional. */ }
  const bytes = await download(url, spec, progress);
  if (cache) void store(cache, url, bytes);
  return bytes;
}

// Login, background loading and an early import can await the same operation.
// Failed attempts release their promise so Retry starts a fresh request.
export function onceReady(task) {
  let pending;
  return () => pending ??= Promise.resolve().then(task).catch(error => {
    pending = undefined;
    throw error;
  });
}
