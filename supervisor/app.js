import { openSupervisor, fields } from '../pilot/live.js';
import { openOwner, seatName, teamCsv } from './managed.js';

const $ = id => document.getElementById(id);
const labels = Array.from(document.querySelectorAll('[data-zh]'), node => [node, node.textContent]);
const outcomes = Array.from(document.querySelectorAll('[data-outcome]'));
const t = (en, cn) => zh ? cn : en;
const idleLimit = 20 * 60_000;
let zh = false;
let session, snapshot, loginMessage, lastActivity;
let generation = 0;
let accessChange, feedback, busy = false;
const attention = c => c.needs_review + c.prior_review_open + c.processing_errors;
const formatted = value => value.toLocaleString(document.documentElement.lang);
const workspace = id => t(seatName(id), id === 4 ? '通用' : '扫描员 ' + id);

function language() {
  document.documentElement.lang = zh ? 'zh-CN' : 'en';
  document.title = t('Auto Download · Supervisor', 'Auto Download · 主管');
  for (const [node, english] of labels) node.textContent = t(english, node.dataset.zh);
  $('lang').textContent = t('中文', 'English');
  $('lang').setAttribute('aria-label', t('Switch to Chinese', '切换至英文'));
  $('loginStatus').textContent = loginMessage ? t(...loginMessage) : '';
  if (session) render();
}

// Select only documented counters. Neither the service response nor its property
// names are interpolated into HTML, copied to a file or kept in browser storage.
function accept(counts) {
  const selected = {};
  for (const field of fields) {
    const value = counts?.[field];
    if (!Number.isSafeInteger(value) || value < 0 || value > 2147483647) return null;
    selected[field] = value;
  }
  return selected;
}

function renderCounts(c) {
  const metrics = { ...c, needs_attention:attention(c) };
  for (const item of document.querySelectorAll('[data-metric]')) {
    const value = metrics[item.dataset.metric];
    item.textContent = formatted(value);
    item.classList.toggle('long', item.textContent.length > 7);
  }
  const percent = new Intl.NumberFormat(document.documentElement.lang, {
    style:'percent', maximumFractionDigits:1
  });
  const arcs = [];
  let offset = 0;
  for (const row of outcomes) {
    const fraction = c.unique_emails ? c[row.dataset.outcome] / c.unique_emails : 0;
    row.querySelector('.share').textContent = c.unique_emails ? percent.format(fraction) : '—';
    if (!fraction) continue;
    const arc = document.createElementNS('http://www.w3.org/2000/svg', 'circle');
    const length = fraction * 100;
    arc.dataset.outcome = row.dataset.outcome;
    arc.setAttribute('cx', 50);
    arc.setAttribute('cy', 50);
    arc.setAttribute('r', 42);
    arc.setAttribute('pathLength', 100);
    arc.setAttribute('stroke-dasharray', length + ' ' + (100 - length));
    arc.setAttribute('stroke-dashoffset', -offset);
    arcs.push(arc);
    offset += length;
  }
  $('segments').replaceChildren(...arcs);
}

const validDate = ms => Number.isSafeInteger(ms) && ms > 0 && ms < 8640000000000000;
function setTime(id, ms) {
  const node = typeof id === 'string' ? $(id) : id;
  if (!validDate(ms)) {
    node.textContent = '—';
    node.removeAttribute('datetime');
    return;
  }
  const date = new Date(ms);
  node.dateTime = date.toISOString();
  node.textContent = date.toLocaleString(t('en-CA', 'zh-CN'), {
    month:'short', day:'numeric', hour:'2-digit', minute:'2-digit', second:'2-digit', hour12:false
  });
}

const metricLabels = {
  unique_emails:['Unique emails','去重邮件'], emails_with_pdf:['Emails with PDFs','已生成 PDF 的邮件'],
  classified_only:['Classified only','仅分类'], needs_review:['Needs review','待复核'],
  prior_review_open:['Prior reviews still open','未结的原复核项'], processing_errors:['Processing errors','处理错误'],
  linked_resends:['Linked resends','已关联重发'], duplicates_skipped:['Duplicates skipped','重复跳过'],
  pdfs_created:['PDFs created','生成 PDF'], pages:['Total pages','总页数'],
  express_unverified:['Express PDFs','极速 PDF'], downloads_requested:['Download requests','下载请求']
};
function renderDetails(grid, counts) {
  grid.replaceChildren();
  if (!counts) return;
  for (const field of fields) {
    const pair = document.createElement('div');
    const key = document.createElement('dt'), value = document.createElement('dd');
    key.textContent = t(...metricLabels[field]);
    value.textContent = formatted(counts[field]);
    pair.append(key, value);
    grid.append(pair);
  }
}

// Keep the same controls between polls, including open rows and keyboard focus.
function seatRow(id) {
  const existing = $('seat' + id);
  if (existing) return existing;
  const copy = $('seatTemplate').content.cloneNode(true);
  const row = copy.firstElementChild, detail = copy.lastElementChild;
  row.id = 'seat' + id;
  row.dataset.seat = id;
  detail.id = 'detail' + id;
  const name = row.querySelector('.seatName');
  name.setAttribute('aria-controls', detail.id);
  name.onclick = () => {
    detail.hidden = !detail.hidden;
    name.setAttribute('aria-expanded', String(!detail.hidden));
  };
  row.querySelector('.seatAction').onclick = () => confirmChange(id);
  $('seatRows').append(copy);
  return row;
}

function renderTeam() {
  const {seats, legacy, counts} = snapshot;
  const enabled = seats.filter(s => s.enabled).length;
  $('enabledCount').textContent = t(enabled + ' of 4 enabled', '已启用 ' + enabled + ' / 4');
  const headings = $('team').querySelectorAll('thead th');
  for (const {id, enabled, counts:c, updatedAt} of seats) {
    const row = seatRow(id);
    row.dataset.enabled = String(enabled);
    const name = row.querySelector('.seatName');
    name.querySelector('span').textContent = workspace(id);
    name.disabled = !c;
    Array.from(row.cells).forEach((cell,i) => { cell.dataset.heading = headings[i].textContent; });
    const values = c && [c.unique_emails,c.pdfs_created,attention(c),c.downloads_requested];
    row.querySelectorAll('.value').forEach((node,i) => {
      node.textContent = c ? formatted(values[i]) : '—';
      node.classList.toggle('attention', i === 2 && !!values?.[i]);
    });
    const bar = row.querySelector('progress');
    bar.max = counts.unique_emails || 1;
    bar.value = c?.unique_emails || 0;
    const time = row.querySelector('time');
    setTime(time, updatedAt);
    if (!updatedAt) time.textContent = t('No report yet','暂无记录');
    row.querySelector('.access').textContent = enabled ? t('Enabled','已启用') : t('Revoked','已撤销');
    const action = row.querySelector('.seatAction');
    action.textContent = enabled ? t('Revoke','撤销') : t('Restore','恢复');
    action.setAttribute('aria-label', action.textContent + ' · ' + workspace(id));
    renderDetails($('detail' + id).querySelector('dl'), c);
  }
  $('legacyTime').textContent = legacy.updatedAt ?
    t('Last update · ','上次更新 · ') + new Date(legacy.updatedAt).toLocaleString(document.documentElement.lang) :
    t('No reports received.','尚未收到统计。');
  renderDetails($('legacy').querySelector('dl'), legacy.counts);
  $('accessFeedback').textContent = feedback ? t(...feedback) : '';
}

function confirmChange(id) {
  if (!session?.changeSeat || busy || isStale() || snapshot.status === 'offline') return;
  const seat = snapshot.seats[id - 1];
  // Keep the exact decision the owner saw, even if another session acts first.
  const revoke = seat.enabled;
  accessChange = {id,enabled:!revoke,version:seat.version};
  $('confirmTitle').textContent = revoke ?
    t('Revoke access for ' + workspace(id) + '?', '撤销' + workspace(id) + '的权限？') :
    t('Restore access for ' + workspace(id) + '?', '恢复' + workspace(id) + '的权限？');
  $('confirmCopy').textContent = revoke ? t(
    'This blocks new sign-ins and reporting for this workspace. Open sessions lock at their next access check. Existing totals, downloaded files and other scanners stay unchanged.',
    '该工作区将无法登录或上报统计，已打开的会话将在下一次权限检查时锁定。已有统计、已下载的文件及其他扫描员不受影响。'
  ) : t(
    'Anyone with a copy of this workspace’s access file will be able to use it again. Existing totals are kept. Other scanners stay unchanged.',
    '持有该工作区访问文件副本的人都能再次使用。保留现有统计，其他扫描员不受影响。'
  );
  $('confirm').textContent = revoke ? t('Revoke access','撤销权限') : t('Restore access','恢复权限');
  $('confirm').className = revoke ? 'danger' : 'primary';
  $('confirmAccess').showModal();
}
$('cancel').onclick = () => $('confirmAccess').close();
$('confirmAccess').onclose = () => { accessChange = null; };
$('confirm').onclick = async () => {
  const change = accessChange, current = session;
  $('confirmAccess').close();
  if (!change || !current?.changeSeat || busy || isStale() || snapshot.status === 'offline') return;
  busy = true;
  feedback = ['Saving access change…','正在更新权限…'];
  render();
  const result = await current.changeSeat(change).catch(() => 'unknown');
  if (session !== current) return;
  busy = false;
  if (result === 'saved') {
    feedback = [seatName(change.id) + (change.enabled ? ' access restored.' : ' access revoked.'),
      (change.id === 4 ? '通用' : '扫描员 ' + change.id) + (change.enabled ? '权限已恢复。' : '权限已撤销。')];
  } else if (result === 'conflict') {
    feedback = ['Access changed elsewhere. Check the latest status before trying again.',
      '权限已在其他地方更改。请先核对最新状态。'];
  } else {
    feedback = ['Could not confirm the change. Refresh to check the current access status.',
      '无法确认操作结果。请刷新查看当前权限。'];
  }
  render();
};

function isStale() {
  return snapshot.checkedAt && Date.now() - snapshot.checkedAt > 45_000;
}

function renderStatus() {
  const {status, checkedAt, updatedAt, counts} = snapshot;
  const view = status === 'offline' ? 'offline' : isStale() ? 'stale' : status;
  const label = {
    current:t('Auto-refresh · 10s', '每 10 秒刷新'),
    waiting:t('Waiting for totals', '等待首次同步'),
    refreshing:t('Checking…', '检查中…'),
    offline:t('Connection lost', '连接中断'),
    stale:t('Check overdue', '检查已超时')
  }[view];
  $('syncStatus').dataset.status = view;
  $('statusLabel').textContent = label;
  setTime('checkedAt', checkedAt);
  setTime('updatedAt', updatedAt);
  const warning = $('notice');
  const unreachable = view === 'offline' || view === 'stale';
  warning.hidden = !counts || !unreachable;
  warning.textContent = warning.hidden ? '' : t(
    'Showing the last available totals. Recent changes may be missing. Check your connection and refresh.',
    '当前显示上次成功获取的统计，可能缺少最新变动。请检查网络并刷新。'
  );
  $('refresh').disabled = busy || status === 'refreshing';
  $('export').disabled = busy || !counts || unreachable;
  for (const action of $('seatRows').querySelectorAll('.seatAction')) action.disabled = busy || unreachable;
  $('confirm').disabled = busy || unreachable;
  if (!counts) {
    $('emptyHeading').textContent = unreachable ? t('Totals unavailable', '暂时无法获取统计')
      : view === 'refreshing' ? t('Checking for updates…', '正在检查更新…')
      : t('Waiting for the first update', '等待首次同步');
    $('emptyCopy').textContent = unreachable
      ? t('Check your connection and select Refresh to try again.', '请检查网络，点击“刷新”重试。')
      : t('Totals will appear here when the scanner shares the first update.', '扫描员首次同步后，统计将显示在此处。');
  }
}

function render() {
  const owner = !!snapshot.seats;
  $('team').hidden = $('legacy').hidden = !owner;
  $('scope').textContent = owner ?
    t('Team totals · 3 scanners and General', '团队累计 · 3 个扫描员工作区和通用工作区') :
    t('Legacy workspace · Read only', '旧工作区 · 只读');
  $('emailLabel').textContent = owner ? t('Emails processed','已处理邮件') : t('Unique emails','去重邮件');
  $('lastLabel').textContent = owner ? t('Last team update','上次团队更新') : t('Last sync','上次同步');
  if (owner) renderTeam();
  renderStatus();
  $('empty').hidden = Boolean(snapshot.counts);
  $('totals').hidden = !snapshot.counts;
  if (snapshot.counts) renderCounts(snapshot.counts);
}

function lock(message) {
  ++generation;
  const previous = session;
  session = null;
  snapshot = null;
  previous?.close();
  $('confirmAccess').close();
  busy = false;
  feedback = accessChange = null;
  $('seatRows').replaceChildren();
  $('legacy').open = false;
  $('legacy').querySelector('dl').replaceChildren();
  for (const id of ['enabledCount','accessFeedback','legacyTime','scope','confirmTitle','confirmCopy']) $(id).textContent = '';
  $('workspace').hidden = true;
  $('lock').hidden = true;
  $('gate').hidden = false;
  $('unlock').disabled = false;
  $('credential').value = '';
  $('loginStatus').classList.remove('working');
  $('segments').replaceChildren();
  for (const node of document.querySelectorAll('[data-metric], .share')) node.textContent = '';
  setTime('checkedAt', null);
  setTime('updatedAt', null);
  loginMessage = message;
  zh = false;
  language();
  $('unlock').focus();
}

function receive(next) {
  if (next.status === 'denied') {
    lock(['Access denied. Choose the current .supervisor file.', '访问被拒绝。请使用当前有效的 .supervisor 文件。']);
    return;
  }
  if (next.seats) {
    snapshot = next;
  } else if (next.status === 'waiting') {
    snapshot = {status:'waiting', counts:null, updatedAt:null, checkedAt:next.checkedAt};
  } else if (next.status === 'refreshing' || next.status === 'offline') {
    snapshot = {...snapshot, status:next.status};
  } else {
    const counts = accept(next.counts);
    if (next.status === 'current' && counts && validDate(next.updatedAt) && validDate(next.checkedAt)) {
      snapshot = {status:'current', counts, updatedAt:next.updatedAt, checkedAt:next.checkedAt};
    } else {
      snapshot = {...snapshot, status:'offline'};
    }
  }
  if (session) render();
}

$('lang').onclick = () => { zh = !zh; language(); };
$('lock').onclick = () => lock();
$('unlock').onclick = () => $('credential').click();
$('credential').onchange = async event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file || session || $('unlock').disabled) return;
  const attempt = ++generation;
  $('unlock').disabled = true;
  $('loginStatus').classList.add('working');
  loginMessage = ['Checking access…', '正在验证访问权限…'];
  language();
  snapshot = {status:'refreshing', counts:null, checkedAt:null, updatedAt:null};
  try {
    if (!file.name.toLowerCase().endsWith('.supervisor') || file.size > 512) throw Error();
    const bytes = await file.arrayBuffer();
    if (attempt !== generation) return;
    const owner = JSON.parse(new TextDecoder().decode(bytes)).format === 'Auto Download Owner 1';
    const update = next => { if (attempt === generation) receive(next); };
    const connection = owner ? await openOwner(bytes, update) : await openSupervisor(file, update);
    if (attempt !== generation) { connection.close(); return; }
    session = connection;
    lastActivity = Date.now();
    loginMessage = null;
    $('gate').hidden = true;
    $('workspace').hidden = false;
    $('lock').hidden = false;
    render();
    $('dashboardTitle').focus();
  } catch {
    if (attempt !== generation) return;
    loginMessage = ['Unable to open the dashboard. Check the .supervisor file and your connection.',
      '无法打开仪表盘，请检查 .supervisor 文件及网络连接。'];
    $('unlock').disabled = false;
    $('loginStatus').classList.remove('working');
    language();
  }
};

$('refresh').onclick = async () => {
  if (!session) return;
  const attempt = generation;
  try {
    await session.refresh();
  } catch {
    if (attempt === generation) receive({status:'offline'});
  }
};

$('export').onclick = async () => {
  if (!session || busy || !snapshot.counts || snapshot.status === 'offline' || isStale()) return;
  if (snapshot.seats) {
    const current = session;
    busy = true;
    renderStatus();
    const fresh = await current.refresh();
    if (session !== current) return;
    busy = false;
    renderStatus();
    if (!fresh) return;
  }
  const data = snapshot.seats ? teamCsv(snapshot) : [
    'Auto Download v0.15.0,Supervisor',
    'Last sync UTC,' + new Date(snapshot.updatedAt).toISOString(),
    'Last successful check UTC,' + new Date(snapshot.checkedAt).toISOString(),
    'Metric,Count',
    ...fields.map(field => field + ',' + snapshot.counts[field])
  ];
  const url = URL.createObjectURL(new Blob(['\ufeff' + data.join('\r\n') + '\r\n'], {type:'text/csv;charset=utf-8'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'Supervisor-summary-' + new Date().toISOString().slice(0, 10) + '.csv';
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30_000);
};

function checkIdle() {
  if (!session) return;
  if (Date.now() - lastActivity >= idleLimit) {
    lock(['Locked after 20 minutes of inactivity.', '空闲 20 分钟后已锁定。']);
  } else if (isStale() && $('syncStatus').dataset.status !== 'stale') {
    renderStatus();
  }
}
for (const type of ['pointerdown','keydown','wheel']) {
  document.addEventListener(type, () => { checkIdle(); lastActivity = Date.now(); }, {passive:true});
}
for (const type of ['dragover','drop']) window.addEventListener(type, event => event.preventDefault());
document.addEventListener('visibilitychange', checkIdle);
window.addEventListener('pagehide', () => lock());
setInterval(checkIdle, 5_000);
language();
