import {$, $$, api, busy, date, dialog, errorBox, esc, fmt, icon, notify, options, picker, size, state} from './ui.js';
import {player, playerMarkup} from './player.js';
import {analysisPage} from './results.js';

function reviewPage(body, meta) {
  const base = '/experiments/' + meta.id;
  body.innerHTML = `<div class="split review annotator">
    <div class="stack">${playerMarkup(meta)}
      <section class="panel capture-details">
        <h2>Capture details</h2>
        <p>${esc(state.options.tests[meta.test][0])} · ${date(meta.captured_at)} · ${size(meta.bytes)}</p>
        <p><b>Empty controls</b> &nbsp; ${esc(meta.empty.join(' '))}</p>
        ${meta.move ? `<p><b>Planned move</b> &nbsp; ${esc(meta.move.slice(0,2))} → ${esc(meta.move.slice(2))}</p>` : ''}
        ${meta.notes ? `<p class="verbatim">${esc(meta.notes)}</p>` : ''}
        <details><summary>Planned actions</summary>${meta.steps.map(([t, label], i) =>
          `<p>${i ? meta.steps[i-1][0] : 0}–${t} s · ${esc(label)}</p>`).join('')}</details>
        <a href="#new/${meta.id}">${icon('repeat')} Repeat test</a>
      </section>
    </div>
    <aside class="panel form-stack">
      <h2>Review intervals</h2>
      <p class="help">Judge visibility from the footage before viewing scores. Mark the first and last frames of each interval. Leave transitions uncertain.</p>
      <form class="form-stack" id="annotation">
        <div class="pair">
          ${['Start', 'End'].map((label, i) => `<div><label>${label} (s)
            <input type="number" min="0" max="121" step="any" name="${i ? 'end' : 'start'}" required
              value="${i ? meta.times.at(-1) : meta.times[0]}"></label>
            <button class="plain link mark" type="button">${icon('target')}Set ${label.toLowerCase()}</button></div>`).join('')}
        </div>
        <label>Visibility<select name="label">${options(state.options.labels, 'uncertain')}</select></label>
        <div><div class="row"><label for="affected">Affected squares</label>
          <button type="button" class="plain link" id="pick-affected">${icon('grid')}Pick on board</button></div>
          <input id="affected" name="squares" maxlength="512" placeholder="e.g. d4 e4">
          <small id="annotation-hint">Enter only squares you can verify in the image.</small></div>
        <button id="add" type="submit">${icon('plus')}Add interval</button>
      </form>
      <div id="intervals"></div>
      ${meta.local ? '' : `<a href="#experiment/${meta.id}/publish">See storage details to restore and edit</a>`}
      <label>Review notes<textarea rows="2" id="notes" maxlength="2000"
        placeholder="Record anything unexpected">${esc(meta.review.notes)}</textarea></label>
      <p class="problem" role="alert" hidden></p>
      <button class="primary" id="save">${icon('check')} Save review</button>
      <a class="next-step" href="#experiment/${meta.id}/analysis">Go to analysis ${icon('arrow')}</a>
    </aside>
  </div>`;
  const video = player(meta);
  const form = $('#annotation'), f = form.elements, list = $('#intervals');
  const problem = $('.problem', body), notes = $('#notes');
  const intervals = meta.review.intervals.map(w => ({...w}));
  let pending = false, dirty = false, digest = meta.review_digest;
  function update(s) {
    $('#save').disabled = busy(s) || pending || !dirty || !meta.local || s.disconnected;
    notes.disabled = pending || !meta.local;
    $('#add').disabled = busy(s) || pending || !meta.local;
    for (const b of $$('.mark', body)) b.disabled = !meta.local;
    $('#annotation').hidden = !meta.local;
    for (const b of $$('button', list)) b.disabled = !meta.local || pending;
  }
  function render() {
    list.hidden = !intervals.length;
    list.innerHTML = intervals.map((w, i) =>
      `<div class="row interval"><button class="plain" type="button" data-jump="${i}">
        <b>${esc(state.options.labels[w.label])}</b>
        <small>${fmt(w.start, 3)}–${fmt(w.end, 3)} s${w.squares ? ' · ' + esc(w.squares) : ''}</small></button>
        <button class="icon-btn plain" aria-label="Remove interval ${i + 1}" data-remove="${i}">${icon('close')}</button></div>`
    ).join('');
    update(state.live);
  }
  function changed() {
    dirty = true;
    $('#save').innerHTML = icon('check') + 'Save review';
    update(state.live);
  }
  function warn(e) {
    if (dirty) { e.preventDefault(); e.returnValue = ''; }
  }
  window.addEventListener('beforeunload', warn);
  notes.oninput = changed;
  $$('.mark', body).forEach((button, i) => button.onclick = () => {
    video.pause();
    if (!video.visible) return errorBox(problem, 'Wait for the image to load before marking it.');
    errorBox(problem, '');
    (i ? f.end : f.start).value = meta.times[video.index];
  });
  $('#pick-affected').onclick = () => {
    video.pause();
    if (!video.visible) return errorBox(problem, 'Wait for this frame to load.');
    picker(f.squares.value, names => { f.squares.value = names; }, false, base + '/board/' + video.index);
  };
  f.label.onchange = () => {
    const unchanged = f.label.value === 'unchanged';
    if (unchanged) f.squares.value = '';
    f.squares.disabled = $('#pick-affected').disabled = unchanged;
    $('#annotation-hint').textContent = f.label.value === 'move' && meta.move ?
      'Leave blank to use the two planned move squares, or enter every changed square.' :
      unchanged ? 'Any flagged square counts as a false candidate here.' :
      'Enter only squares you can verify in the image.';
  };
  list.onclick = e => {
    const b = e.target.closest('button');
    if (!b) return;
    if (b.dataset.jump !== undefined) {
      video.jump(meta.times.findIndex(t => t >= intervals[Number(b.dataset.jump)].start));
    } else {
      intervals.splice(Number(b.dataset.remove), 1);
      changed();
      render();
    }
  };
  form.onsubmit = e => {
    e.preventDefault();
    const start = Number(f.start.value), end = Number(f.end.value);
    const names = f.squares.value.trim().toLowerCase().split(/[\s,]+/).filter(Boolean);
    if (!meta.times.some(t => t >= start && t <= end)) return errorBox(problem, 'Include at least one captured frame.');
    if (intervals.some(w => w.start <= end && w.end >= start)) return errorBox(problem, 'Check for overlapping times, including shared endpoints.');
    if (!names.every(n => /^[a-h][1-8]$/.test(n))) return errorBox(problem, 'Enter square names like d4 e4.');
    errorBox(problem, '');
    intervals.push({start, end, label: f.label.value, squares: names.join(' ')});
    intervals.sort((a,b) => a.start - b.start);
    f.squares.value = '';
    changed();
    render();
  };
  $('#save').onclick = async () => {
    pending = true;
    update(state.live);
    errorBox(problem, '');
    try {
      const saved = await api(base.slice(1) + '/review', {previous: digest, notes: notes.value, intervals});
      digest = saved.digest;
      dirty = false;
      $('#save').innerHTML = icon('check') + 'Review saved';
      notify('Review saved. Run analysis to include these labels.');
    } catch (err) { errorBox(problem, err); }
    finally { pending = false; if (body.isConnected) update(state.live); }
  };
  render();
  return {update, canLeave: () => !dirty || confirm('Leave without saving your review changes?'), destroy() {
    video.destroy();
    window.removeEventListener('beforeunload', warn);
  }};
}

function publishPage(body, meta) {
  const receipt = meta.receipt;
  body.innerHTML = `<div class="split setup">
    <section class="panel publish">
      <h2>${meta.published ? 'Verified on M1' : 'Publish to M1'}</h2>
      <p>${meta.published ? 'The DVC restore matched the recording and the reports were verified.' :
        'Transfer the original recording to the M1 DVC store and save your analysis reports alongside the project.'}</p>
      <ol class="timeline">
        <li><span>1</span><p>Copy and verify the original files.</p></li>
        <li><span>2</span><p>Version the recording with DVC.</p></li>
        <li><span>3</span><p>Restore into a fresh cache and match every SHA-256 hash.</p></li>
        <li><span>4</span><p>Copy and verify the review and analysis results.</p></li>
      </ol>
      <p class="help">Publishing is private to M1. The DVC pointer and inventory are staged there for Git review. No files are pushed to GitHub.</p>
      ${receipt ? `<details open><summary>Last verified archive</summary>
        <p>${date(receipt.verified_at)} · ${Number(receipt.files)} files</p>
        <code>${esc(receipt.pointer)}</code></details>` : ''}
    </section>
    <aside class="panel form-stack">
      <h2>Storage</h2>
      <dl><div><dt>M1 publisher</dt><dd id="publisher"></dd></div>
        <div><dt>Pi recording</dt><dd>${meta.local ? size(meta.bytes) : 'Removed'}</dd></div>
        <div><dt>Frames</dt><dd>${meta.frames}</dd></div>
        <div><dt>Analysis runs</dt><dd>${meta.history.length}</dd></div>
      </dl>
      ${meta.stale ? `<p>Review changed. <a href="#experiment/${meta.id}/analysis">Run analysis again</a> before publishing.</p>` : ''}
      <p id="archive-hint" class="help"></p>
      ${!meta.local ? `<button id="restore" class="primary">${icon('download')}Restore to Pi</button>` :
        meta.published ? `<button id="remove">Remove Pi recording</button>
        <p class="help">The results remain available. You can restore the recording from M1 for playback.</p>` :
        `<button class="primary" id="publish">${icon('upload')}Publish to M1</button>`}
      <p role="alert" class="problem" hidden></p>
    </aside>
  </div>`;
  let sending = false;
  const action = !meta.local ? 'restore' : meta.published ? 'remove' : 'publish';
  const button = $('#' + action);
  function update(s) {
    const online = s.publisher && !s.disconnected;
    $('#publisher').textContent = online ? 'Connected' : 'Offline';
    $('#publisher').className = online ? 'good' : 'warn';
    $('#archive-hint').textContent = action === 'remove' ? 'The Pi rechecks the recording before removal.' :
      online ? (action === 'restore' ? 'Copy the verified recording back for replay.' :
      'The Pi keeps its copy until you choose to remove it.') :
      'Wake the M1 and start the ChessVision publisher there. Reconnection is automatic.';
    button.disabled = sending || busy(s) || s.disconnected || (action !== 'remove' && !online) ||
      (action === 'publish' && meta.stale) || (action === 'restore' && !receipt);
    if (!meta.local && !receipt) {
      $('#archive-hint').textContent = 'The Pi has a report but no verified archive receipt. Check this recording on M1.';
    }
    $$('.timeline li', body).forEach((li,i) => {
      const active = busy(s) && s.job.id === meta.id && s.job.kind === 'publish' ? s.job.done : 0;
      li.classList.toggle('past', meta.published || i + 1 < active);
      li.classList.toggle('current', i + 1 === active);
    });
  }
  async function run() {
    sending = true;
    button.disabled = true;
    errorBox($('.problem', body), '');
    try {
      await api('experiments/' + meta.id + '/' + action, action === 'remove' ? {confirm: meta.id} : {});
    } catch (e) { errorBox($('.problem', body), e); }
    finally { sending = false; }
  }
  button.onclick = () => {
    if (action !== 'remove') return run();
    const box = dialog('Remove the Pi recording?', `
      <p>This removes ${size(meta.bytes)} of images for <b>${esc(meta.name)}</b> from this Pi. Your M1 archive and the review and results stay available.</p>
      <div class="actions"><button id="cancel-remove">Cancel</button><button class="danger" id="confirm-remove">Remove recording</button></div>`);
    $('#cancel-remove').onclick = () => box.close();
    $('#confirm-remove').onclick = () => { box.close(); run(); };
  };
  return {update};
}

export function experimentPage(main, meta, tab) {
  if (!meta || !['review','analysis','publish'].includes(tab)) throw Error('Choose a saved experiment.');
  const link = '#experiment/' + meta.id + '/';
  main.innerHTML = `<a href="#experiments" class="back">${icon('back')}Experiments</a>
    <div class="row heading"><h1>${esc(meta.name)}</h1>
      ${tab === 'publish' ? `<a href="#new/${meta.id}" class="button">${icon('repeat')}Repeat test</a>` :
        `<a class="button primary" href="${link}publish">${icon(meta.published ? 'check' : 'upload')}${meta.published ? 'Published' : 'Publish to M1'}</a>`}
    </div>
    <nav class="tabs" aria-label="Experiment">
      ${['review','analysis','publish'].map(t =>
        `<a href="${link + t}" ${t === tab ? 'aria-current="page"' : ''}>${t[0].toUpperCase() + t.slice(1)}</a>`).join('')}
    </nav>
    ${meta.stopped_early ? `<p class="caution">${esc(meta.interruption || 'Stopped early.')} Only the frames saved before stopping are included.</p>` : ''}
    <div id="job" role="status" hidden><b></b><progress></progress></div>
    <div id="experiment-body"></div>`;
  const page = {review: reviewPage, analysis: analysisPage, publish: publishPage}[tab]($('#experiment-body'), meta);
  return {destroy: page.destroy, canLeave: page.canLeave, update(s) {
    const job = s.job;
    const show = job?.id === meta.id && job.state !== 'complete';
    $('#job').hidden = !show;
    if (show) {
      $('#job b').textContent = job.message;
      $('#job').classList.toggle('problem', job.state === 'failed');
      $('#job progress').hidden = job.state === 'failed';
      $('#job progress').max = job.total;
      const transferring = job.kind === 'publish' || job.kind === 'restore';
      $('#job progress').value = transferring ? Math.max(0, job.done - 1) + (job.transfer_percent || 0) / 100 : job.done;
    }
    page.update(s);
  }};
}
