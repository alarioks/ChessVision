import {$, $$, api, busy, cameraPanel, date, errorBox, esc, icon, setupCamera, size, state} from './ui.js';
import {tabs} from './workspace.js';
import {replayPage, position} from './replay.js';

const header = (list = false) => tabs('Collect',
  [['collect', 'Guided replay'], ['collect/sessions', 'Sessions']], list ? 'collect/sessions' : 'collect');
const lighting = key => ({daylight: 'Daylight', side_lamp: 'Side lamp', room: 'Room'})[key] || key;
const split = key => ({train: 'Training', val: 'Validation'})[key] || 'Unassigned';
const label = g => g.file.replace(/\.pgn$/, '');
const assignment = g => [split(g.split), lighting(g.lighting), g.plies + ' plies'].map(esc).join(' · ');

function setup(main, {games, sessions}) {
  main.innerHTML = header() + `<div class="collection">
    ${cameraPanel(true)}
    <form class="panel form-stack" id="session-form">
      <div><h2>Session setup</h2><p class="help">Start from the standard position and keep your hands clear.</p></div>
      <div><label>Game<select name="file" aria-describedby="assignment">
        ${games.map(g => `<option value="${esc(g.file)}">${esc(label(g))} · ${esc(g.opening)}</option>`).join('')}
      </select></label><small id="assignment"></small></div>
      <label>Session name<input name="name" maxlength="80" required></label>
      <label>Camera position<input name="position" value="Fixed" maxlength="80" required></label>
      <label>Chess set<input name="set" value="${state.options.board.square_mm} mm board" maxlength="80" required></label>
      <details><summary>Photos per position</summary>
        <label>Count<select name="samples">
          <option value="1">1 photo</option><option value="2">2 photos</option><option value="3">3 photos</option>
        </select></label><small>For a burst, keep the board clear for one second between photos.</small></details>
      <label class="choice"><input name="confirmed" type="checkbox" required>The board is in the starting position</label>
      <button class="primary wide" id="lock-board">${icon('scan')} Lock board</button>
      <small id="lock-hint" role="status" hidden></small><p class="problem" role="alert" hidden></p>
    </form>
    <section class="order"><h2>Replay order</h2>
      <div class="table"><div class="game-row table-header"><span>Game</span><span>Lighting</span><span>Plies</span></div>
      ${games.map(g => `<button type="button" class="game-row" data-game="${esc(g.file)}">
        <span>${esc(label(g))}</span><span>${esc(lighting(g.lighting))}</span><span>${g.plies}</span></button>`).join('')}</div>
      <p class="help">Check the first session before recording the rest. Keep captured pieces nearby for promotions.</p>
    </section>
  </div>`;
  const form = $('#session-form'), fields = form.elements, start = $('#lock-board'), note = $('#lock-hint');
  const camera = setupCamera();
  let submitting = false, suggested = '';
  function update(s) {
    camera.update(s);
    const reason = busy(s) ? 'Wait for the current job to finish.' :
      !s.fresh ? 'Waiting for the Pi camera.' :
      !s.has_board || s.markers?.length !== 4 || s.alignment_error > 5 ? 'Show all four markers with alignment error at most 5 px.' :
      !s.still ? 'Wait for the board to settle.' : '';
    note.hidden = !reason;
    note.textContent = reason;
    start.disabled = submitting || !fields.confirmed.checked || !!reason;
  }
  function select() {
    const g = games[fields.file.selectedIndex];
    $('#assignment').innerHTML = assignment(g);
    const number = 1 + sessions.filter(item => item.lighting === g.lighting).length;
    const name = lighting(g.lighting) + ' ' + String(number).padStart(2, '0');
    if (!fields.name.value || fields.name.value === suggested) fields.name.value = name;
    suggested = name;
    fields.confirmed.checked = false;
    for (const b of $$('[data-game]')) b.setAttribute('aria-pressed', String(b.dataset.game === g.file));
    update(state.live);
  }
  for (const row of $$('[data-game]')) row.onclick = () => {
    fields.file.value = row.dataset.game;
    select();
    fields.file.focus();
  };
  fields.file.onchange = select;
  fields.confirmed.onchange = () => update(state.live);
  select();
  form.onsubmit = async event => {
    event.preventDefault();
    if (start.disabled) return;
    submitting = true;
    update(state.live);
    errorBox($('.problem', form), null);
    const body = Object.fromEntries(new FormData(form));
    try {
      const job = await api('sessions', {...body, confirmed: fields.confirmed.checked, samples: Number(body.samples)});
      if (form.isConnected) location.hash = '#collect/' + job.id;
    } catch (e) { errorBox($('.problem', form), e); }
    finally {
      submitting = false;
      if (form.isConnected) update(state.live);
    }
  };
  return {update, destroy: camera.destroy};
}

function list(main, data, reload) {
  const active = state.live.job?.kind === 'guided' && busy(state.live) ? state.live.job.id : null;
  main.innerHTML = header(true) + `<div class="row heading"><h2>Guided sessions</h2>
      <a class="button primary" href="#collect">${active ? 'Return to session' : icon('plus') + ' New session'}</a></div>
      ${data.unavailable.length ? '<p class="problem">Check the files for ' + data.unavailable.map(esc).join(', ') + '.</p>' : ''}
      ${!data.sessions.length ? '<div class="empty">Your guided sessions will appear here after board lock.</div>' :
        '<div class="table">' + data.sessions.map(m =>
        `<a class="table-row" href="#collect/${m.id}">
          <span><strong>${esc(m.name)}</strong><small>${esc(label(m))} · ${esc(split(m.split))}</small></span>
          <span>${m.frames} photos<small>${m.skipped.length} skipped</small></span>
          <time>${date(m.captured_at)}</time>
          <span>${active === m.id ? 'Recording' : m.published ? m.local ? 'Pi + M1' : 'On M1' : m.complete ? 'Finished' : 'Paused'}</span>
          ${icon('chevron')}</a>`).join('') + '</div>'}
      <p class="help sessions-note">Sessions recorded on this Pi stay here after publication. Browse historical collections under
        <a href="#experiments">Experiments</a> → Supporting data.</p>`;
  const stamp = s => [s.job?.id, s.job?.state, s.job?.phase, s.job?.ply].join('/');
  const initial = stamp(state.live);
  return {update(s) { if (stamp(s) !== initial) reload(); }};
}

function saved(main, data, reload) {
  const endpoint = 'sessions/' + data.id;
  const action = !data.complete ? 'resume' : !data.published ? 'publish' : 'remove';
  const prompt = {resume: 'Resume session', publish: 'Publish to M1', remove: 'Remove Pi copy'}[action];
  const next = data.processed;
  const frames = data.decisions?.flatMap(d => d.frames.map(f => ({...f, ply: d.ply}))) || [];
  main.innerHTML = `<a class="back" href="#collect/sessions">${icon('back')}Sessions</a>
    <div class="row heading"><h1>${esc(data.name)}</h1></div>
    <div class="saved-session">
      ${frames.length ? `<section class="panel session-preview">
        <div class="row">
          <button id="photo-prev" class="icon-btn" aria-label="Previous photo">${icon('back')}</button>
          <select id="frame-choice" aria-label="Saved photo">${frames.map((f, i) =>
             `<option value="${i}">Ply ${f.ply} · ${esc(data.steps[f.ply].san)} · Photo ${f.frame}</option>`).join('')}</select>
          <button id="photo-next" class="icon-btn" aria-label="Next photo">${icon('arrow')}</button>
        </div>
        <img id="saved-photo" alt="Saved position"><p class="help" id="saved-instruction"></p>
      </section><div id="saved-position" class="panel"></div>` :
        !data.local ? '<div class="panel">Verified on M1. This Pi retains only the session summary.</div>' :
        '<div class="empty">No photos accepted yet.</div>'}
      <aside class="panel stack session-details">
        <h2>${data.published ? 'Verified on M1' : data.complete ? 'Session finished' : 'Session paused'}</h2>
        <p class="help">${assignment(data)} · ${data.frames} photos${data.local ? ' · ' + size(data.bytes) : ''}</p>
        ${data.skipped.length ? '<p class="caution">Missing photos for plies ' + data.skipped.join(', ') + '.</p>' : ''}
        ${data.local ? '<section id="sync-panel" class="stack"><h3>Move sync check</h3><div id="sync-result"></div></section>' : ''}
        <details><summary>Session details</summary>
        <dl>${[['Game', label(data)], ['Camera', data.position], ['Chess set', data.chess_set],
            ['Undone decisions', data.retakes], ['Session ID', data.id], ['Game ID', data.game_id]].map(([k,v]) =>
              `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
        </details>
        ${!data.complete ? `<p>${next <= data.plies ? 'Next · ' + esc(data.steps[next].san) : 'Ready to finish.'}</p>
          <small>If the board or camera moved, clear your hands and show all four markers.</small><button id="resume-relock">Relock board and resume</button>` : ''}
        ${data.published ? `<a href="#archive/${data.archive_id}">Open M1 record ${icon('arrow')}</a>` : ''}
        ${data.local ? `<small id="action-hint"></small><button id="saved-action" class="${action === 'remove' ? '' : 'primary'}">${prompt}</button>` : ''}
        <p role="status" id="transfer" hidden></p><p class="problem" role="alert" hidden></p>
        <a href="#collect">Guided replay ${icon('arrow')}</a>
      </aside>
    </div>`;
  if (frames.length) {
    const select = $('#frame-choice');
    $('#photo-prev').onclick = () => { select.selectedIndex--; select.onchange(); };
    $('#photo-next').onclick = () => { select.selectedIndex++; select.onchange(); };
    select.onchange = () => {
      const frame = frames[select.value];
      $('#photo-prev').disabled = select.selectedIndex === 0;
      $('#photo-next').disabled = select.selectedIndex === frames.length - 1;
      $('#saved-instruction').textContent = data.steps[frame.ply].instruction;
      $('#saved-photo').src = '/' + endpoint + '/frame/' + frame.frame;
      $('#saved-position').innerHTML = position(data, data.steps[frame.ply]);
    };
    select.value = String(frames.length - 1);
    select.onchange();
  }
  let saving = false, transfer = false;
  const button = $('#saved-action'), progress = $('#transfer'), error = $('.session-details .problem');

  if (data.local) {
    const panel = $('#sync-panel'), report = data.sync;
    const list = $('#sync-result');
    if (!data.published && data.processed) {
      const run = document.createElement('button');
      run.textContent = report ? 'Run sync check again' : 'Run sync check';
      panel.insertBefore(run, list);
      run.onclick = async () => {
        run.disabled = true;
        try { await api(endpoint + '/sync', {}); transfer = true; }
        catch (e) { errorBox(error, e); run.disabled = false; }
      };
    }
    if (report) {
      const isDiagnostic = issue => issue.startsWith('Extra ') || issue === 'Uncertain lighting' ||
        issue === 'Verify starting position';
      const blockers = row => row.issues.filter(issue => !isDiagnostic(issue));
      const diagnostics = row => [...(row.diagnostics || []), ...row.issues.filter(isDiagnostic)];
      const diagnosticRows = report.rows.filter(row => diagnostics(row).length);
      list.innerHTML = '<p>' + report.rows.length + ' entries checked · ' +
        report.rows.filter((r,i) => blockers(r).length && !report.reviews[i]).length +
        ' awaiting review · ' + diagnosticRows.length + ' detector diagnostics</p>';
      if (diagnosticRows.length) {
        const detail = document.createElement('details');
        detail.innerHTML = '<summary>Detector diagnostics</summary><p>Extra changed squares and lighting warnings do not prove a wrong move or label.</p>';
        const entries = document.createElement('ul');
        for (const row of diagnosticRows) {
          const entry = document.createElement('li');
          entry.textContent = 'Ply ' + row.ply + ' · ' + diagnostics(row).join(' · ');
          entries.append(entry);
        }
        detail.append(entries);
        list.append(detail);
      }
      report.rows.forEach((row, i) => {
        if (!blockers(row).length) return;
        const item = document.createElement('details'), decision = report.reviews[i];
        item.innerHTML = '<summary>Ply ' + row.ply + ' · ' + esc(blockers(row).join(' · ')) +
          (decision ? ' · ' + esc(decision.choice) : '') + '</summary>';
        item.ontoggle = () => {
          if (!item.open) return;
          const select = $('#frame-choice');
          if (row.frame === null) {
            if (!item.querySelector("img")) item.insertAdjacentHTML("beforeend", position(data, data.steps[row.ply]));
          } else if (select) {
            select.selectedIndex = frames.findIndex(f => f.frame === row.frame);
            select.onchange();
          }
        };
        if (decision) item.insertAdjacentHTML('beforeend', '<p>' + esc(decision.note) + '</p>');
        if (!data.published) {
          const note = document.createElement('input');
          note.placeholder = 'Reason for decision'; note.maxLength = 500;
          note.setAttribute('aria-label', 'Reason for decision');
          item.append(note);
          for (const choice of (row.frame === null ? ['exclude'] : ['retain','exclude'])) {
            const btn = document.createElement('button');
            btn.textContent = choice === 'retain' ? 'Keep photo' : 'Exclude from dataset';
            item.append(btn);
            btn.onclick = async () => {
              try { await api(endpoint + '/review', {row:i, choice, note:note.value, version:data.sync_version}); reload(); }
              catch (e) { errorBox(error,e); }
            };
          }
        }
        list.append(item);
      });
    }
  }
  const relock = $('#resume-relock');
  if (relock) relock.onclick = async () => {
    relock.disabled = true;
    try { await api(endpoint + '/resume-relock', {}); reload(); }
    catch (e) { errorBox(error, e); relock.disabled = false; }
  };
  if (button) button.onclick = async () => {
    if (action !== 'resume' && !confirm(action === 'publish' ?
       'Send this finished session to M1 and verify a fresh DVC restore? The Pi copy will stay here.' :
       'Remove the verified photos from this Pi? Local photo review will end. The DVC copy will remain on M1.')) return;
    saving = button.disabled = true;
    try {
      await api(endpoint + '/' + action, {confirm: data.id});
      if (!button.isConnected) return;
      if (action === 'resume') return reload();
      transfer = true;
      update(state.live);
    } catch (e) { errorBox(error, e); }
    finally { saving = false; }
  };
  function update(s) {
    if (s.job?.id === data.id && s.job.kind === 'guided' && busy(s)) return reload();
    const working = s.job?.id === data.id && s.job.kind.startsWith('session-') && busy(s);
    if (working) transfer = true;
    if (transfer && !working && !s.disconnected) {
      if (s.job?.id === data.id && s.job.state === 'failed') {
        transfer = false; errorBox(error, new Error(s.job.message));
        const retry = $('#sync-panel > button');
        if (retry) retry.disabled = false;
      } else return reload();
    }
    progress.hidden = !working;
    progress.textContent = working ? s.job.message : '';
    if (!button) return;
    const hint = action === 'publish' ? (s.publisher ? 'Archives photos and existing sync results in DVC. Training approval is separate.' : 'Reconnect M1 to publish.') :
      action === 'remove' ? 'Local photo review ends when you remove the Pi copy.' :
      s.fresh && s.has_board ? '' : 'Show all four markers before resuming.';
    $('#action-hint').textContent = hint;
    button.disabled = saving || busy(s) || s.disconnected ||
      (action === 'publish' && !s.publisher) || (action === 'resume' && (!s.fresh || !s.has_board));
  }
  return {update};
}

export function collectPage(main, id, data, reload) {
  if (!id) return setup(main, data);
  if (id === 'sessions') return list(main, data, reload);
  if (data.job?.state === 'running') return replayPage(main, data, reload);
  if (data.job) {
    main.innerHTML = header() + '<div class="panel stack"><p class="problem"></p><a href="#collect">Return to setup</a></div>';
    $('.problem', main).textContent = data.job.message;
    return {};
  }
  return saved(main, data, reload);
}
