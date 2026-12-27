import {$, $$, api, busy, cameraPanel, date, esc, fmt, guide, icon, notify,
        picker, ready, setupCamera, state} from './ui.js';
import {capturePage, recordingPage} from './capture.js';
import {experimentPage} from './review.js';

const main = $('#main');
let page, routing = 0, pending = false, currentView = '';

function heading(title) {
  return `<div class="row heading"><h1>${title}</h1>
    <a class="button primary" href="#new">${icon('plus')}New experiment</a></div>`;
}

function table(items, empty) {
  const rows = items.map(item => {
    const status = item.stale ? 'Review changed' : item.published ? 'Published' :
      item.latest ? 'Analyzed' : item.stopped_early ? 'Stopped early' : 'Captured';
    return `<a class="table-row" href="#experiment/${item.id}/review">
      <strong>${esc(item.name)}</strong><span>${esc(state.options.tests[item.test]?.[0])}</span>
      <time datetime="${esc(item.captured_at)}">${date(item.captured_at)}</time>
      <span class="badge ${item.stale ? 'warning' : item.published || item.latest ? 'done' : ''}">
      ${item.published || (item.latest && !item.stale) ? icon('check') : ''}${status}</span>${icon('chevron')}</a>`;
  });
  if (!items.length) return `<div class="empty">${empty}</div>`;
  return `<div class="table"><div class="table-row table-header">
    <span>Experiment</span><span>Test</span><span>Captured</span><span>Status</span></div>${rows.join('')}</div>`;
}

function showList(library, recent) {
  const items = library.items;
  const area = $('#list');
  const message = library.unavailable.length ?
    `<p class="problem">Unable to read ${library.unavailable.length} capture records. Check the files on the Pi.</p>` : '';
  const empty = '<strong>No experiments yet</strong><span>Choose New experiment to record your first test.</span>';
  if (recent) {
    area.innerHTML = message + table(items.slice(0, 4), empty);
    return;
  }
  area.innerHTML = `<div class="filters">
    <label class="search">${icon('search')}<input type="search" aria-label="Search experiments" placeholder="Search experiments"></label>
    <select aria-label="Filter by test"><option value="">All tests</option>${Object.entries(state.options.tests).map(
      ([id, test]) => `<option value="${id}">${esc(test[0])}</option>`).join('')}</select></div>
    ${message}<div id="filtered"></div>`;
  const filter = () => {
    const text = $('input', area).value.trim().toLowerCase();
    const kind = $('select', area).value;
    $('#filtered').innerHTML = table(items.filter(r => (!kind || kind === r.test) &&
      (r.name.toLowerCase().includes(text) || r.id.includes(text))), items.length ? 'No matching experiments.' : empty);
  };
  $('input', area).oninput = filter;
  $('select', area).onchange = filter;
  filter();
}

function livePage(library) {
  main.innerHTML = heading('Live inspection') + `<div class="split">
    ${cameraPanel()}
    <aside class="panel checks">
      <div class="panel-title"><h2>Board checks</h2>
        <button class="plain" id="checks-help" aria-label="Explain board checks">${icon('help')}</button></div>
      <dl>${[['scan','Markers'],['motion','Motion'],['target','Alignment'],['sun','Lighting'],['pulse','Edge activity']]
        .map(([symbol,label]) => `<div><dt>${icon(symbol)}${label}</dt><dd id="check-${symbol}">—</dd></div>`).join('')}</dl>
      <h2>Changed squares</h2><p id="changes"></p>
      <button type="button" class="wide" id="reference">${icon('scan')}Set reference</button>
      <p class="help" id="reason" hidden></p>
    </aside></div>
    <div class="row subhead"><h2>Recent experiments</h2><a href="#experiments">View all ${icon('arrow')}</a></div>
    <section id="list"></section>`;
  showList(library, true);
  const camera = setupCamera();
  $('#checks-help').onclick = guide;
  $('#reference').onclick = () => picker(state.controls, async empty => {
    await api('reference', {empty});
    state.controls = empty;
  }, true);
  function check(key, value, level = '') {
    const target = $('#check-' + key);
    target.textContent = value;
    target.className = level;
  }
  return {destroy: camera.destroy, update(s) {
    camera.update(s);
    const ok = s.fresh && !s.recording;
    const markers = ok ? s.markers?.length : undefined;
    const missing = !ok || markers !== 4;
    check('scan', markers == null ? '—' : markers + ' of 4', missing ? 'warn' : 'good');
    check('motion', missing ? '—' : s.still ? 'Still' : s.motion >= 3 ? 'Moving' : 'Settling',
          !missing && s.still ? 'good still' : '');
    check('target', !ok || s.alignment_error == null ? '—' : fmt(s.alignment_error) + ' px',
          s.alignment_error > 5 ? 'warn' : 'numeric');
    const none = !ok || s.reference ? '—' : 'No reference';
    check('sun', !ok || s.lighting_ok == null ? none : s.lighting_ok ? 'Fit passed' : 'Uncertain',
          !ok || s.lighting_ok == null ? 'numeric' : s.lighting_ok ? 'good' : 'warn');
    check('pulse', !ok || s.edge_score == null ? none : (s.edge_warning ? 'High · ' : 'Low · ') + fmt(s.edge_score),
          s.edge_warning ? 'warn' : 'numeric');
    $('#changes').textContent = !ok || missing || (s.reference && !s.candidates) ? s.state :
      !s.reference ? 'Set a clear reference to compare the board as you move pieces.' :
      s.candidates.length ? s.candidates.join('  ·  ') : 'No squares above the change threshold.';
    const reason = !ok || missing ? '' : s.lighting_ok === false ? 'Lighting fit is uncertain. Check your empty squares.' :
      !s.still ? 'Wait for stillness before setting a reference.' : '';
    $('#reason').textContent = reason;
    $('#reason').hidden = !reason;
    $('#reference').disabled = !ready(s);
  }};
}

function isCapture(s) { return busy(s) && s.job.kind === 'capture'; }

async function route() {
  if (page?.canLeave && !page.canLeave()) {
    history.replaceState(null, '', currentView);
    return;
  }
  currentView = location.href;
  const generation = ++routing;
  page?.destroy?.();
  page = null;
  $('#modal').close();
  const [name = 'live', id, tab = 'review'] = (location.hash.slice(1) || 'live').split('/');
  const live = name === 'live';
  for (const link of $$('nav a')) {
    if (live === (link.hash === '#live')) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  main.innerHTML = '<p role="status">Opening workspace…</p>';
  try {
    if (name === 'recording') {
      if (isCapture(state.live)) page = recordingPage(main);
      else if (state.live.job?.id === id && state.live.job.state === 'failed') {
        notify(state.live.job.message, true);
        return location.replace('#new');
      } else return location.replace('#experiment/' + id + '/review');
    } else if (name === 'experiment' || name === 'new') {
      if (name === 'new' && isCapture(state.live)) return location.replace('#recording/' + state.live.job.id);
      const meta = id ? await api('experiments/' + encodeURIComponent(id)) : null;
      if (generation !== routing) return;
      page = name === 'new' ? capturePage(main, meta) : experimentPage(main, meta, tab);
    } else {
      const library = await api('experiments');
      if (generation !== routing) return;
      if (live) page = livePage(library);
      else {
        main.innerHTML = heading('Experiments') + '<section id="list"></section>';
        showList(library, false);
        page = {};
      }
    }
    document.title = 'ChessVision · ' + $('h1', main).textContent;
    page.update?.(state.live);
    main.focus({preventScroll: true});
    window.scrollTo(0, 0);
  } catch (e) {
    if (generation !== routing) return;
    main.innerHTML = `<h1>Unable to open this view</h1><p class="problem">${esc(e.message)}</p>
      <div class="actions"><button id="retry">Retry</button><a href="#live">Live inspection</a></div>`;
    $('#retry').onclick = route;
  }
}

function showStatus(s) {
  const flag = $('#connection');
  flag.className = s.fresh ? 'connected' : 'offline';
  $('span', flag).textContent = s.fresh ? 'Pi connected' : s.disconnected ? 'Disconnected' : 'Camera paused';
  const banner = $('#return');
  banner.hidden = !busy(s) || (s.job.kind === 'capture' && location.hash.startsWith('#recording/')) ||
    (s.job.kind !== 'capture' && location.hash.startsWith('#experiment/' + s.job.id)) || ['reference','refresh'].includes(s.job.kind);
  if (!banner.hidden) {
    const link = s.job.kind === 'capture' ? '#recording/' + s.job.id :
      '#experiment/' + s.job.id + (s.job.kind === 'analyze' ? '/analysis' : '/publish');
    banner.innerHTML = `<a href="${link}">${esc(s.job.message)} · Return to experiment ${icon('arrow')}</a>`;
  }
}

async function poll() {
  try {
    if (!state.options.tests) state.options = await api('options');
    const token = state.token;
    const live = await api('status');
    if (token !== state.token) return;
    if (live.empty_controls) state.controls = live.empty_controls.join(' ');
    const old = state.live.job;
    state.live = live;
    const job = live.job;
    if (!pending) {
      pending = true;
      if (isCapture(live) && !location.hash.startsWith('#recording/')) location.hash = '#recording/' + job.id;
      else await route();
    } else if (job && !busy(live) && (state.token === job.token ||
              (old?.token === job.token && old.state === 'running'))) {
      state.token = null;
      notify(job.message, job.state === 'failed');
      if (job.kind === 'capture' && location.hash.startsWith('#recording/')) {
        location.replace(job.state === 'failed' ? '#new' : '#experiment/' + job.id + '/review');
      } else if (job.state === 'complete' && !['reference','refresh'].includes(job.kind) &&
                 (location.hash.startsWith('#experiment/' + job.id) ||
                  ['#live', '#experiments', ''].includes(location.hash))) {
        await route();
      }
    }
    if (location.hash.startsWith('#recording/') && !job && old?.kind === 'capture') {
      state.token = null;
      notify('The camera service restarted. Check saved experiments before repeating your test.', true);
      location.replace('#experiments');
    }
    showStatus(live);
    page?.update?.(live);
  } catch (error) {
    if (!(error instanceof TypeError && error.message.includes('fetch')) && error.name !== 'TimeoutError') {
      console.error(error);
    }
    state.live = {...state.live, fresh: false, disconnected: true, state: 'Disconnected. Retrying…'};
    showStatus(state.live);
    page?.update?.(state.live);
    if (!pending) main.textContent = 'Waiting for the Pi. Check the SSH tunnel. Retrying…';
  } finally {
    setTimeout(poll, state.live.disconnected ? 1800 : isCapture(state.live) ? 180 : page?.update ? 350 : 1100);
  }
}

$('#guide').innerHTML = icon('help') + 'Guide';
$('#guide').onclick = guide;
window.addEventListener('hashchange', () => { if (pending) route(); });
poll();
