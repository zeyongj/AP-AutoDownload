// Managed credentials are independent of the original read-only Supervisor.
// Only the reporting service decides which actions a credential may perform.
import {prepareScanner} from '../pilot/managed.js';
import {fields, selectTotals} from '../pilot/live.js';

const endpoint = typeof __TOTALS_ENDPOINT__ === 'string' ? __TOTALS_ENDPOINT__ : '';
const encode = value => new TextEncoder().encode(value);
const check = pass => { if (!pass) throw Error('Invalid dashboard data'); };
const seatId = id => Number.isInteger(id) && id >= 1 && id <= 100;
const validVersion = n => Number.isSafeInteger(n) && n >= 0;

function summary({counts, updatedAt}) {
  if (counts === null && updatedAt === null) return {counts:null, updatedAt:null};
  check(Number.isSafeInteger(updatedAt) && updatedAt > 0 && updatedAt < 8640000000000000);
  return {counts:selectTotals(counts), updatedAt};
}

export function teamSnapshot(data) {
  check(Array.isArray(data.seats) && data.seats.length >= 4 && data.seats.length <= 100);
  const seats = data.seats.map(row => {
    const {id, enabled, version} = row;
    check(seatId(id) && typeof enabled === 'boolean' && validVersion(version));
    return {id, enabled, version, ...summary(row)};
  }).sort((a,b) => a.id - b.id);
  check(seats.every((row,i) => row.id === i + 1));

  // Never reassign legacy totals or subtract the work of revoked scanners.
  const counts = Object.fromEntries(fields.map(field => [
    field, seats.reduce((n,row) => n + (row.counts?.[field] ?? 0), 0)
  ]));
  const updatedAt = Math.max(...seats.map(row => row.updatedAt ?? 0)) || null;
  return {seats, counts, updatedAt, legacy:summary(data.legacy)};
}

export const seatName = id => id === 4 ? 'General' : 'Scanner ' + id;

export function teamCsv({seats, counts, updatedAt, checkedAt, legacy}) {
  // Fixed labels only. A blank cell distinguishes a missing report from zero.
  function line(name, access, row) {
    return [name, access, row.updatedAt ? new Date(row.updatedAt).toISOString() : '',
      ...fields.map(f => row.counts?.[f] ?? '')].join(',');
  }
  return [
    'Auto Download v0.16.0,Supervisor',
    'Last successful check UTC,' + new Date(checkedAt).toISOString(),
    ['Workspace','Access','Last update UTC',...fields].join(','),
    ...seats.map(row => line(seatName(row.id), row.enabled ? 'Enabled' : 'Revoked', row)),
    line('Team total','',{counts,updatedAt}),
    line('Legacy (excluded)','',legacy)
  ];
}

export async function openOwner(bytes, onState) {
  check(endpoint && location.protocol === 'https:' && bytes.byteLength <= 512);
  const profile = JSON.parse(new TextDecoder().decode(bytes));
  check(profile.format === 'Auto Download Owner 1' && /^[0-9a-f]{64}$/.test(profile.secret));
  const key = await crypto.subtle.importKey('raw', bytes, 'HKDF', false, ['deriveBits']);
  const bits = await crypto.subtle.deriveBits({name:'HKDF', hash:'SHA-256',
    salt:encode('Auto Download pilot 1'), info:encode('totals-owner-v1')}, key, 256);
  let token = Array.from(new Uint8Array(bits), n => n.toString(16).padStart(2,'0')).join('');
  let lastReport;
  let active, interval, pending, closed = false, saving = false;

  function close() {
    closed = true;
    token = '';
    active?.abort();
    clearInterval(interval);
    window.removeEventListener('online', wake);
    document.removeEventListener('visibilitychange', wake);
  }

  async function request(change) {
    check(!closed && !active);
    const controller = active = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 8500);
    try {
      const headers = {Authorization:'Bearer ' + token};
      if (change) headers['Content-Type'] = 'application/json';
      const response = await fetch(endpoint, {
        method:change ? 'POST' : 'GET', headers, signal:controller.signal,
        body:change ? JSON.stringify(change) : undefined, credentials:'omit', mode:'cors',
        cache:'no-store', referrerPolicy:'no-referrer', redirect:'error'
      });
      if (response.status !== 200 || !response.headers.get('content-type')?.includes('application/json')) {
        throw Object.assign(Error('Request failed'), {status:response.status});
      }
      return await response.json();
    } finally {
      clearTimeout(timeout);
      active = null;
    }
  }

  function fail(error) {
    if (closed) return;
    if ([401,403].includes(error.status)) {
      close();
      onState({status:'denied'});
    } else onState({status:'offline'});
  }

  async function load(initial) {
    if (!initial) onState({status:'refreshing'});
    try {
      const report = teamSnapshot(await request());
      if (closed) return false;
      lastReport = report;
      onState({...report, status:'current', checkedAt:Date.now()});
      return report;
    } catch (error) {
      if (initial) { close(); throw error; }
      fail(error);
      return false;
    }
  }
  function refresh() {
    if (closed || saving) return Promise.resolve(false);
    if (!pending) pending = load(false).finally(() => { pending = null; });
    return pending;
  }
  function wake() { if (!document.hidden) refresh(); }

  // Freeze the version shown at confirmation time. Never replay a write after
  // a conflict or timeout. Fetch authoritative state before enabling controls.
  async function changeSeat({id, enabled, version}) {
    check(!closed && !saving && seatId(id) && id <= lastReport.seats.length && typeof enabled === 'boolean' && validVersion(version));
    saving = true;
    try {
      if (pending && !(await pending)) return 'unknown';
      let conflict = false;
      try {
        const result = await request({id, enabled, version});
        check(result.id === id && result.enabled === enabled && result.version === version + 1);
      } catch (error) {
        if (error.status !== 409) { fail(error); return 'unknown'; }
        conflict = true;
      }
      if (closed) return 'unknown';
      const report = await load(false);
      if (!report) return 'unknown';
      const row = report.seats[id - 1];
      return conflict || row.enabled !== enabled || row.version !== version + 1 ? 'conflict' : 'saved';
    } finally { saving = false; }
  }

  async function addSeat(id, bytes) {
    if (closed || saving || !seatId(id) || id < 5) return {status:'invalid'};
    saving = true;
    try {
      if (pending && !(await pending)) return {status:'unknown'};
      if (id !== lastReport.seats.length + 1 || !lastReport.seats[3].enabled) return {status:'conflict'};
      let prepared;
      try {
        prepared = await prepareScanner(bytes,id,endpoint);
      } catch (error) {
        return {status:error.code==='connection' ? 'unknown' : 'invalid'};
      }
      if (closed) return {status:'unknown'};
      // Retrying the identical registration can only acknowledge the same
      // unused seat. Never retry with another credential or a later ID.
      for (let attempt=0;attempt<2;attempt++) {
        try {
          const result=await request(prepared.registration);
          check(result.id===id && result.version===0 && result.enabled===true);
          if (closed) return {status:'unknown'};
          await load(false);
          if (closed) return {status:'unknown'};
          return {status:'saved',file:prepared.file};
        } catch (error) {
          if (error.status===409) {
            await load(false);
            return {status:'conflict'};
          }
          if (closed || attempt || [400,401,403].includes(error.status)) {
            fail(error);
            return {status:'unknown'};
          }
        }
      }
    } finally { saving=false; }
  }

  await load(true);
  interval = setInterval(wake, 10_000);
  window.addEventListener('online', wake);
  document.addEventListener('visibilitychange', wake);
  return {refresh, close, changeSeat, addSeat};
}
