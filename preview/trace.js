import {esc} from './ui.js';
import {tabs} from './workspace.js';


export function tracePage(main, section, selectedId) {
  const chosen = section === 'reports' ? 'reports/create' : section;
  main.innerHTML = tabs('Research lineage', [['compare', 'Experiments & runs'],
    ['reports/create', 'Generate report'], ['models', 'Models & deployment']], chosen) +
    '<div class="split"><section class="panel stack"><h2>Research catalog on M1</h2>' +
    '<p class="help">Every record has its own ID. Links connect releases, experiments, runs, evaluations, reports and later model versions.</p>' +
    '<button id="trace-refresh">Refresh catalog</button><p id="trace-status" role="status"></p>' +
    '<div id="trace-list"></div><a href="#archive/report-change">Open existing Step 5 report</a></section>' +
    '<section class="panel stack"><div id="trace-detail"></div></section></div>';
  const el = id => main.querySelector('#trace-' + id);
  let alive = true, records = [];
  async function request(action, extra={}) {
    const response = await fetch('/research-trace', {method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action,...extra}), signal:AbortSignal.timeout(35000)});
    const value = await response.json();
    if (!response.ok || value.error) throw Error(value.error || 'M1 research catalog unavailable');
    return value;
  }
  function link(id) {
    const url = id.startsWith('release:') ? '#datasets/releases' :
      id.startsWith('game-') ? '#collect/' + encodeURIComponent(id) :
      id.startsWith('lab-') || id.startsWith('arc-') ? '#archive/' + encodeURIComponent(id) :
      '#compare/' + encodeURIComponent(id);
    return '<a href="' + url + '">' + esc(id) + '</a>';
  }
  function list() {
    const filtered = selectedId?.startsWith('release:') ? records.filter(r => r.links.includes(selectedId)) :
      section === 'models' ? records.filter(r => ['model','deployment'].includes(r.kind)) : records;
    el('list').innerHTML = filtered.map(r => '<p><a href="#compare/' + esc(r.id) + '"><strong>' +
      esc(r.id) + '</strong></a> · ' + esc(r.kind) + ' · ' + esc(r.status) +
      (r.missing_links.length ? ' · missing links ' + r.missing_links.length : '') + '</p>').join('') ||
      '<p>No records in this section yet.</p>';
  }
  function showForm() {
    if (section === 'reports') {
      const evaluations = records.filter(r => r.kind === 'evaluation');
      el('detail').innerHTML = '<h2>Generate a versioned report</h2>' +
        '<p class="help">Choose saved evaluations. A new report keeps its own ID, output hash and your conclusion.</p>' +
        '<fieldset><legend>Evaluations</legend>' + evaluations.map(r => '<label class="choice"><input type="checkbox" value="' +
          esc(r.id) + '">' + esc(r.id) + '</label>').join('') + '</fieldset>' +
        '<label>Conclusion<textarea id="trace-conclusion" rows="5"></textarea></label>' +
        '<button id="trace-create">Generate report</button><p id="trace-error" role="alert"></p>';
      el('create').onclick = async () => {
        try {
          const evaluations = Array.from(el('detail').querySelectorAll('input:checked'), x => x.value);
          const created = await request('report', {evaluations, conclusion:el('conclusion').value});
          location.hash = '#compare/' + created.record.id;
        } catch (error) {el('error').textContent=error.message;}
      };
    } else if (section === 'models') {
      el('detail').innerHTML = '<h2>Model lineage</h2><p class="help">Model and deployment records will link to runs and evaluations when training begins in Step 8. Existing records appear on the left.</p>';
    } else {
      el('detail').innerHTML = '<h2>New research question</h2><p class="help">Describe one comparison before creating runs.</p>' +
        [['hypothesis','Hypothesis'],['baseline','Baseline'],['changed_variable','Changed variable'],
          ['budget','Budget'],['selection_metric','Selection metric']].map(([id,label]) =>
          '<label>' + label + '<input id="trace-' + id + '"></label>').join('') +
        '<label>Existing recording IDs (optional, comma separated)<input id="trace-recordings"></label>' +
        '<button id="trace-create">Create experiment ID</button><p id="trace-error" role="alert"></p>';
      el('create').onclick = async () => {
        try {
          const fields = Object.fromEntries(['hypothesis','baseline','changed_variable','budget','selection_metric'].map(
            key => [key, el(key).value]));
          fields.recording_ids = el('recordings').value.split(',').map(x => x.trim()).filter(Boolean);
          const created = await request('experiment', fields);
          location.hash = '#compare/' + created.id;
        } catch(error) {el('error').textContent=error.message;}
      };
    }
  }
  async function detail(id) {
    const value = await request('detail', {id});
    if (!alive) return;
    const record = value.record, plan = value.reproduction;
    el('detail').innerHTML = '<h2>' + esc(record.id) + '</h2><p>' + esc(record.kind) + ' · ' +
      esc(record.status) + ' · ' + esc(record.created_at) + '</p>' +
      '<p>Source links: ' + (record.links.map(link).join(' · ') || 'None') + '</p>' +
      '<p>Used by: ' + (records.find(r => r.id === record.id)?.backlinks.map(link).join(' · ') || 'None') + '</p>' +
      (records.find(r => r.id === record.id)?.missing_links.length ? '<p class="problem">Missing links: ' +
        records.find(r => r.id === record.id).missing_links.map(esc).join(', ') + '</p>' : '') +
      '<details><summary>Saved settings and hashes</summary><pre id="trace-fields"></pre></details>' +
      '<h3>Reproduce</h3><p>' + esc(plan.mode) + '</p><pre id="trace-plan"></pre>' +
      (record.kind === 'report' ? '<button id="trace-rerun">Regenerate as a new report</button><pre id="trace-report"></pre>' :
       record.kind === 'evaluation' ? '<button id="trace-rerun">Recompute metrics as a new evaluation</button>' : '') +
      '<p id="trace-error" role="alert"></p>';
    el('fields').textContent = JSON.stringify(record.fields, null, 2);
    el('plan').textContent = JSON.stringify(plan, null, 2);
    if (el('rerun')) el('rerun').onclick = async () => {
      try {
        if (plan.missing.length) throw Error('Resolve the listed inputs first.');
        const created = await request(record.kind === 'report' ? 'rerun-report' : 'rerun-evaluation', {id});
        location.hash = '#compare/' + (created.record?.id || created.id);
      } catch(error) {el('error').textContent=error.message;}
    };
    if (record.kind === 'report') {
      try {
        const result = await request('report-content', {id});
        if (alive && el('report')) el('report').textContent = result.markdown;
      } catch(error) {if (alive) el('error').textContent=error.message;}
    }
  }
  async function refresh() {
    try {
      const response = await request('catalog');
      if (!alive) return;
      records = response.records;
      el('status').textContent = 'M1 connected · ' + records.length + ' traceable records';
      list();
      if (selectedId?.startsWith('release:')) {
        el('detail').innerHTML = '<h2>' + esc(selectedId.slice(8)) + '</h2>' +
          '<p>Linked records are listed on the left.</p><a href="#datasets/releases">Back to dataset releases</a>';
      } else if (selectedId) await detail(selectedId);
      else showForm();
    } catch(error) {if (alive) el('status').textContent = 'M1 catalog unavailable · ' + error.message;}
  }
  el('refresh').onclick=refresh;
  refresh();
  return {destroy(){alive=false;}};
}
