import {$, api, busy, cameraPanel, esc, fmt, guide, icon, notify,
        picker, ready, setupCamera, state} from './ui.js';
import {capturePage, recordingPage} from './capture.js';
import {experimentPage} from './review.js';
import {archivePage} from './archive.js';
import {catalogPage, recentExperiments} from './catalog.js';
import {trashedPage} from './manage.js';
import {initNavigation, markSection} from './workspace.js';
import {collectPage} from './collect.js';
import {gamePanel, setupGame} from './game.js';
import {deploymentPage} from './deployment.js';

const main = $('#main');
let page, routing = 0, pending = false, currentView = '';

function heading(title) {
  return `<div class="row heading"><h1>${title}</h1>
    <a class="button primary" href="#new">${icon('plus')}New experiment</a></div>`;
}

function livePage() {
  main.innerHTML = `<div class="row heading"><div><small>CHESSVISION</small><h1>Live game</h1></div>
    <a class="button" href="#deployment">${icon('upload')} Models</a></div><div class="live-columns">
    ${cameraPanel()}
    ${gamePanel()}</div>
    <section class="panel checks pipeline-panel">
      <div class="panel-title"><h2>Pipeline status</h2>
        <button class="plain" id="checks-help" aria-label="Explain board checks">${icon('help')}</button></div>
      <dl>${[['scan','Markers'],['motion','Motion'],['target','Alignment'],['sun','Lighting'],['pulse','Edge activity'],['chip','Recognition'],['knight','Game tracking'],['file','PGN']]
        .map(([symbol,label]) => `<div><dt>${icon(symbol)}${label}</dt><dd id="check-${symbol}">—</dd></div>`).join('')}</dl>
      <div class="pipeline-bottom"><div><strong>Change candidates</strong><p id="changes"></p></div>
      <button type="button" id="reference">${icon('scan')}Set reference</button></div>
      <p class="help" id="reason" hidden></p>
    </section>
    <div class="row subhead"><h2>Recent experiments</h2><a href="#experiments">View all ${icon('arrow')}</a></div>
    <section id="list"></section>`;
  const list = $('#list');
  list.innerHTML = '<p class="help">Checking saved experiments…</p>';
  api('experiments?quick=1').then(async library => {
    if (!list.isConnected) return;
    list.innerHTML = recentExperiments(library);
    if (library.m1.checking) {
      const latest = await api('experiments');
      if (list.isConnected) list.innerHTML = recentExperiments(latest);
    }
  }).catch(error => { if (!list.childElementCount) list.textContent = error.message; });
  const camera = setupCamera();
  const game = setupGame();
  $('#checks-help').onclick = guide;
  $('#reference').onclick = () => {
    if (['active', 'paused'].includes(state.live.game?.state)) {
      if (confirm('Does the physical board match the recorded position?')) api('reference', {known_game:true})
        .catch(e => notify(e.message, true));
    } else picker(state.controls, async empty => {
      await api('reference', {empty});
      state.controls = empty;
    }, true);
  };
  function check(key, value, level = '') {
    const target = $('#check-' + key);
    target.textContent = value;
    target.className = level;
  }
  return {destroy: camera.destroy, update(s) {
    camera.update(s);
    game.update(s.game, s);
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
    check('chip', !s.automatic ? 'Off' : s.recognition?.state || 'Waiting',
          s.recognition?.state === 'error' || s.recognition?.state === 'uncertain' ? 'warn' : '');
    check('knight', s.game?.state === 'active' ? (s.automatic ? 'Automatic' : 'Manual') :
          s.game?.state === 'paused' ? 'Paused' : 'Waiting');
    check('file', s.game?.state && s.game.state !== 'idle' ? 'Saved on Pi' : 'No game');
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
  const generation = ++routing;
  page?.destroy?.();
  page = null;
  $('#modal').close();
  let [name = 'live', id, tab = 'review', file] = (location.hash.slice(1) || 'live').split('/');
  // An older tab can leave #experiment/<M1 ID>/review in the address bar.
  // Normalize it before requesting Pi-only playback or review metadata.
  if (name === 'experiment' && /^(arc-|report-)/.test(id)) {
    name = 'archive';
    tab = 'review';
    history.replaceState(null, '', '#archive/' + encodeURIComponent(id));
  }
  currentView = location.href;
  markSection(name, id);
  showStatus(state.live);
  main.innerHTML = '<p role="status">Opening workspace…</p>';
  try {
    if (name === 'deployment') {
      page = deploymentPage(main);
    } else if (name === 'collect') {
      if (!id && busy(state.live) && state.live.job.kind === 'guided') {
        return location.replace('#collect/' + state.live.job.id);
      }
      const data = await api(id && id !== 'sessions' ? 'sessions/' + encodeURIComponent(id) : 'sessions');
      if (generation !== routing) return;
      page = collectPage(main, id, data, route);
    } else if (name === 'recording') {
      if (isCapture(state.live)) page = recordingPage(main);
      else if (state.live.job?.id === id && state.live.job.state === 'failed') {
        notify(state.live.job.message, true);
        return location.replace('#new');
      } else return location.replace('#experiment/' + id + '/review');
    } else if (name === 'archive') {
      const meta = await api('archive/' + encodeURIComponent(id));
      if (generation !== routing) return;
      page = meta.trashed ? trashedPage(main, meta, route) : archivePage(main, meta, tab, file, route);
    } else if (name === 'experiment' || name === 'new') {
      if (name === 'new' && isCapture(state.live)) return location.replace('#recording/' + state.live.job.id);
      const meta = id ? await api('experiments/' + encodeURIComponent(id)) : null;
      if (generation !== routing) return;
      if (meta?.trashed) page = trashedPage(main, meta, route);
      else {
        if (name === 'experiment' && meta && !meta.local) return location.replace('#archive/' + meta.id);
        page = name === 'new' ? capturePage(main, meta) : experimentPage(main, meta, tab, route);
      }
    } else if (name === 'live') {
      page = livePage();
    } else {
      const library = await api('experiments?quick=1');
      if (generation !== routing) return;
      const trash = name === 'trash';
      main.innerHTML = (trash ? '<a class="back" href="#experiments">Back to experiments</a><div class="heading"><h1>Trash</h1></div>' :
        heading('Experiments')) + '<section id="list"></section>';
      page = catalogPage(library, trash);
    }
    document.title = 'ChessVision · ' + $('h1', main).textContent;
    page.update?.(state.live);
    main.focus({preventScroll: true});
    window.scrollTo(0, 0);
  } catch (e) {
    if (generation !== routing) return;
    main.innerHTML = `<h1>Unable to open this view</h1><p class="problem">${esc(e.message)}</p>
      <div class="actions"><button id="retry">Retry</button><a href="#experiments">Experiments</a><a href="#live">Live inspection</a></div>`;
    $('#retry').onclick = route;
  }
}

function showStatus(s) {
  const flag = $('#connection');
  flag.className = s.fresh ? 'connected' : 'offline';
  $('span', flag).textContent = s.fresh ? 'Pi connected' : s.disconnected ? 'Disconnected' : 'Camera paused';
  const banner = $('#return');
  const guided = ['guided', 'session-publish', 'session-remove'].includes(s.job?.kind);
  banner.hidden = !busy(s) || (s.job.kind === 'capture' && location.hash.startsWith('#recording/')) ||
    (guided && location.hash === '#collect/' + s.job.id) ||
    (s.job.kind === 'replay' && location.hash === '#archive/' + s.job.id + '/replay') ||
    (s.job.kind !== 'capture' && s.job.kind !== 'replay' && location.hash.startsWith('#experiment/' + s.job.id)) || ['reference','refresh'].includes(s.job.kind);
  if (!banner.hidden) {
    const link = guided ? '#collect/' + s.job.id : s.job.kind === 'capture' ? '#recording/' + s.job.id :
      s.job.kind === 'replay' ? '#archive/' + s.job.id + '/replay' :
      '#experiment/' + s.job.id + (s.job.kind === 'analyze' ? '/analysis' : '/publish');
    banner.innerHTML = `<a href="${link}">${esc(s.job.message)} · Return to ${guided ? 'session' : 'experiment'} ${icon('arrow')}</a>`;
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
    if (old?.kind === 'guided' && old.token === live.job?.token && old.version > live.job.version) return;
    state.live = live;
    const job = live.job;
    if (!pending) {
      pending = true;
      if (isCapture(live) && !location.hash.startsWith('#recording/')) location.hash = '#recording/' + job.id;
      else await route();
    } else if (job && !busy(live) && (state.token === job.token ||
              (old?.token === job.token && old.state === 'running'))) {
      state.token = null;
      // The saved session and its receipt are already visible. Avoid hiding
      // the board or the next move with a redundant success notice.
      if (job.state === 'failed' || !['guided', 'session-publish', 'session-remove'].includes(job.kind)) {
        notify(job.message, job.state === 'failed');
      }
      if (job.kind === 'capture' && location.hash.startsWith('#recording/')) {
        location.replace(job.state === 'failed' ? '#new' : '#experiment/' + job.id + '/review');
      } else if (job.kind === 'replay' && job.state === 'complete' &&
                 location.hash === '#archive/' + job.id + '/replay') {
        location.replace('#archive/' + job.id + '/run/' + job.version);
      } else if (job.state === 'complete' && !['reference','refresh'].includes(job.kind) &&
                 (location.hash.startsWith('#experiment/' + job.id) || location.hash === '#archive/' + job.id ||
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

initNavigation();
$('#guide').innerHTML = icon('help') + 'Guide';
$('#guide').onclick = guide;
window.addEventListener('hashchange', () => { if (pending) route(); });
poll();
