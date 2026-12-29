import {esc} from './ui.js';
import {tabs} from './workspace.js';

export function researchPage(main) {
  main.innerHTML = tabs('Training', [['training','Runs'],['training/searches','Searches'],
    ['training/tools','Guild & TensorBoard']], 'training') +
    '<div class="split"><section class="panel stack"><h2>M1 research service</h2>' +
    '<div id="research-health" role="status">Checking M1…</div>' +
    '<button id="research-refresh">Refresh</button><h3>Infrastructure check</h3>' +
    '<p class="help">Runs a small Guild job to check the isolated research environment.</p>' +
    '<label>Seed<input id="research-seed" type="number" min="0" max="100" value="3"></label>' +
    '<label>Scale<input id="research-scale" type="number" min="0" max="100" value="4"></label>' +
    '<button id="research-start">Run Guild check</button><p id="research-error" role="alert"></p>' +
    '<a href="#compare">Open linked research records</a>' +
    '</section><section class="panel stack"><h2>Research jobs</h2><div id="research-jobs"></div>' +
    '<p class="help">Training recipes and TensorBoard charts arrive in Step 8.4.</p></section></div>';
  const el = id => main.querySelector('#research-' + id);
  let alive = true;
  let connected = false;
  async function request(action, extra = {}) {
    const res = await fetch('/research', {method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action,...extra}),signal:AbortSignal.timeout(35000)});
    const value = await res.json();
    if (!res.ok || value.error) throw Error(value.error || 'M1 unavailable');
    return value;
  }
  async function refresh() {
    try {
      const [health,list] = await Promise.all([request('health'),request('list')]);
      if (!alive) return;
      connected = true;
      el('start').disabled = false;
      localStorage.setItem('cv-research-health',JSON.stringify(health));
      localStorage.setItem('cv-research-jobs',JSON.stringify(list.jobs));
      const pending = localStorage.getItem('cv-research-pending');
      if (pending && list.jobs.some(j => j.id === pending)) localStorage.removeItem('cv-research-pending');
      el('health').innerHTML = 'Connected · ' + health.disk_gib + ' GiB free' +
        '<br>' + esc(health.guild) + ' · TensorBoard ' + esc(health.tensorboard) +
        '<br>Research ' + esc(health.research_python) + ' · Project ' + esc(health.project_python);
      el('jobs').innerHTML = list.jobs.map(j => '<p><strong>' + esc(j.id) + '</strong> · ' +
        esc(j.operation) + ' · seed ' + j.seed + ' · scale ' + j.scale +
        ' · ' + esc(j.state) + (j.metric == null ? '' : ' · metric ' + j.metric) + '</p>').join('') ||
        '<p>No research jobs yet.</p>';
      if (pending && localStorage.getItem('cv-research-pending'))
        el('jobs').insertAdjacentHTML('afterbegin','<p>Request ' + esc(pending) + ' is awaiting reconciliation.</p>');
    } catch (e) {
      if (!alive) return;
      connected = false;
      el('start').disabled = true;
      const cached=localStorage.getItem('cv-research-health');
      el('health').textContent = 'M1 disconnected · cached health is stale' +
        (cached ? ' · last known Guild ' + JSON.parse(cached).guild : '');
      const jobs=JSON.parse(localStorage.getItem('cv-research-jobs') || '[]');
      el('jobs').innerHTML = '<p>Cached job list is stale.</p>' + jobs.map(j =>
        '<p>' + esc(j.id) + ' · ' + esc(j.state) + '</p>').join('');
      el('error').textContent=e.message;
    }
  }
  el('refresh').onclick=refresh;
  el('start').onclick=async()=>{
    if (!connected) return;
    el('start').disabled=true;
    const id='research-' + Array.from(crypto.getRandomValues(new Uint8Array(8)), n => n.toString(16).padStart(2,'0')).join('');
    localStorage.setItem('cv-research-pending',id);
    try {
      await request('start',{id,operation:'smoke',seed:Number(el('seed').value),
        scale:Number(el('scale').value)});
      el('error').textContent='';
      await refresh();
    } catch(e) {el('error').textContent=e.message;}
    finally {if(alive)el('start').disabled=!connected;}
  };
  refresh();
  const heartbeat = setInterval(refresh, 15000);
  return {destroy(){alive=false;clearInterval(heartbeat);}};
}
