import {$, $$, api, busy, date, errorBox, esc, icon, options, size, state} from './ui.js';
import {category} from './catalog.js';
import {bindManage, manageButton} from './manage.js';

const base = meta => '#archive/' + meta.id;
const path = (meta, file) => base(meta) + '/file/' + file.id;
const isRun = version => version.startsWith('analysis-');

function versionName(version) {
  if (!version) return 'Study results';
  if (!isRun(version)) return version;
  const stamp = version.slice(9).replace(/^(\d{4})(\d\d)(\d\d)-(\d\d)(\d\d)(\d\d)-(\d{6})$/,
    '$1-$2-$3T$4:$5:$6.$7Z');
  return 'Analysis · ' + new Date(stamp).toLocaleString(undefined, {
    month: 'short', day: 'numeric', year: 'numeric', hour: 'numeric', minute: '2-digit', second: '2-digit'
  });
}

const titles = {
  'pilot_games.md': 'Pilot games and special moves', 'label_check.md': 'Square label verification',
  'guided_recorder.md': 'Guided recorder checks',
  'report.md': 'Analysis report', 'scores.csv': 'Frame scores', 'plot.svg': 'Signal plot',
  'analysis.json': 'Full analysis', 'review.json': 'Review and labels',
  'change_moves.md': 'Guided move findings', 'change_moves_audit.png': 'Capture audit',
  'change_lighting.md': 'Lighting study', 'change_lighting_regions.png': 'Lighting by region',
  'edge_band.md': 'Edge activity', 'readability.md': 'Board readability', 'readability_windows.csv': 'Reviewed intervals',
  'candidate_experiments.md': 'Candidate workload', 'change_still.md': 'Stationary board study',
  'change_still_live.md': 'Two-minute recording', 'drift-diagnosis.md': 'Camera drift findings',
  'camera_setup.md': 'Camera setup', 'change_e2e4.md': 'Pawn move findings'
};

function resultList(meta) {
  if (!meta.reports.length) return `<section class="panel no-files"><h2>No saved results</h2>
    <p>${meta.replay ? 'Run an analysis to save the first report for this recording.' :
      'This collection is inventoried on M1. No separate results are linked to it.'}</p></section>`;
  const groups = new Map();
  const order = {md: 0, svg: 1, png: 1, csv: 2, json: 3};
  for (const file of meta.reports) {
    if (!groups.has(file.version)) groups.set(file.version, []);
    groups.get(file.version).push(file);
  }
  return [...groups].sort(([a], [b]) => b.localeCompare(a)).map(([version, files]) => {
    const ext = file => file.name.split('.').pop();
    files.sort((a, b) => order[ext(a)] - order[ext(b)]);
    return `<section class="table file-group"><header class="row"><h2>${esc(versionName(version))}</h2>
      <small>${files.length} ${files.length === 1 ? 'file' : 'files'}</small></header>
      ${files.map(file => {
        const format = ext(file), title = titles[file.name];
        const symbol = {md: 'book', png: 'pulse', svg: 'pulse', csv: 'grid', json: 'file'}[format];
        return `<a class="study-link" href="${path(meta, file)}">
          ${icon(symbol)}<span><strong>${esc(title || file.name)}</strong>
          ${title ? `<small>${esc(file.name)}</small>` : ''}</span><small>${size(file.bytes)}</small>${icon('chevron')}</a>`;
      }).join('')}</section>`;
  }).join('');
}

function facts(meta) {
  const study = meta.group === 'reports';
  const rows = study ? [['Location', 'M1'], ['Files', meta.reports.length]] :
    [['Test', category(meta)], ['Captured', date(meta.captured_at)], ['Stored files', meta.files],
     ['Collection size', size(meta.bytes)]];
  if (meta.replay) rows.push([meta.replay === 'guided' ? 'Moves' : 'Frames',
    meta.replay === 'guided' ? meta.frames - 1 : meta.frames]);
  const unavailable = meta.status === 'incomplete' ? 'This capture is incomplete. Reanalysis is unavailable.' :
    meta.status === 'pending' ? 'Publication is incomplete. Finish publishing the capture from the Pi.' :
    'This collection has no compatible reanalysis tool.';
  return `<aside class="panel archive-facts">
    <h2>${icon('storage')}${study ? 'Study' : 'Collection'} on M1</h2>
    <dl>${rows.map(([key,value]) => `<div><dt>${key}</dt><dd>${esc(value)}</dd></div>`).join('')}</dl>
    <p class="help">${meta.replay ?
      'Opening a result loads only that file. Reanalysis streams selected frames through Pi memory.' :
      study ? 'These reports combine findings from multiple recordings. Open any file to read it or download a copy.' :
      unavailable}</p>
    ${meta.can_repeat ? `<p><a href="#new/${meta.id}">${icon('repeat')}Repeat test</a></p>` : ''}
    <details><summary>Source details</summary><small>Folder</small><code>${esc(meta.path)}</code>
      ${meta.fingerprint ? `<small>Capture revision</small><code>${esc(meta.revision)}</code>
      <small>Inventory SHA-256</small><code>${esc(meta.fingerprint)}</code>` : ''}</details>
  </aside>`;
}

// Format the simple Markdown used by our reports. Never inject source HTML,
// load an embedded image automatically, or follow links outside the catalog.
function markdown(source, meta, current) {
  const inline = raw => esc(raw)
    .replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/!?\[([^\]]+)\]\(([^)]+)\)/g, (_, label, url) => {
      const name = url.split('#')[0].split('/').pop();
      const file = meta.reports.find(f => f.name === name && f.version === current.version);
      return file ? `<a href="${path(meta, file)}">${label}</a>` : label;
    });
  const lines = source.split(/\r?\n/);
  const out = [];
  const cells = line => line.trim().replace(/^\||\|$/g, '').split('|').map(s => s.trim());
  const row = (line, tag) => '<tr>' + cells(line).map(s => `<${tag}>${inline(s)}</${tag}>`).join('') + '</tr>';
  for (let i = 0; i < lines.length; i++) {
    const text = lines[i].trim();
    if (!text) continue;
    if (text.startsWith('```')) {
      const code = [];
      while (++i < lines.length && !lines[i].startsWith('```')) code.push(lines[i]);
      out.push('<pre>' + esc(code.join('\n')) + '</pre>');
    } else if (/^#{1,6}\s/.test(text)) {
      const tag = text.startsWith('# ') ? 'h2' : 'h3';
      out.push(`<${tag}>${inline(text.replace(/^#+\s/, ''))}</${tag}>`);
    } else if (text.includes('|') && /^\s*\|?\s*:?-{2,}/.test(lines[i + 1] || '')) {
      const body = [];
      i++;
      while (lines[i + 1]?.includes('|')) body.push(row(lines[++i], 'td'));
      out.push(`<div class="scroll-table"><table><thead>${row(text,'th')}</thead><tbody>${body.join('')}</tbody></table></div>`);
    } else {
      let paragraph = text;
      while (lines[i + 1]?.trim() && !/^\s*(?:#|```|\||[-*]\s|\d+\.\s|!\[)/.test(lines[i + 1])) {
        paragraph += ' ' + lines[++i].trim();
      }
      out.push(`<p>${inline(paragraph.replace(/^[-*]\s/, '• '))}</p>`);
    }
  }
  return out.join('');
}

function scores({rows, more, columns}) {
  if (!rows.length) return '<p>This table has no rows.</p>';
  return `<p class="help">Showing ${more ? 'the first ' : ''}${rows.length - 1} rows and ${Math.min(columns,64)}
    of ${columns} columns. Download the CSV for the complete table.</p><div class="scroll-table">
    <table>${rows.map((row, i) => {
      const tag = i ? 'td' : 'th';
      return '<tr>' + row.map(cell => `<${tag}>${esc(cell)}</${tag}>`).join('') + '</tr>';
    }).join('')}</table></div>`;
}

function reader(body, meta, current) {
  if (!current) throw Error('This file is no longer in the catalog. Reopen the experiment.');
  const url = '/archive/' + meta.id + '/files/' + current.id;
  body.innerHTML = `<section class="panel reader">
    <div class="row result-bar"><label>Result<select id="result-file">
      ${meta.reports.map(f => `<option value="${f.id}" ${f.id === current.id ? 'selected' : ''}>
        ${esc(versionName(f.version))} · ${esc(f.name)}</option>`).join('')}</select></label>
      <a class="button" href="${url}?download=1" download>${icon('download')}Download · ${size(current.bytes)}</a></div>
    <article id="document" aria-live="polite">Loading from M1…</article></section>`;
  $('#result-file', body).onchange = event => location.replace(base(meta) + '/file/' + event.target.value);
  const target = $('#document', body), controller = new AbortController();
  let object;
  async function load() {
    try {
      const response = await fetch(url, {signal: controller.signal});
      if (!response.ok) throw Error((await response.json()).error);
      if (/\.(png|svg)$/.test(current.name)) {
        const blob = await response.blob();
        if (controller.signal.aborted) return;
        object = URL.createObjectURL(blob);
        const image = new Image();
        image.alt = titles[current.name] || current.name;
        image.src = object;
        image.onerror = () => target.textContent = 'Could not display the image. Try downloading it.';
        target.replaceChildren(image);
      } else if (current.name.endsWith('.csv')) {
        target.innerHTML = scores(await response.json());
      } else if (current.name.endsWith('.md')) {
        target.innerHTML = markdown(await response.text(), meta, current);
      } else {
        const text = await response.text();
        const pre = document.createElement('pre');
        pre.textContent = text.slice(0, 75000);
        target.replaceChildren(pre);
        if (text.length > 75000) target.prepend('Preview truncated. Download the full JSON to see every row.');
      }
    } catch (e) {
      if (controller.signal.aborted) return;
      target.innerHTML = `<p class="problem">${esc(e.message)}</p><button>Retry</button>`;
      $('button', target).onclick = load;
    }
  }
  load();
  return {destroy() { controller.abort(); if (object) URL.revokeObjectURL(object); }};
}

function replayPage(body, meta) {
  const format = meta.replay;
  const timed = ['lab', 'timed', 'edge'].includes(format);
  const moves = ['guided', 'pair'].includes(format);
  const compare = timed || moves || format === 'still';
  const count = meta.frames - Number(moves);
  const unit = moves ? 'move' : 'frame';
  const fixed = format === 'edge';
  const note = {
    guided: 'Compare consecutive positions using squares empty before and after each move. Move 15 crosses a rebuild and is excluded from totals.',
    pair: 'Compare the two e2–e4 positions with the original 38 mm board geometry.',
    still: 'Compare with a clear reference using the original 38 mm board and recorded empty squares. There are no timestamps.',
    drift: 'Track wall features to measure camera displacement, rotation and scale relative to your reference.',
    markers: 'Check marker visibility and average corner displacement in camera pixels.'
  };
  const number = (label, name, value, max, hint = '') => `<label>${label}
    <input type="number" name="${name}" min="1" max="${max}" step="1" value="${value}"
      ${hint ? `placeholder="${hint}"` : 'required'}></label>`;
  body.innerHTML = `<div class="split setup">
    <form class="panel form-stack" id="replay-form">
      <h2>${timed ? 'Analysis tools' : moves || compare ? 'Square changes' :
        format === 'drift' ? 'Wall tracking' : 'Marker movement'}</h2>
      ${timed ? Object.entries(state.options.tools).map(([key, [title, help]]) =>
        `<label class="choice"><input type="checkbox" name="tools" value="${key}" checked>
          <span>${esc(title)}<small>${esc(help)}</small></span></label>`).join('') :
        `<p>${esc(note[format])}</p>`}
      ${compare ? `<div class="pair"><label>Board alignment<select name="alignment">
        ${options({updated: 'Per frame', fixed: 'Fixed'}, fixed ? 'fixed' : 'updated')}</select></label>
        <label>Scoring region<select name="region">
        ${options({whole: 'Whole square', centre: 'Centre', base: 'Base'}, 'whole')}</select></label></div>` : ''}
      ${count > 1 ? `<div class="pair">${number('First ' + unit, 'first', 1, count)}
        ${number('Last ' + unit, 'last', count, count)}</div>` : ''}
      ${moves ? '' : number('Reference frame', 'reference', fixed ? '' : (meta.reference || 0) + 1,
        count, fixed ? 'Original reference near 2 seconds' : '')}
      <p class="help" id="range-info"></p>
      <p class="problem" role="alert" hidden></p>
      <button class="primary" id="start-replay">${icon('motion')}Run reanalysis</button>
    </form>
    <div class="stack">
      <section class="panel archive-facts">
        <h2>${icon('storage')}Storage and results</h2>
        <p>The Pi reads the selected ${moves ? 'positions and the preceding position' : 'frames and reference'} from M1
          in memory. Nothing is copied to the Pi’s SD card.</p>
        <p>Results are saved as a new version on M1. You can switch views while the job runs.</p>
        ${compare ? '<p class="help">Per frame uses all four markers. Fixed keeps the same alignment throughout. Choose it only if the camera and board stayed still.</p>' : ''}
        <p class="help">Complete collection · ${size(meta.bytes)}. Short ranges reduce transfer time.</p>
      </section>
      <section id="job" role="status" hidden><b></b><progress></progress>
        <button type="button" id="stop-replay">${icon('stop')}Stop reanalysis</button></section>
    </div></div>`;
  const form = $('#replay-form', body), f = form.elements, start = $('#start-replay', body);
  const stop = $('#stop-replay', body), problem = $('.problem', form), jobBox = $('#job', body);
  const bounds = () => [Number(f.first?.value || 1), Number(f.last?.value || count)];
  let pending = false, stopping = false, displayedJob;
  form.oninput = () => {
    const [first, last] = bounds();
    const message = first > last ? 'The first ' + unit + ' must come before the last.' : '';
    f.last?.setCustomValidity(message);
    $('#range-info', form).textContent = message || `${last - first + 1} of ${count} ${unit}${count === 1 ? '' : 's'} selected. ` +
      (moves ? 'Move numbers start at 1.' : 'Frame numbers start at 1. Saved scores use indices starting at 0.');
  };
  form.oninput();
  const update = s => {
    const job = s.job;
    const active = job?.kind === 'replay' && job.id === meta.id && job.state !== 'complete';
    const running = active && busy(s);
    const online = s.publisher && !s.disconnected;
    if (running && job.options && displayedJob !== job.token) {
      displayedJob = job.token;
      const selected = job.options;
      if (f.first) {
        f.first.value = selected.first + Number(!moves);
        f.last.value = selected.last + Number(!moves);
      }
      if (f.reference) f.reference.value = selected.reference === null ? '' : selected.reference + 1;
      if (compare) {
        f.alignment.value = selected.alignment;
        f.region.value = selected.region;
      }
      for (const box of $$('[name=tools]', form)) box.checked = selected.tools.includes(box.value);
      form.oninput();
    }
    jobBox.hidden = !active;
    start.disabled = pending || busy(s) || !online;
    start.textContent = running ? 'Reanalysis in progress…' : !online ? 'Waiting for M1' :
      busy(s) ? 'Another job is running' : pending ? 'Starting…' : 'Run reanalysis';
    for (const control of $$('input, select', form)) control.disabled = running || pending;
    if (active) {
      jobBox.classList.toggle('problem', job.state === 'failed');
      $('b', jobBox).textContent = job.message;
      const progress = $('progress', jobBox);
      progress.hidden = !running;
      progress.max = job.total;
      progress.value = job.done;
      stop.hidden = !running || !!job.saving;
      stop.disabled = stopping;
      if (!running) stopping = false;
    }
  };
  form.onsubmit = async event => {
    event.preventDefault();
    if (pending || busy(state.live)) return;
    errorBox(problem, '');
    const [first, last] = bounds();
    const data = new FormData(form);
    const settings = {first: first - Number(!moves), last: last - Number(!moves), fingerprint: meta.fingerprint};
    if (timed) {
      settings.tools = data.getAll('tools');
      if (!settings.tools.length) return errorBox(problem, 'Choose at least one tool.');
    }
    if (f.reference?.value) settings.reference = Number(f.reference.value) - 1;
    if (compare) Object.assign(settings, {alignment: f.alignment.value, region: f.region.value});
    pending = true;
    stopping = false;
    update(state.live);
    try {
      await api('archive/' + meta.id + '/analyze', settings);
      if (jobBox.isConnected) {
        update(state.live);
        jobBox.scrollIntoView({block: 'nearest'});
      }
    } catch (e) { errorBox(problem, e); }
    finally { pending = false; update(state.live); }
  };
  stop.onclick = async () => {
    stopping = stop.disabled = true;
    try { await api('archive/' + meta.id + '/stop', {token: state.live.job.token}); }
    catch (e) { stopping = false; errorBox(problem, e); }
  };
  return {update};
}

export function archivePage(main, meta, tab, id, reload) {
  const reading = tab === 'file' || tab === 'run';
  const replay = tab === 'replay' && meta.replay;
  const home = !reading && !replay;
  const study = meta.group === 'reports';
  const back = home ? (study ? '#reports' : '#experiments') : base(meta);
  main.innerHTML = `<a href="${back}" class="back">${icon('back')}${home ? (study ? 'Reports' : 'Experiments') : 'All results'}</a>
    <div class="row heading archive-title"><h1>${esc(meta.name)}</h1><div class="actions">
      ${home ? manageButton(meta) : ''}
      ${meta.replay && !replay && meta.online ?
        `<a class="button primary" href="${base(meta)}/replay">${icon('repeat')}Reanalyze</a>` : ''}</div></div>
    <div id="archive-body"></div>`;
  bindManage(main, meta, reload);
  const body = $('#archive-body');
  if (!meta.online) {
    body.innerHTML = `<div class="split"><section class="panel no-files"><h2>M1 is offline</h2>
      <p>The Pi saved this catalog entry. Reconnect M1 to load results or start a reanalysis.</p>
      <button id="retry">${icon('repeat')}Retry connection</button></section>${facts(meta)}</div>`;
    $('#retry').onclick = reload;
    let connected = state.live.publisher;
    return {update(s) {
      if (!connected && s.publisher) reload();
      connected = s.publisher;
    }};
  }
  if (reading) {
    const selected = meta.reports.find(f => tab === 'file' ? f.id === id :
      f.version === id && f.name === 'report.md');
    return reader(body, meta, selected);
  }
  if (replay) return replayPage(body, meta);
  body.innerHTML = `<div class="split archive-overview">
    <div class="stack">${resultList(meta)}</div>${facts(meta)}</div>`;
  return {};
}
