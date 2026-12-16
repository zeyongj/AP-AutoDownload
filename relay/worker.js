const MAX_BYTES = 1024;
const HEX = /^[a-f0-9]{64}$/;
const OUTCOMES = ['emails_with_pdf', 'classified_only', 'needs_review', 'processing_errors', 'linked_resends'];
const CUMULATIVE = ['unique_emails', 'duplicates_skipped', 'pdfs_created', 'pages',
  'express_unverified', 'downloads_requested'];
const FIELDS = [...OUTCOMES, 'prior_review_open', ...CUMULATIVE];

function exactKeys(obj, fields) {
  return obj !== null && typeof obj === 'object' && !Array.isArray(obj) &&
    Object.keys(obj).length === fields.length && fields.every(k => Object.hasOwn(obj, k));
}

function validCounts(c) {
  if (!exactKeys(c, FIELDS) || !FIELDS.every(k =>
    Number.isSafeInteger(c[k]) && c[k] >= 0 && c[k] <= 2147483647)) return false;
  // Each email has one current outcome. An earlier review can remain open
  // alongside an Express PDF and does not add another email to the total.
  return OUTCOMES.reduce((n, k) => n + c[k], 0) === c.unique_emails &&
    c.emails_with_pdf <= c.pdfs_created && c.pdfs_created <= c.pages &&
    c.prior_review_open <= c.emails_with_pdf && c.prior_review_open <= c.express_unverified &&
    c.express_unverified <= c.pdfs_created &&
    (c.emails_with_pdf > 0 || (c.pages === 0 && c.downloads_requested === 0)) &&
    (c.unique_emails > 0 || c.duplicates_skipped === 0);
}

function parseCounts(raw) {
  if (typeof raw !== 'string' || raw.length > MAX_BYTES) throw Error();
  const counts = JSON.parse(raw);
  // Decimal integers and the unescaped field names are the only allowed tokens.
  // This also rejects duplicate keys and fractional values rounded by JSON.parse.
  if (!validCounts(counts) || JSON.stringify(counts) !== raw.replace(/[ \n\t\r]/g, '')) throw Error();
  return counts;
}

async function readCounts(body) {
  const reader = body.getReader();
  const bytes = new Uint8Array(MAX_BYTES);
  let size = 0;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    if (size + value.byteLength > MAX_BYTES) {
      reader.cancel().catch(() => {});
      throw Error();
    }
    bytes.set(value, size);
    size += value.byteLength;
  }
  return parseCounts(new TextDecoder('utf-8', { fatal: true }).decode(bytes.subarray(0, size)));
}

function configured({ AP_ORIGIN: origin, AP_READ_HASH: read, AP_WRITE_HASH: write }) {
  try {
    const url = new URL(origin);
    return url.protocol === 'https:' && url.origin === origin &&
      HEX.test(read) && HEX.test(write) && read !== write;
  } catch {
    return false;
  }
}

async function authorized(request, expected) {
  const header = request.headers.get('authorization') || '';
  if (!header.startsWith('Bearer ') || !HEX.test(header.slice(7))) return false;
  const token = new TextEncoder().encode(header.slice(7));
  const actual = new Uint8Array(await crypto.subtle.digest('SHA-256', token));
  const wanted = Uint8Array.from(expected.match(/../g), pair => parseInt(pair, 16));
  if (crypto.subtle.timingSafeEqual) return crypto.subtle.timingSafeEqual(actual, wanted);
  // Fixed-length fallback for Web Crypto hosts without Workers' extension.
  let difference = 0;
  for (let i = 0; i < 32; i++) difference |= actual[i] ^ wanted[i];
  return difference === 0;
}

async function readLatest(db) {
  const row = await db.prepare('SELECT counts, updated_at FROM snapshot WHERE id = ?').bind(1).first();
  if (row === null) return { counts: null, updatedAt: null };
  if (!Number.isSafeInteger(row.updated_at) || row.updated_at < 1 || row.updated_at >= 8640000000000000) {
    throw Error();
  }
  return { counts: parseCounts(row.counts), updatedAt: row.updated_at };
}

async function replace(db, counts, current, respond) {
  if (current.counts) {
    if (FIELDS.every(k => current.counts[k] === counts[k])) return respond(200, { updatedAt: current.updatedAt });
    if (CUMULATIVE.some(k => counts[k] < current.counts[k])) return respond(409, { error: 'conflict' });
  }
  if (!counts.unique_emails) return respond(200, { updatedAt: null });

  // Only replace the exact version read. Concurrent first inserts race on the same primary key.
  const updatedAt = Math.max(Date.now(), (current.updatedAt ?? 0) + 1);
  const json = JSON.stringify(counts);
  const statement = current.counts
    ? db.prepare('UPDATE snapshot SET counts = ?, updated_at = ? WHERE id = ? AND updated_at = ?')
      .bind(json, updatedAt, 1, current.updatedAt)
    : db.prepare('INSERT OR IGNORE INTO snapshot (id, counts, updated_at) VALUES (?, ?, ?)')
      .bind(1, json, updatedAt);
  const result = await statement.run();
  if (result.meta.changes === 0) return respond(409, { error: 'conflict' });
  if (result.meta.changes !== 1) throw Error();
  return respond(200, { updatedAt });
}

export default {
  async fetch(request, env) {
    const headers = new Headers({
      'Cache-Control': 'private, no-store', 'Referrer-Policy': 'no-referrer',
      'X-Content-Type-Options': 'nosniff', 'Vary': 'Origin'
    });
    const respond = (status, data) => Response.json(data, { status, headers });
    const url = new URL(request.url);
    if (url.pathname !== '/api/totals') return respond(404, { error: 'path' });
    const method = request.method;
    const origin = request.headers.get('origin');
    // Public web clients share the exact configured origin. Authentication is separate.
    if (origin && origin !== 'null' && origin === env.AP_ORIGIN) {
      headers.set('Access-Control-Allow-Origin', origin);
    } else {
      return respond(403, { error: 'origin' });
    }
    if (request.url.includes('?')) return respond(400, { error: 'query' });
    if (method === 'OPTIONS') {
      headers.set('Access-Control-Allow-Methods', 'GET, POST');
      headers.set('Access-Control-Allow-Headers', 'Authorization, Content-Type');
      headers.set('Access-Control-Max-Age', '600');
      return new Response(null, { status: 204, headers });
    }
    if (method !== 'GET' && method !== 'POST') return respond(405, { error: 'method' });
    if (!configured(env)) return respond(503, { error: 'unavailable' });
    if (!await authorized(request, method === 'GET' ? env.AP_READ_HASH : env.AP_WRITE_HASH)) {
      return respond(401, { error: 'denied' });
    }

    let counts;
    if (method === 'POST') {
      const type = request.headers.get('content-type') || '';
      if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(type) || request.headers.has('content-encoding')) {
        return respond(415, { error: 'media_type' });
      }
      if (Number(request.headers.get('content-length')) > MAX_BYTES) return respond(413, { error: 'size' });
      try {
        counts = await readCounts(request.body);
      } catch {
        return respond(400, { error: 'invalid_counts' });
      }
    }

    try {
      const current = await readLatest(env.DB);
      if (method === 'GET') return respond(200, current);
      return await replace(env.DB, counts, current, respond);
    } catch {
      // Never return or log request, provider, credential or document details.
      return respond(503, { error: 'unavailable' });
    }
  }
};
