import {$, $$, api, busy, date, errorBox, esc, fmt, icon, options, state} from './ui.js';
import {player, playerMarkup} from './player.js';

const METRICS = {
  motion: 'Motion', candidates: 'Changed squares', fit_error: 'Lighting error',
  edge_score: 'Edge activity', peak: 'Peak difference',
};
const value = (row, field) => field === 'candidates' ? row.candidates?.length : row[field];
const ratio = pair => pair?.[1] ? pair[0] + ' / ' + pair[1] : '—';
const row = (name, value) => `<div><dt>${esc(name)}</dt><dd>${esc(value)}</dd></div>`;

function graph(result, video) {
  const {rows} = result;
  const choices = Object.fromEntries(Object.entries(METRICS)
    .filter(([key]) => rows.some(r => Number.isFinite(value(r, key)))));
  const target = $('#graph');
  target.hidden = false;
  if (!Object.keys(choices).length) {
    target.innerHTML = '<p>No measurable readings. Check the markers or try fixed alignment.</p>';
    return {move() {}};
  }
  target.innerHTML = `<div class="row"><h2>Over time</h2><select aria-label="Plot series">
    ${options(choices)}</select></div>
    <svg class="plot" role="img" viewBox="0 0 700 174"></svg><small>Time (s) · Select a point to inspect the frame.</small>`;
  const select = $('select', target), svg = $('.plot', target);
  const duration = rows.at(-1).seconds || 1;
  const x = t => 48 + 628 * t / duration;
  function move(i) {
    const line = $('#cursor', svg);
    if (line) line.setAttribute('transform', 'translate(' + x(rows[i].seconds) + ' 0)');
  }
  function draw() {
    const metric = select.value;
    $('h2', target).textContent = METRICS[metric] + ' over time';
    const points = rows.map(r => value(r, metric));
    const max = Math.max(...points.filter(Number.isFinite), 0.1);
    const y = v => 142 - v / max * 126;
    let grid = '', stroke = '', fill = '', start, end, open = false;
    for (let i = 0; i <= 4; i++) {
      const val = max * i / 4;
      grid += `<path d="M48 ${y(val)}h628"/><text x="40" y="${y(val)+5}" text-anchor="end">${Number(val.toFixed(2))}</text>`;
    }
    for (let i = 0; i <= 6; i++) {
      const t = duration * i / 6;
      grid += `<path d="M${x(t)} 16V142"/><text x="${x(t)}" y="166" text-anchor="middle">${Number(t.toFixed(1))}</text>`;
    }
    points.forEach((v, i) => {
      if (!Number.isFinite(v)) return;
      end = x(rows[i].seconds);
      if (!open) { start = end; fill += `M${start} 142`; }
      stroke += (open ? 'L' : 'M') + end + ' ' + y(v);
      fill += `L${end} ${y(v)}`;
      open = Number.isFinite(points[i+1]);
      if (!open) fill += `L${end} 142Z`;
    });
    svg.innerHTML = `<g class="lines">${grid}</g><path d="${fill}" fill="#c8ece3" opacity=".6"/>
      <path d="${stroke}" stroke="#007165" stroke-width="2.4" fill="none"/>
      <g id="cursor"><path d="M0 10V143" stroke="#00665a" stroke-width="2"/><circle cy="11" r="4" fill="#00665a"/></g>`;
    svg.setAttribute('aria-label', METRICS[metric] + ' by elapsed time in seconds');
    move(video.index);
  }
  svg.onclick = event => {
    const box = svg.getBoundingClientRect();
    const t = ((event.clientX - box.left) * 700 / box.width - 48) * duration / 628;
    let best = 0;
    rows.forEach((r, i) => {
      if (Math.abs(r.seconds - t) < Math.abs(rows[best].seconds - t)) best = i;
    });
    video.jump(best);
  };
  select.onchange = draw;
  draw();
  return {move};
}

function squareMap(scores, candidates) {
  const cells = scores.map(([name, score], i) => {
    const file = i % 8, rank = 7 - Math.floor(i / 8);
    const flagged = candidates.includes(name);
    const colour = flagged ? '#ffd5b0' : (file + rank) % 2 ? '#e2ebed' : '#f2f6f7';
    return `<g transform="translate(${file * 50} ${rank * 50})">
      <title>${name} · ${fmt(score, 4)}${flagged ? ' · flagged' : ''}</title>
      <rect width="49" height="49" rx="3" fill="${colour}"/>
      <text x="25" y="18" font-weight="640">${name}</text>
      <text x="25" y="37">${fmt(score, score >= 100 ? 0 : 1)}</text>
    </g>`;
  }).join('');
  return `<svg class="score-map" viewBox="0 0 400 400" role="img"
      aria-label="Square change scores with a1 at the bottom left">${cells}</svg>
    <small>Orange marks candidates. Higher scores mean a larger difference from the reference.</small>`;
}

function frameInfo(r) {
  const motion = r.still == null ? 'No comparison' : r.still ? 'Still' : r.motion >= 3 ? 'Moving' : 'Settling';
  const marks = r.markers + ' of 4' + (!r.aligned ? ' · skipped' : '');
  const scores = r.scores?.map((n, i) => ['abcdefgh'[i % 8] + (1 + Math.floor(i / 8)), n]);
  return `<dl>
    ${'motion' in r ? row('Motion', motion + (r.motion == null ? '' : ' · ' + fmt(r.motion))) : ''}
    ${r.candidates ? row('Changed squares', r.candidates.join(', ') || 'None') +
      row('Lighting', (r.lighting_ok ? 'Fit passed' : 'Uncertain') + ' · ' + fmt(r.fit_error)) : ''}
    ${row('Markers', marks)}
    ${'edge_score' in r ? row('Edge activity', (r.edge_warning ? 'High' : 'Low') + ' · ' + fmt(r.edge_score)) : ''}
    ${'peak' in r ? row('Pilot', (r.pilot_clear == null ? 'Unavailable' : r.pilot_clear ? 'Passed' : 'Blocked') + ' · ' + fmt(r.peak)) : ''}
    ${r.label ? row('Review', state.options.labels[r.label]) : ''}
    </dl>
    ${r.lighting_ok === false ? '<p class="warn">Treat candidates as uncertain for this frame.</p>' : ''}
    ${scores ? `<details class="scores"><summary>All 64 square scores</summary>
      ${squareMap(scores, r.candidates)}<dl>${scores.sort((a,b) => b[1]-a[1])
      .slice(0, 6).map(([s,n]) => row(s, fmt(n, 3))).join('')}</dl></details>` : ''}`;
}

function totals(summary) {
  const windows = summary.windows.map(w => {
    const details = [['still','Still'], ['coverage','Affected squares flagged'], ['complete','All affected squares flagged'],
      ['false_candidates','Frames with false candidates'], ['edge_clear','Edge check clear'], ['pilot_clear','Pilot clear']];
    const rates = details.filter(([k]) => w[k]?.[1]).map(([k, title]) => row(title, ratio(w[k]))).join('');
    const recovery = ['edge_clear', 'pilot_clear'].map(k => {
      if (!(k + '_delay' in w)) return '';
      const delay = w[k + '_delay'];
      return row((k === 'edge_clear' ? 'Edge' : 'Pilot') + ' recovery', delay == null ? 'Not observed' : delay + ' s');
    }).join('');
    return `<details><summary>${esc(w.start)}–${esc(w.end)} s · ${esc(state.options.labels[w.label])}</summary>
      <p>${w.frames} frames ${w.squares ? '· ' + esc(w.squares) : ''}</p>
      <dl>${rates + recovery}</dl></details>`;
  }).join('');
  const visibility = Object.entries(summary.visibility || {}).map(([kind, counts]) => {
    const name = kind === 'edge_clear' ? 'Edge check' : 'Readability pilot';
    return `<h3>${name}</h3><dl>
      ${row('False clears on obstructed frames', ratio(counts.false_clear))}
      ${row('Missed readable frames', ratio(counts.missed_readable))}
    </dl>`;
  }).join('');
  return `<h2>Recording results</h2><dl>
    ${row('Frames reviewed', summary.reviewed + ' / ' + summary.frames)}
    ${row('Missing markers', summary.missing_markers)}${row('Alignment skipped', summary.skipped)}
    ${summary.still[1] ? row('Still frames', ratio(summary.still)) : ''}
    ${summary.lighting[1] ? row('Lighting passed', ratio(summary.lighting)) +
      row('With candidates among usable frames', ratio([summary.changed_frames, summary.lighting[0]])) : ''}
    ${summary.edge[1] ? row('Edge warnings', ratio(summary.edge)) : ''}
    ${summary.pilot[1] ? row('Pilot passed', ratio(summary.pilot)) : ''}
    </dl>${visibility}${windows || '<p>Label intervals in Review, then run analysis again to measure coverage and recovery.</p>'}
    <p class="help">Rates exclude missing readings. Coverage uses frames with a usable lighting fit.
      A clear check during a labeled obstruction is a false clear.</p>`;
}

export function analysisPage(body, meta) {
  const path = 'experiments/' + meta.id + '/';
  body.innerHTML = `<div class="split review analysis-view">
    <div class="stack">
      ${playerMarkup(meta)}
      <section id="graph" class="panel" hidden></section>
      <section id="summary" class="panel" hidden></section>
    </div>
    <div class="stack">
      <form id="analysis" class="panel form-stack">
        <h2>Analysis tools</h2>
        ${Object.entries(state.options.tools).map(([key,[title,help]]) =>
          `<label class="choice"><input type="checkbox" name="tools" value="${key}" checked>
            <span>${esc(title)}<small>${esc(help)}</small></span></label>`).join('')}
        <details><summary>Analysis settings</summary>
          <div class="form-stack">
            <label>Board alignment<select name="alignment">
              <option value="updated">Update from all four markers</option>
              <option value="fixed">Fixed at capture lock</option></select>
              <small>Fixed alignment keeps scoring with hidden markers. Use it only if the board stayed in place. The pilot always uses the lock.</small></label>
            <label>Scoring region<select name="region"><option value="whole">Whole square</option>
              <option value="centre">Centre</option><option value="base">Piece base</option></select></label>
            <label>Reference frame<input name="reference" type="number" value="1" min="1" max="${meta.frames}" required></label>
            <button type="button" id="use-frame">Use current frame</button>
            <small>Use a clear frame before the action. Keep the lighting controls empty.</small>
          </div>
        </details>
        ${meta.stale ? '<p class="caution">Run analysis again to include your updated review.</p>' : ''}
        ${!meta.local ? `<a href="#experiment/${meta.id}/publish">Restore to Pi to run analysis</a>` : ''}
        <p class="problem" role="alert" hidden></p>
        <button type="submit" class="primary wide" id="run">${icon('motion')}Run analysis</button>
      </form>
      ${meta.latest ? `<section class="panel form-stack" id="frame-results">
        <div class="row"><h2>Frame results</h2>
        <select id="runs" aria-label="Analysis run" ${meta.history.length === 1 ? 'hidden' : ''}>${meta.history.map((id,i) =>
          `<option value="${id}">Run ${meta.history.length-i}${i ? '' : ' · Latest'}</option>`).join('')}</select></div>
        <div id="reading"></div><div class="downloads"></div>
        <small id="run-info"></small>
      </section>` : ''}
    </div>
  </div>`;
  const video = player(meta);
  const form = $('#analysis'), fields = form.elements, problem = $('.problem', form);
  let result, plot, sending = false, loadId = 0;
  $('#use-frame').onclick = () => {
    video.pause();
    if (video.visible) fields.reference.value = video.index + 1;
    else errorBox(problem, 'Wait for this image to load before selecting it.');
  };
  function update(s) {
    $('#run').disabled = busy(s) || s.disconnected || !meta.local || sending;
  }
  form.onsubmit = async e => {
    e.preventDefault();
    const chosen = new FormData(form);
    if (!chosen.getAll('tools').length) return errorBox(problem, 'Choose at least one analysis tool.');
    video.pause();
    const body = {tools: chosen.getAll('tools'), alignment: chosen.get('alignment'),
      region: chosen.get('region'), reference: Number(chosen.get('reference')) - 1};
    if (sending) return;
    sending = true;
    update(state.live);
    errorBox(problem, '');
    try { await api(path + 'analyze', body); }
    catch (e) { errorBox(problem, e); }
    finally { sending = false; }
  };
  function draw(i) {
    if (!result) return;
    plot.move(i);
    const reading = $('#reading'), expanded = $('.scores', reading)?.open;
    reading.innerHTML = frameInfo(result.rows[i]);
    if (expanded && $('.scores', reading)) $('.scores', reading).open = true;
  }
  async function load() {
    const request = ++loadId;
    const version = $('#runs').value;
    const source = path + version + '/';
    video.pause();
    result = null;
    $('#reading').textContent = 'Loading results…';
    $('#run-info').textContent = '';
    $('.downloads').textContent = '';
    $('#summary').hidden = $('#graph').hidden = true;
    errorBox(problem, '');
    try {
      const data = await api(source + 'analysis.json');
      if (request !== loadId || !body.isConnected) return;
      result = data;
      const config = data.options;
      for (const checkbox of $$('[name="tools"]', form)) checkbox.checked = config.tools.includes(checkbox.value);
      fields.region.value = config.region;
      fields.alignment.value = config.alignment;
      fields.reference.value = config.reference + 1;
      $('#run-info').textContent = date(data.analyzed_at) + ' · ' + config.alignment +
        ' alignment · ' + config.region + ' · reference ' + (config.reference + 1);
      $('#summary').hidden = false;
      $('#summary').innerHTML = totals(data.summary);
      $('.downloads').innerHTML = `<a href="/${source}scores.csv" download>${icon('download')}Download CSV</a>
        ${data.exports?.includes('plot.svg') ? `<a href="/${source}plot.svg" download>${icon('download')}Plot</a>` : ''}
        <a href="/${source}report.md" download>${icon('download')}Report</a>
        <a href="/${source}analysis.json" download="${meta.id}-${version}.json">${icon('download')}JSON</a>`;
      plot = graph(data, video);
      draw(video.index);
    } catch (e) {
      if (body.isConnected && request === loadId) {
        $('#reading').textContent = 'Results unavailable. Reopen this experiment to retry.';
        errorBox(problem, e);
      }
    }
  }
  if (meta.latest) {
    $('#runs').onchange = load;
    video.onFrame(draw);
    load();
  }
  return {update, destroy: video.destroy};
}
