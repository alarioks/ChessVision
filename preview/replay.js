import {$, $$, api, busy, cameraPanel, errorBox, esc, icon, setupCamera, state} from './ui.js';

export function position(data, step) {
  return `<figure class="position">
    <img src="/sessions/${data.id}/board/${step.ply}" alt="Intended board after ${esc(step.san)}">
    <figcaption>Intended position${step.changed.length ? ' · ' + step.changed.join(', ') : ''}</figcaption>
    <details><summary>Position FEN</summary><code>${esc(step.fen)}</code></details>
  </figure>`;
}

const confirmations = {
  undo: 'Reopen the previous ply? The old photos stay in the session history and leave the active frame list.',
  skip: 'Already played this move? Skip its photo and continue to the next move. The missing ply will be recorded.',
  finish: 'Finish this session? You can review the photos afterwards, but recording and undo will close.',
  pause: 'Pause and return to Sessions? Accepted photos are saved. Any unaccepted preview will be discarded.'
};

function control(action, text, primary = false) {
  return `<button type="button" data-action="${action}" class="${primary ? 'primary wide' : ''}">${text}</button>`;
}

function controls(data, job) {
  switch (job.phase) {
    case 'lock':
      return `<h2>Locking the board</h2><p>Keep your hands clear and hold the camera steady.</p>
        <progress id="lock-progress" value="${job.done}" max="${job.total}"></progress>
        ${control('pause', 'Cancel setup')}`;
    case 'sampling':
      return '<h2>Keep the board clear</h2><p id="sampling"></p>' + control('retake', 'Cancel capture');
    case 'review':
      return `<h2>Check the photo${data.samples > 1 ? 's' : ''}</h2>
        ${job.moving ? '<p class="caution">Motion had not settled. Check for blur and obstructions.</p>' : ''}
        <label class="choice"><input type="checkbox" id="correct">
          I checked ${data.samples > 1 ? 'all ' + data.samples + ' photos' : 'the photo'}. The pieces match the diagram and the board is visible.</label>
        ${control('accept', 'Accept &amp; continue', true)}${control('retake', 'Retake')}`;
    case 'end':
      return `<h2>All moves processed</h2><p>Pause and check the recorded moves in Sessions while retakes are still available. Finish closes recording.</p>
        ${control('finish', 'Finish session', true)}`;
    default:
      return `<p id="capture-hint" role="status"></p>${control('capture', icon('camera') + ' Capture position', true)}`;
  }
}

function frozen(data, job) {
  return `<div class="panel snapshots"><h2>Captured position</h2>
    ${Array.from({length: data.samples}, (_, i) =>
      `<button class="plain snapshot" aria-label="Enlarge photo ${i + 1}">
        <img alt="Photo ${i + 1} for ply ${job.ply}" src="/sessions/${data.id}/candidate/${i}?ticket=${job.candidate}"></button>`).join('')}
      <small>Open a photo to inspect the full-resolution image.</small></div>`;
}

export function replayPage(main, data, reload) {
  const initial = data.job;
  main.innerHTML = `<a class="back" href="#collect/sessions">${icon('back')}Sessions</a>
    <div class="row heading replay-heading"><h1>${esc(data.name)}</h1>
      <span class="help" id="replay-count"></span></div>
    <div class="replay-grid">
      <div class="replay-input">
        <section id="move-cue" class="panel" aria-live="polite"></section>
        <div id="photos">${cameraPanel(true)}<div id="frozen" hidden></div></div>
      </div>
      <div class="replay-output">
        <section id="target" class="panel"></section>
        <section id="instructions" class="panel stack"></section>
      </div>
    </div>
    <details id="move-list" class="panel"><summary>Full move list</summary><ol start="0"></ol></details>`;
  const camera = setupCamera();
  const cue = $('#move-cue'), actions = $('#instructions');
  const still = $('#frozen'), feed = $('.guided-feed'), target = $('#target');
  const list = $('#move-list');
  if (data.steps) $('ol', list).innerHTML = data.steps.map(step =>
    `<li><b>${esc(step.san)}</b> ${esc(step.instruction)}</li>`).join('');
  let job = initial, version = -1, pending = false, loading = false, alive = true;

  function render() {
    version = job.version;
    const reviewing = job.phase === 'review', locking = job.phase === 'lock';
    const step = data.steps?.[job.ply];
    const done = job.phase === 'end';
    cue.hidden = target.hidden = list.hidden = locking;
    feed.hidden = reviewing;
    still.hidden = !reviewing;
    still.innerHTML = reviewing ? frozen(data, job) : '';
    if (!locking) {
      $('#replay-count').textContent = data.file.replace('.pgn', '') + ' · ' +
        (done ? data.plies + ' plies' : 'Ply ' + job.ply + ' of ' + data.plies);
      const current = step || data.steps[data.plies];
      cue.innerHTML = `<h2>${esc(current.san)}</h2><p>${esc(current.instruction)}</p>`;
      target.innerHTML = position(data, current);
      for (const old of $$('[aria-current]', list)) old.removeAttribute('aria-current');
      $('ol', list).children[job.ply]?.setAttribute('aria-current', 'step');
    }
    actions.innerHTML = (job.suspect?.length ?
      `<p class="caution">Check ${job.suspect.join(', ')}. Ranks 3–6 should be empty. Shadows can also trigger this warning.</p>` :
      '') + controls(data, job) +
      (locking ? '' : `<div class="actions replay-tools">
        ${job.phase === 'live' ? control('relock', 'Relock board') : ''}
        ${job.ply && ['live','end'].includes(job.phase) ? control('undo', 'Undo') : ''}
        ${job.ply && job.phase === 'live' ? control('skip', 'Skip') : ''}
        ${control('pause', 'Pause')}</div>`) +
        '<p class="problem" role="alert" hidden id="decision-problem"></p>';
    errorBox($('#decision-problem'), job.problem);
    if (reviewing) {
      for (const button of $$('.snapshot', still)) {
        const photo = $('img', button);
        photo.onload = () => { if (alive) availability(state.live); };
        photo.onerror = () => { if (alive) errorBox($('#decision-problem'), 'Photo unavailable. Retake the position.'); };
        button.onclick = () => {
          if (button.requestFullscreen) button.requestFullscreen().catch(() => photo.classList.toggle('enlarged'));
          else photo.classList.toggle('enlarged');
        };
      }
      $('#correct').onchange = () => availability(state.live);
    }
  }

  function availability(s) {
    const canCapture = s.fresh && s.has_board && s.markers?.length === 4 && s.alignment_error <= 5;
    for (const b of $$('[data-action]', actions)) {
      const action = b.dataset.action;
      b.disabled = pending || s.disconnected || (['capture','relock'].includes(action) && !canCapture) ||
        (action === 'accept' && (!$('#correct').checked ||
          $$('#frozen img').some(photo => !photo.complete || !photo.naturalWidth)));
    }
    const hint = $('#capture-hint');
    if (hint) hint.textContent = !canCapture ? 'Show all four markers and check camera alignment.' :
      s.still ? 'Board still. Capture when your hand is clear.' :
        'Motion detected. Wait for stillness or capture manually and check the photo.';
    if ($('#lock-progress')) $('#lock-progress').value = job.done;
    if ($('#sampling')) $('#sampling').textContent = job.message;
  }

  function update(s) {
    if (!alive || loading) return;
    const latest = s.job;
    if (!s.disconnected && (!busy(s) || latest.token !== initial.token || latest.id !== data.id)) {
      // A detail request can arrive just before the first status update from another tab.
      if (s.job?.token === initial.token || version !== -1) {
        loading = true;
        return reload();
      }
    }
    if (latest?.token === initial.token && latest.version >= job.version) job = latest;
    if (!data.steps && job.phase !== 'lock') {
      loading = true;
      return reload();
    }
    if (version !== job.version) render();
    if (!feed.hidden) camera.update(s);
    availability(s);
  }

  async function submit(button) {
    if (!button || button.disabled || pending || !alive) return;
    const action = button.dataset.action;
    if (confirmations[action] && job.phase !== 'lock' && !confirm(confirmations[action])) return;
    pending = true;
    availability(state.live);
    try {
      const result = await api('sessions/' + data.id + '/' + action, {
        token: job.token, version: job.version, candidate: job.candidate,
        confirmed: action === 'accept' ? $('#correct').checked : !!confirmations[action]
      });
      if (!alive) return;
      if (result.state !== 'running') {
        loading = true;
        return action === 'pause' ? location.replace('#collect/sessions') : reload();
      }
      job = result;
    } catch (e) {
      if (alive) errorBox($('#decision-problem'), e);
    } finally {
      pending = false;
      update(state.live);
    }
  }
  actions.onclick = e => submit(e.target.closest('[data-action]'));
  function keys(e) {
    if (e.altKey || e.ctrlKey || e.metaKey || e.repeat || $('#modal').open ||
        $('#sidebar').classList.contains('opened') || e.target.closest('input:not([type=checkbox]),textarea,select')) return;
    const action = {u:'undo', s:'skip', q:'pause'}[e.key.toLowerCase()];
    if (action) submit($('[data-action="' + action + '"]', actions));
  }
  document.addEventListener('keydown', keys);
  return {update, destroy() { alive = false; camera.destroy(); document.removeEventListener('keydown', keys); }};
}
