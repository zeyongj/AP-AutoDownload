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

const validId = id => Number.isInteger(id) && id >= 1 && id <= 100;
const validGrant = value => typeof value === 'string' && /^[a-zA-Z0-9+/]{208}$/.test(value);
const table = id => id > 4 ? 'added_scanners' : 'scanner_seats';
function validEnrollment(data) {
  return exactKeys(data, ['id','hash','grant']) && validId(data.id) && data.id > 4 &&
    typeof data.hash === 'string' && HEX.test(data.hash) && validGrant(data.grant);
}
const validVersion = v => Number.isSafeInteger(v) && v >= 0 && v < Number.MAX_SAFE_INTEGER;

function validChange(change) {
  return exactKeys(change, ['id', 'enabled', 'version']) && validId(change.id) &&
    typeof change.enabled === 'boolean' && validVersion(change.version);
}

function parsePayload(raw, validate) {
  if (typeof raw !== 'string' || raw.length > MAX_BYTES) throw Error();
  const data = JSON.parse(raw);
  // Only canonical keys and schema-validated fields, including fixed-length grants.
  // This also rejects duplicate keys and fractional values rounded by JSON.parse.
  if (!validate(data) || JSON.stringify(data) !== raw.replace(/[ \n\t\r]/g, '')) throw Error();
  return data;
}

async function readPayload(body, validate) {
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
  return parsePayload(new TextDecoder('utf-8', { fatal: true }).decode(bytes.subarray(0, size)), validate);
}

// Old installations can run without managed access. If configured, every
// verifier must be distinct, including the two legacy roles.
function credentials(env, method) {
  const { AP_ORIGIN: origin, AP_READ_HASH: read, AP_WRITE_HASH: write,
    AP_OWNER_HASH: owner, AP_SEATS: seats } = env;
  const url = new URL(origin);
  if (url.protocol !== 'https:' || url.origin !== origin) throw Error();
  const roles = [{ role: 'legacy', hash: method === 'GET' ? read : write }];
  const hashes = [read, write];
  if (owner !== undefined || seats !== undefined) {
    const entries = JSON.parse(seats);
    if (!Array.isArray(entries) || entries.length !== 4 ||
        !entries.every(e => exactKeys(e, ['id', 'hash', 'grant']) && validId(e.id) && e.id <= 4 && validGrant(e.grant)) ||
        new Set(entries.map(e => e.id)).size !== 4) throw Error();
    hashes.push(owner, ...entries.map(e => e.hash));
    roles.push({ role: 'owner', hash: owner }, ...entries.map(e => ({ role: 'seat', ...e })));
  }
  if (new Set(hashes).size !== hashes.length ||
      hashes.some(h => typeof h !== 'string' || !HEX.test(h))) throw Error();
  return roles;
}

function matches(actual, expected) {
  const wanted = Uint8Array.from(expected.match(/../g), pair => parseInt(pair, 16));
  if (crypto.subtle.timingSafeEqual) return crypto.subtle.timingSafeEqual(actual, wanted);
  // Fixed-length fallback for Web Crypto hosts without Workers' extension.
  let difference = 0;
  for (let i = 0; i < 32; i++) difference |= actual[i] ^ wanted[i];
  return difference === 0;
}

async function authenticate(request, roles, env) {
  const header = request.headers.get('authorization') || '';
  if (!header.startsWith('Bearer ') || !HEX.test(header.slice(7))) return null;
  const token = new TextEncoder().encode(header.slice(7));
  const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', token));
  // Compare all candidate verifiers. A Scanner never supplies its own seat ID.
  const known = roles.filter(r => matches(digest, r.hash))[0];
  if (known || !env.AP_SEATS) return known;
  const hash = Array.from(digest, b => b.toString(16).padStart(2,'0')).join('');
  // Do not allow either legacy role to fall through on its wrong HTTP method.
  if (hash === env.AP_READ_HASH || hash === env.AP_WRITE_HASH) return null;
  const row = await env.DB.prepare(
    'SELECT id, verifier AS hash, wrapped AS grant FROM added_scanners WHERE verifier=?'
  ).bind(hash).first();
  if (!row) return null;
  if (!validEnrollment(row) || !matches(digest,row.hash)) throw Error();
  return {role:'seat', id:row.id, grant:row.grant};
}

function snapshot(row) {
  if (row === null || (row.counts === null && row.updated_at === null)) {
    return { counts: null, updatedAt: null };
  }
  if (!Number.isSafeInteger(row.updated_at) || row.updated_at < 1 || row.updated_at >= 8640000000000000) {
    throw Error();
  }
  return { counts: parsePayload(row.counts, validCounts), updatedAt: row.updated_at };
}

async function readLatest(db) {
  return snapshot(await db.prepare('SELECT counts, updated_at FROM snapshot WHERE id = ?').bind(1).first());
}

// An unused seat starts enabled with no shared history. The schema migration
// contains no data. Insert the defaults on the first write and never replace
// an existing row, even when access changes race the first upload.
async function ensureSeat(db, id) {
  await db.prepare('INSERT OR IGNORE INTO scanner_seats (id) VALUES (?)').bind(id).run();
}

function seatState(row, id) {
  if (row === null) return { id, enabled: true, version: 0, ...snapshot(null) };
  if (row.id !== id || ![0, 1].includes(row.enabled) || !validVersion(row.version)) throw Error();
  return { id, enabled: row.enabled === 1, version: row.version, ...snapshot(row) };
}

async function readSeat(db, id, writing = false) {
  const row = await db.prepare(`SELECT id, enabled, version, counts, updated_at FROM ${table(id)} WHERE id = ?`)
    .bind(id).first();
  if (row === null && id > 4) throw Error();
  if (row === null && writing) {
    await ensureSeat(db, id);
    // The access flag, version and timestamp are checked in the update too.
    // Reload here in case another request inserted a revoked row first.
    return readSeat(db, id);
  }
  return seatState(row, id);
}

async function dashboard(db) {
  const { results } = await db.prepare(
    'SELECT id, enabled, version, counts, updated_at FROM scanner_seats UNION ALL ' +
    'SELECT id, enabled, version, counts, updated_at FROM added_scanners ORDER BY id').all();
  const seats = [1, 2, 3, 4].map(id => seatState(results.find(row => row.id === id) ?? null, id));
  for (const row of results) {
    if (row.id <= 4) continue;
    if (row.id !== seats.length + 1 || !validId(row.id)) throw Error();
    seats.push(seatState(row, row.id));
  }
  return { seats, legacy: await readLatest(db) };
}

async function enroll(env, data, respond) {
  const {id, hash, grant} = data;
  const reserved = [env.AP_READ_HASH, env.AP_WRITE_HASH, env.AP_OWNER_HASH,
    ...JSON.parse(env.AP_SEATS).map(row => row.hash)];
  if (reserved.includes(hash)) return respond(400, {error:'invalid_change'});
  // Allocate exactly the next ID. A stale Owner cannot overwrite a changed
  // or revoked seat. Registration is independent of all workload writes.
  const result = await env.DB.prepare(
    'INSERT OR IGNORE INTO added_scanners(id,verifier,wrapped) SELECT ?,?,? ' +
    'WHERE ?=(SELECT coalesce(max(id),4)+1 FROM added_scanners) ' +
    'AND NOT EXISTS (SELECT 1 FROM scanner_seats WHERE id=4 AND enabled=0)'
  ).bind(id,hash,grant,id).run();
  if (result.meta.changes === 0) {
    // Resolve a lost acknowledgement only for this exact, unused grant.
    const match = await env.DB.prepare('SELECT id FROM added_scanners WHERE id=? AND ' +
      'verifier=? AND wrapped=? AND version=0 AND counts IS NULL').bind(id,hash,grant).first();
    if (!match) return respond(409, {error:'conflict'});
  } else if (result.meta.changes !== 1) throw Error();
  return respond(200, {id, enabled:true, version:0});
}

async function changeAccess(db, change, respond) {
  const { id, enabled, version } = change;
  if (id <= 4) await ensureSeat(db, id);
  else if (!await db.prepare('SELECT id FROM added_scanners WHERE id=?').bind(id).first())
    return respond(400, {error:'invalid_change'});
  // Access changes have a separate version from count changes so a busy
  // Scanner cannot block revocation. A stale UI never reactivates a seat.
  const result = await db.prepare(
    `UPDATE ${table(id)} SET enabled = ?, version = version + 1 WHERE id = ? AND version = ? AND enabled <> ?`)
    .bind(Number(enabled), id, version, Number(enabled)).run();
  if (result.meta.changes === 0) return respond(409, { error: 'conflict' });
  if (result.meta.changes !== 1) throw Error();
  return respond(200, { id, enabled, version: version + 1 });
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
  let statement;
  if (current.id) {
    // Check access again inside the write, including the disable/re-enable
    // race. SQLite IS compares both an initial NULL and later timestamps.
    statement = db.prepare(`UPDATE ${table(current.id)} SET counts = ?, updated_at = ? ` +
      'WHERE id = ? AND enabled = 1 AND version = ? AND updated_at IS ?')
      .bind(json, updatedAt, current.id, current.version, current.updatedAt);
  } else {
    statement = current.counts
      ? db.prepare('UPDATE snapshot SET counts = ?, updated_at = ? WHERE id = ? AND updated_at = ?')
        .bind(json, updatedAt, 1, current.updatedAt)
      : db.prepare('INSERT OR IGNORE INTO snapshot (id, counts, updated_at) VALUES (?, ?, ?)')
        .bind(1, json, updatedAt);
  }
  const result = await statement.run();
  if (result.meta.changes === 0) {
    if (current.id && !(await readSeat(db, current.id)).enabled) return respond(403, { error: 'denied' });
    return respond(409, { error: 'conflict' });
  }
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
    let access;
    try {
      access = await authenticate(request, credentials(env, method), env);
    } catch {
      return respond(503, { error: 'unavailable' });
    }
    if (!access) return respond(401, { error: 'denied' });
    const owner = access.role === 'owner';
    let data;
    if (method === 'POST') {
      const type = request.headers.get('content-type') || '';
      if (!/^application\/json(?:\s*;\s*charset=utf-8)?$/i.test(type) || request.headers.has('content-encoding')) {
        return respond(415, { error: 'media_type' });
      }
      if (Number(request.headers.get('content-length')) > MAX_BYTES) return respond(413, { error: 'size' });
      try {
        data = await readPayload(request.body, owner ? obj => validChange(obj) || validEnrollment(obj) : validCounts);
      } catch {
        return respond(400, { error: owner ? 'invalid_change' : 'invalid_counts' });
      }
    }

    try {
      if (owner) {
        if (method === 'GET') return respond(200, await dashboard(env.DB));
        if (validEnrollment(data)) return await enroll(env, data, respond);
        return await changeAccess(env.DB, data, respond);
      }
      if (access.role === 'seat') {
        const seat = await readSeat(env.DB, access.id, method === 'POST');
        if (!seat.enabled) return respond(403, { error: 'denied' });
        if (method === 'GET') return respond(200, { id: seat.id, grant: access.grant });
        return await replace(env.DB, data, seat, respond);
      }
      const current = await readLatest(env.DB);
      if (method === 'GET') return respond(200, current);
      return await replace(env.DB, data, current, respond);
    } catch {
      // Never return or log request, provider, credential or document details.
      return respond(503, { error: 'unavailable' });
    }
  }
};
