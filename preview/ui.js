// Shared, dependency-free controls used by the Pi web pages.
export const $ = (selector, root = document) => root.querySelector(selector);
export const $$ = (selector, root = document) => [...root.querySelectorAll(selector)];
export const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[c]);
export const fmt = (n, precision = 2) => Number.isFinite(n) ? n.toFixed(precision) : '—';
export function clock(t) {
  const tenths = Math.round(t * 10);
  return String(Math.floor(tenths / 600)).padStart(2, '0') + ':' +
    (tenths % 600 / 10).toFixed(1).padStart(4, '0');
}
export const size = bytes => bytes >= 1e9 ? (bytes / 1e9).toFixed(1) + ' GB' :
  bytes >= 1e6 ? (bytes / 1e6).toFixed(1) + ' MB' : bytes >= 1000 ? (bytes / 1000).toFixed(1) + ' KB' : bytes + ' B';
export function date(iso) {
  if (!iso || !Number.isFinite(Date.parse(iso))) return 'Date unknown';
  const options = {month: 'short', day: 'numeric', year: 'numeric'};
  if (iso.length === 10) return new Date(iso + 'T00:00:00').toLocaleDateString(undefined, options);
  return new Date(iso).toLocaleString(undefined, {...options, hour: 'numeric', minute: '2-digit'});
}
export const busy = s => s.job?.state === 'running';
export const ready = s => s.fresh && s.still && s.markers?.length === 4 && s.alignment_error <= 5 && !busy(s);
export const state = {live: {}, options: {}, controls: '', view: 'camera', token: null};
const shapes = {
  menu: 'M3 5h18M3 12h18M3 19h18',
  eye: 'M2 12Q12 -2 22 12Q12 26 2 12ZM15 12a3 3 0 1 1-6 0 3 3 0 0 1 6 0',
  flask: 'M9 3h6M10 3v6L3 19q-1 2 2 2h14q3 0 2-2L14 9V3M7 14h10',
  chip: 'M5 5h14v14H5zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3M19 9h3m-3 6h3M9 9h6v6H9z',
  balance: 'M12 3v18M7 21h10M3 6h18M5 6l-4 10q4 4 8 0zm14 0-4 10q4 4 8 0zM1 16h8m6 0h8',
  cube: 'M12 2 3 7v10l9 5 9-5V7ZM3 7l9 5 9-5m-9 5v10',
  knight: 'M5 21h14l-1-3H6zM7 18q0-4 6-8l-6 3-3-2 5-7 1-2 3 2q8 1 5 14M10 7h.1',
  file: 'M14 2H5v20h14V7zM14 2v6h5M8 12h8M8 16h6',
  storage: 'M3 6a9 3 0 1 0 18 0a9 3 0 1 0-18 0M3 6v12a9 3 0 0 0 18 0V6M3 12a9 3 0 0 0 18 0',
  plus: 'M5 12h14M12 5v14',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9.3 9a2.8 2.8 0 1 1 4.5 2.2Q12 12.4 12 14m0 3h.01',
  scan: 'M3 8V5q0-2 2-2h3m8 0h3q2 0 2 2v3m0 8v3q0 2-2 2h-3m-8 0H5q-2 0-2-2v-3',
  motion: 'M6 4v16l13-8z',
  target: 'M20 12a8 8 0 1 1-16 0 8 8 0 0 1 16 0M12 1v6m0 10v6M1 12h6m10 0h6',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2',
  pulse: 'M1 12h5l4-10 5 20 3-10h5',
  camera: 'M2 8q0-2 2-2h3l2-3h6l2 3h3q2 0 2 2v10q0 2-2 2H4q-2 0-2-2ZM16 13a4 4 0 1 0-8 0 4 4 0 0 0 8 0',
  grid: 'M3 3h18v18H3zM3 9h18M3 15h18M9 3v18M15 3v18',
  expand: 'M14 3h7v7M3 14v7h7M21 3l-7 7M3 21l7-7',
  close: 'M5 5l14 14M19 5 5 19',
  arrow: 'M3 12h18M14 5l7 7-7 7',
  back: 'M21 12H3M10 5l-7 7 7 7',
  chevron: 'M9 5l7 7-7 7',
  check: 'M4 12l5 5L20 6',
  circle: 'M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
  upload: 'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 16V3m-6 6 6-6 6 6',
  download: 'M3 16v3q0 2 2 2h14q2 0 2-2v-3M12 3v13m-6-6 6 6 6-6',
  prev: 'M5 5v14m14 0L9 12l10-7Z',
  next: 'M19 5v14M5 5l10 7-10 7Z',
  pause: 'M8 5v14m8 0v14',
  stop: 'M5 5h14v14H5z',
  repeat: 'M3 4v6h6M3 10a9 9 0 1 1 2 8',
  search: 'M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0m-2 6 6 6',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M12 6v6l4 2',
  book: 'M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14',
};
export function icon(name) {
  return `<svg aria-hidden="true" class="icon glyph-${name}" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-linecap="round" stroke-linejoin="round" stroke-width="1.85"><path d="${shapes[name]}"/></svg>`;
}

export async function api(path, data) {
  const opts = data === undefined ? {} : {
    method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  };
  const response = await fetch('/' + path, {...opts, signal: AbortSignal.timeout(10000)});
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'Could not complete the request.');
  if (result.token) {
    state.live.job = result;
    state.token = result.token;
  }
  return result;
}

let timeout;
export function notify(message, warning = false) {
  clearTimeout(timeout);
  const box = $('#notice');
  box.textContent = message;
  box.classList.toggle('problem', warning);
  box.hidden = !message;
  if (message) timeout = setTimeout(() => box.hidden = true, warning ? 8500 : 3200);
}

export function dialog(title, content) {
  const box = $('#modal');
  box.innerHTML = `<div class="row"><h2 id="modal-title">${esc(title)}</h2>
    <button type="button" class="plain icon-btn" aria-label="Close dialog">${icon('close')}</button></div>
    ${content}`;
  $('.icon-btn', box).onclick = () => box.close();
  if (!box.open) box.showModal();
  box.scrollTop = 0;
  return box;
}

export function errorBox(el, error) {
  el.hidden = !error;
  el.textContent = error?.message || error || '';
}

export function options(items, selected) {
  return Object.entries(items).map(([id, item]) =>
    `<option value="${esc(id)}" ${id === selected ? 'selected' : ''}>${esc(Array.isArray(item) ? item[0] : item)}</option>`
  ).join('');
}

export function cameraPanel(guided = false) {
  const switcher = `<div class="segments">
    <button type="button" data-view="camera">${guided ? '' : icon('camera')} Camera</button>
    <button type="button" data-view="board">${guided ? '' : icon('grid')} Aligned board</button>
  </div>`;
  return `<section class="feed${guided ? ' guided-feed' : ''}" aria-label="Preview">
    ${guided ? `<div class="feed-head"><h2>Live camera</h2>${switcher}
      <button id="expand-camera" class="plain icon-btn" type="button" aria-label="Expand preview">${icon('scan')}</button></div>` : ''}
    <div class="media" id="live-media">
      <img alt="Pi camera feed" id="live-image" hidden>
      <div class="cover">Connecting to the camera…</div>
      <span class="live" hidden><i class="dot"></i>LIVE</span>
      <button class="expand icon-btn" type="button" aria-label="Expand preview">${icon('expand')}</button>
    </div>
    ${guided ? `<div class="feed-stats"><span>${icon('scan')}<span id="feed-markers"></span></span>
      <span>${icon('pulse')}<span id="feed-motion"></span></span>
      <span>${icon('target')}<span id="feed-alignment"></span></span><small id="resolution" hidden></small></div>` :
      `<div class="row toolbar">${switcher}<small id="resolution"></small></div>`}
  </section>`;
}

export function setupCamera() {
  const media = $('#live-media'), image = $('#live-image');
  const cover = $('.cover', media);
  let inFlight = false, lastStamp = null, lastView = '', blob;
  const expand = $('.expand', media);
  const toggle = () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else if (media.requestFullscreen) media.requestFullscreen().catch(() => media.classList.toggle('expanded'));
    else media.classList.toggle('expanded');
  };
  expand.onclick = toggle;
  const outside = $('#expand-camera');
  if (outside) outside.onclick = toggle;
  const views = $$('[data-view]');
  for (const button of views) button.onclick = () => {
    state.view = button.dataset.view;
    update(state.live);
  };
  async function update(s) {
    if (outside) {
      const ok = s.fresh && !s.recording;
      $('#feed-markers').textContent = ok ? (s.markers?.length || 0) + ' of 4 markers' : '—';
      $('#feed-motion').textContent = !ok || !s.has_board ? '—' : s.still ? 'Still' : s.motion >= 3 ? 'Moving' : 'Settling';
      $('#feed-alignment').textContent = ok && s.alignment_error != null ? fmt(s.alignment_error, 1) + ' px' : '—';
    }
    const view = s.recording ? 'camera' : state.view;
    for (const button of views) {
      button.setAttribute('aria-pressed', String(view === button.dataset.view));
      button.disabled = !!s.recording && button.dataset.view === 'board';
    }
    $('#resolution').textContent = view === 'camera' ? '960 × 540' : '720 × 720';
    if (!s.fresh || (view === 'board' && !s.has_board)) {
      cover.textContent = s.fresh ? 'Show all four markers to align the board.' :
        s.updated_at ? 'Camera feed paused. Reconnecting…' : s.state;
      cover.hidden = false;
      image.hidden = true;
      $('.live', media).hidden = true;
      lastStamp = null;
      return;
    }
    if (inFlight || (s.updated_at === lastStamp && lastView === view)) return;
    inFlight = true;
    try {
      const response = await fetch('/' + view + '.jpg', {signal: AbortSignal.timeout(3000)});
      if (!response.ok || response.status === 204) throw Error();
      const data = await response.blob();
      if (!media.isConnected || (state.live.recording ? 'camera' : state.view) !== view || !state.live.fresh) return;
      const previous = blob;
      image.src = blob = URL.createObjectURL(data);
      if (previous) URL.revokeObjectURL(previous);
      image.alt = view === 'camera' ? 'Live Pi camera' : 'Aligned board, a1 at bottom left';
      image.hidden = false;
      cover.hidden = true;
      $('.live', media).hidden = false;
      lastStamp = s.updated_at;
      lastView = view;
    } catch {
      cover.textContent = 'Waiting for the next frame…';
      cover.hidden = false;
      $('.live', media).hidden = true;
    } finally { inFlight = false; }
  }
  return {update, destroy() { if (blob) URL.revokeObjectURL(blob); }};
}

export function picker(value, onApply, reference = false, frame = '') {
  const box = dialog(frame ? 'Choose affected squares' : reference ? 'Set reference' : 'Choose empty squares', `
    <p>${frame ? 'Tap the squares you can verify in this recording. The image uses the original board lock.' :
       'Tap squares you know are empty. Include both colours and avoid squares you’ll move through.'}</p>
    <div class="picker">
      <img src="${esc(frame || '/board.jpg')}" alt="Aligned playing area" id="picker-image">
      <div id="picker-grid" role="group" aria-label="${frame ? 'Affected squares' : 'Lighting controls'}"></div>
    </div>
    <form>
      <label>${frame ? 'Affected' : 'Empty'} squares<input id="controls" type="text" autocomplete="off" value="${esc(value)}" placeholder="a3 b3 g6 h6" ${frame ? '' : 'required'}></label>
      <p class="help">Use a1 at the bottom left. You can also type square names.</p>
      ${reference ? '<p>The next still frame becomes your comparison image. Keep your hands clear.</p>' : ''}
      <p class="problem" role="alert" hidden></p>
      <button class="primary wide">${icon('check')}${reference ? 'Set clear reference' : 'Use these squares'}</button>
    </form>`);
  const input = $('#controls'), grid = $('#picker-grid');
  const picture = $('#picker-image');
  picture.onerror = () => {
    grid.hidden = true;
    errorBox($('.problem', box), 'Board image unavailable. You can still type the squares below.');
  };
  const tokens = () => new Set(input.value.toLowerCase().split(/[\s,]+/).filter(Boolean));
  grid.innerHTML = Array.from({length: 64}, (_, i) => {
    const name = 'abcdefgh'[i % 8] + (8 - Math.floor(i / 8));
    return `<button data-square="${name}" type="button" aria-label="${name}">${name}</button>`;
  }).join('');
  input.oninput = () => {
    const set = tokens();
    for (const b of grid.children) b.setAttribute('aria-pressed', String(set.has(b.dataset.square)));
  };
  input.oninput();
  grid.onclick = e => {
    const name = e.target.dataset.square;
    if (!name) return;
    const set = tokens();
    if (set.has(name)) set.delete(name); else set.add(name);
    input.value = [...set].join(' ');
    input.oninput();
  };
  $('form', box).onsubmit = async e => {
    e.preventDefault();
    const btn = $('.primary', box);
    btn.disabled = true;
    try {
      const names = [...tokens()];
      if (!names.every(s => /^[a-h][1-8]$/.test(s))) throw Error('Use names like d4 and e4.');
      if (!frame && new Set(names.map(s => (s.charCodeAt(0) + Number(s[1])) % 2)).size < 2) {
        throw Error('Choose empty squares of both colours, such as a3 and b3.');
      }
      await onApply(names.join(' '));
      box.close();
    } catch (err) { errorBox($('.problem', box), err); }
    finally { btn.disabled = false; }
  };
}

export function guide() {
  const s = state.live;
  const measurements = s.fresh && !s.recording ? `<details><summary>Latest camera measurements</summary>
    <p>${esc(s.state)}. Values at the time you opened this guide.</p>
    <dl><div><dt>Motion score</dt><dd>${fmt(s.motion, 3)}</dd></div>
    <div><dt>Marker IDs</dt><dd>${esc(s.markers?.join(', ') || '—')}</dd></div>
    <div><dt>Reference drift</dt><dd>${s.reference ? fmt(s.drift_px) + ' px' : 'No reference'}</dd></div>
    <div><dt>Lighting error</dt><dd>${fmt(s.fit_error, 3)}</dd></div>
    <div><dt>Empty controls</dt><dd>${esc(s.empty_controls?.join(' ') || '—')}</dd></div>
    <div><dt>Pi processing</dt><dd>${fmt(s.processing_ms, 1)} ms</dd></div>
    <div><dt>Pi space free</dt><dd>${size(s.free)}</dd></div></dl>
    <p>After changing the room lighting, reset the camera to lock exposure, white balance and focus again. This clears the live reference. Saved recordings stay intact.</p>
    <button id="refresh-camera" ${busy(s) ? 'disabled' : ''}>${icon('repeat')}Reset camera</button></details>` : '';
  const collecting = location.hash.startsWith('#collect');
  dialog('Workspace guide', `
    <p>Use Collect for guided games and Experiments for timed tests. A clock beside a section means its tools are planned.</p>
    <details ${collecting ? 'open' : ''}><summary>Record a guided replay</summary>
      <p>Start with train_01 in daylight. Set up the standard position, check the aligned board and lock it. Keep captured pieces nearby for promotions.</p>
      <p>Follow the intended board. Wait for stillness, capture and compare the frozen photo with the diagram before accepting. Step away from the board for the entire burst.</p>
      <p>Retake discards an unaccepted photo. Undo (U) reopens the last decision. Skip (S) leaves a gap for a move you already played. Pause (Q) saves progress. Resume from Sessions without moving the board or camera.</p>
    </details>
    <details ${collecting ? '' : 'open'}><summary>1. Inspect the camera</summary>
      <p>Use any known position. Fit all four corner markers in view. Check that a1 appears at the bottom left in Aligned board.</p>
      <p><b>Set reference</b> compares future images with a clear board. Select several truly empty squares on both colours that will stay empty. A new capture uses its own first frame.</p>
      <p><b>Markers</b> locate the playing area. <b>Alignment</b> is their average error in straightened pixels. <b>Still</b> means motion has settled. A stationary hand can still hide a piece.</p>
      <p><b>Lighting</b> compares your empty squares with the reference. <b>Edge activity</b> measures a narrow band outside the grid. Orange squares indicate pixel changes from pieces, shadows or obstructions.</p>
    </details>
    ${measurements}
    <details><summary>2. Capture a test</summary>
      <p>Start with Baseline, then Stationary hand. Give each experiment a name, confirm the empty squares, then choose Start capture. Keep your hands clear while the Pi locks the board. Follow the countdown once recording starts.</p>
      <p>For a move, enter the source and destination, such as e2 e4. Keep both out of the empty controls. You can leave the lamp off for a consistent baseline.</p>
      <p>For Step 5.13, repeat each of the seven guided tests three times. Restore the original position between recordings. Use Repeat test for a new copy of the setup.</p>
    </details>
    <details><summary>3. Review what happened</summary>
      <p>Play or step through the camera frames. Pause at the first verified frame, choose <b>Set start</b>, then do the same for <b>Set end</b>. Select visibility, choose <b>Add interval</b> and <b>Save review</b>. The marked frames count at both ends. Avoid overlapping times.</p>
      <p>Label only intervals you can verify. Include the specific squares you saw covered, shadowed or changed. Leave transitions uncertain. The planned timings are guidance, never automatic labels.</p>
    </details>
    <details><summary>4. Analyze the recording</summary>
      <p>Choose the tools you need. Start with all four for Step 5.13. Compare motion against the previous frame with square changes against your clear reference. Select Fixed alignment to inspect a stationary board when a hand covers the markers.</p>
      <p>For a matched edge and pilot comparison on an unmoved board, run all four again with <b>Fixed at capture lock</b>. Click the plot to see the matching image, then expand <b>All 64 square scores</b>. A false clear passes an obstructed frame. A missed readable frame blocks a clear view.</p>
      <p>Each analysis saves its own report, scores and plot. A failed lighting fit makes candidates unreliable. A real move can fail the readability pilot. No model confirms visibility or accepts moves.</p>
    </details>
    <details><summary>5. Publish and verify</summary>
      <p>With the M1 online, choose <b>Publish to M1</b> on the Publish tab. The Pi shows copy progress. Closing the browser leaves the job running. DVC stores the raw images on M1. Finish reviewing your frames first. Once verified, choose <b>Remove Pi copy</b> to free space. Your reports and labels stay on M1.</p>
      <p>If the publisher is offline, wake the M1 and run <code>sh preview/workspace.sh</code> from the project on your Mac. Retry once the publisher connects.</p>
    </details>
    <details><summary>6. Open past experiments</summary>
      <p>Open <b>Experiments</b>. Search the M1 catalog by name or folder. Supporting data includes setup and calibration. Study reports collect findings across recordings.</p>
      <p>Choose a result to load just that file. The Pi saves a small index so you can still search when M1 is offline. Use <b>Refresh</b> once connected.</p>
      <p>Choose <b>Reanalyze</b> to run a supported tool. Start with a short range. Only the reference and selected frames stream through Pi memory. The new report, scores and plot are saved together on M1. Previous versions stay available.</p>
    </details>`);
  const refresh = $('#refresh-camera');
  if (refresh) refresh.onclick = async () => {
    if (state.live.reference && !confirm('Reset the camera and clear the current live reference?')) return;
    refresh.disabled = true;
    try {
      await api('refresh', {});
      $('#modal').close();
      notify('Resetting the camera. Keep the board steady.');
    } catch (error) {
      $('#modal').close();
      notify(error.message, true);
    }
  };
}
