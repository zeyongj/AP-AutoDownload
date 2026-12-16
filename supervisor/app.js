import { openSupervisor, fields } from '../pilot/live.js';

const $ = id => document.getElementById(id);
const labels = Array.from(document.querySelectorAll('[data-zh]'), node => [node, node.textContent]);
const outcomes = Array.from(document.querySelectorAll('[data-outcome]'));
const t = (en, cn) => zh ? cn : en;
const idleLimit = 20 * 60_000;
let zh = false;
let session, snapshot, loginMessage, lastActivity;
let generation = 0;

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
  const metrics = { ...c, needs_attention:c.needs_review + c.prior_review_open + c.processing_errors };
  for (const item of document.querySelectorAll('[data-metric]')) {
    const value = metrics[item.dataset.metric];
    item.textContent = value.toLocaleString(document.documentElement.lang);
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
  const node = $(id);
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
  $('refresh').disabled = status === 'refreshing';
  $('export').disabled = !counts || unreachable;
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
  if (next.status === 'waiting') {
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
    if (!file.name.toLowerCase().endsWith('.supervisor')) throw Error();
    const connection = await openSupervisor(file, next => {
      if (attempt === generation) receive(next);
    });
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

$('export').onclick = () => {
  if (!session || !snapshot.counts || snapshot.status === 'offline' || isStale()) return;
  const data = [
    'Auto Download v0.13.1,Supervisor',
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
