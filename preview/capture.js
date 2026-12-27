import {$, $$, api, busy, cameraPanel, errorBox, esc, icon, notify,
        options, picker, ready, setupCamera, size, state} from './ui.js';

function timeline(steps) {
  return `<ol class="timeline">${steps.map(([end, prompt], i) =>
    `<li><span>${i ? steps[i-1][0] : 0}–${end}s</span><p>${esc(prompt)}</p></li>`).join('')}</ol>`;
}

function repeatName(name) {
  const suffix = name.match(/(?:^|\s)(\d{1,4})$/);
  if (!suffix) return name.slice(0, 74) + ' · 02';
  const next = String(Number(suffix[1]) + 1).padStart(suffix[1].length, '0');
  return name.slice(0, -suffix[1].length).slice(0, 80 - next.length) + next;
}

let draft = null;
export function capturePage(main, prior) {
  const tests = state.options.tests;
  const defaults = draft || {empty: state.controls, test: 'baseline', seconds: 30};
  const data = prior ? {...prior, empty: prior.empty.join(' '), name: repeatName(prior.name)} : defaults;
  main.innerHTML = `<a class="back" href="#live">${icon('back')} Live inspection</a>
    <div class="heading"><h1>New experiment</h1></div>
    <div class="split setup">
      <div class="stack">${cameraPanel()}
        <section class="panel guide-steps"><h2>Capture guide</h2><div id="steps"></div></section>
      </div>
      <form id="setup" class="panel form-stack">
        <h2>Experiment setup</h2>
        <label>Experiment name
          <input name="name" placeholder="e.g. Board at rest 01" value="${esc(data.name)}" maxlength="80" required>
        </label>
        <div class="test-fields">
          <label>Test<select name="test" aria-describedby="goal">${options(tests, data.test)}</select></label>
          <small id="goal"></small>
          <label>Duration (s)
            <input type="number" min="5" max="120" name="seconds" value="${Number(data.seconds)}" aria-describedby="seconds-hint">
            <small id="seconds-hint"></small>
          </label>
        </div>
        <label id="move-field" hidden>Move squares
          <input name="move" placeholder="e2 e4" maxlength="16" value="${esc(data.move)}">
          <small>Enter the starting square and destination. Return the piece after the recording.</small>
        </label>
        <div>
          <div class="row"><label for="empty">Empty squares</label>
            <button type="button" class="plain link" id="choose">${icon('grid')}Pick on board</button></div>
          <input name="empty" id="empty" placeholder="a3 b3 g3 h3 a6 b6 g6 h6" value="${esc(data.empty)}" required maxlength="512" autocomplete="off">
          <small>Use light and dark squares that will stay empty.</small>
        </div>
        <label><span>Notes <span class="muted">(optional)</span></span>
          <textarea name="notes" rows="2" maxlength="2000" placeholder="Position, lighting or details to remember">${esc(data.notes)}</textarea>
        </label>
        <label class="choice confirm"><input type="checkbox" name="confirmed" required>
          <span>The board is clear and the listed squares are empty.</span></label>
        <small id="capture-help"></small>
        <p class="problem" role="alert" hidden></p>
        <button id="start" type="submit" class="primary wide" disabled>${icon('circle')}Start capture</button>
      </form>
    </div>`;
  const camera = setupCamera(), form = $('#setup');
  const fields = form.elements;
  function plan() {
    const test = fields.test.value;
    const custom = test === 'custom';
    const moving = test === 'move' || test === 'pause';
    fields.move.required = moving;
    $('#move-field').hidden = !moving;
    $('#goal').textContent = tests[test][1];
    if (!custom) fields.seconds.value = 30;
    fields.seconds.readOnly = !custom;
    fields.seconds.required = custom;
    $('#seconds-hint').hidden = !custom;
    $('#seconds-hint').textContent = 'Choose 5 to 120 seconds.';
    const steps = custom ? [[3, 'Keep the board clear.'], [Number(fields.seconds.value), 'Perform your test.']] : tests[test][2];
    $('#steps').innerHTML = timeline(steps);
  }
  plan();
  fields.test.onchange = plan;
  fields.seconds.oninput = plan;
  form.oninput = event => {
    if (event.target !== fields.confirmed) fields.confirmed.checked = false;
  };
  $('#choose').onclick = () => picker(fields.empty.value, names => {
    fields.empty.value = names;
    fields.confirmed.checked = false;
  });
  let sending = false;
  form.onsubmit = async event => {
    event.preventDefault();
    if (sending) return;
    const values = Object.fromEntries(new FormData(form));
    draft = {...values, confirmed: false};
    sending = true;
    $('#start').disabled = true;
    errorBox($('.problem', form), '');
    try {
      const job = await api('capture', {...values, seconds: Number(values.seconds), confirmed: fields.confirmed.checked});
      location.hash = '#recording/' + job.id;
    } catch (err) {
      errorBox($('.problem', form), err);
    } finally { sending = false; }
  };
  return {
    destroy: camera.destroy,
    update(s) {
      camera.update(s);
      $('#choose').disabled = !s.has_board || !s.fresh;
      $('#start').disabled = sending || !ready(s);
      $('#capture-help').textContent = busy(s) ? 'Another job is in progress.' : !ready(s) ?
        'Show all four markers and wait for a steady, aligned board.' :
        `The first frame becomes the reference. ${size(s.free)} free on the Pi.`;
    }
  };
}

export function recordingPage(main) {
  const job = state.live.job;
  main.innerHTML = `<div class="row heading"><h1>${esc(job.name)}</h1>
    <button id="stop">${icon('stop')}Stop early</button></div>
    <section class="cue" aria-live="polite">
      <div><small id="stage"></small><h2 id="instruction">Locking the board…</h2></div>
      <strong class="countdown"></strong>
      <progress max="${job.seconds}"></progress>
    </section>
    <div class="split setup">
      <div>${cameraPanel()}<p id="capture-progress"></p></div>
      <aside class="panel guide-steps"><h2>Capture guide</h2>${timeline(job.steps)}
      <p class="help">The Pi saves the recording automatically. If you stop early, captured frames are kept.</p></aside>
    </div>`;
  const camera = setupCamera();
  $('#stop').onclick = async () => {
    $('#stop').disabled = true;
    try {
      await api('experiments/' + job.id + '/stop', {token: job.token});
      $('#stop').textContent = 'Stopping…';
    } catch (e) {
      notify(e.message, true);
      $('#stop').disabled = false;
    }
  };
  let stage = '';
  return {destroy: camera.destroy, update(s) {
    const active = s.job;
    if (!active || active.id !== job.id || !busy(s)) {
      if (active?.state === 'complete') draft = null;
      return;
    }
    camera.update(s);
    const elapsed = Math.min(active.elapsed, active.seconds);
    const locking = active.phase === 'lock';
    const found = active.steps.findIndex(step => elapsed < step[0]);
    const current = locking ? -1 : found < 0 ? active.steps.length - 1 : found;
    const label = locking ? 'Preparing camera' : 'Recording · Step ' + (current + 1) + ' of ' + job.steps.length;
    const move = job.move ? job.move.slice(0, 2) + ' → ' + job.move.slice(2) : '';
    const instruction = locking ? 'Keep the board clear and still.' :
      job.steps[current][1] + (move && current > 0 && current < job.steps.length - 1 ? ' ' + move : '');
    const message = s.disconnected ? 'Connection lost. Reconnecting…' : instruction;
    if (stage !== message) {
      $('#stage').textContent = label;
      $('#instruction').textContent = stage = message;
    }
    $('.countdown').textContent = locking ? active.done + ' / 30' :
      Math.ceil(active.steps[current][0] - elapsed) + 's';
    $('progress').value = locking ? 0 : elapsed;
    $$('.timeline li').forEach((li, i) => {
      li.classList.toggle('current', i === current);
      li.classList.toggle('past', i < current);
    });
    $('#capture-progress').textContent = locking ? 'Finding the board in 30 frames…' :
      `${elapsed.toFixed(1)} / ${active.seconds} s · ${active.saved} frames saved`;
  }};
}
