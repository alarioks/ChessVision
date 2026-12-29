import {esc} from './ui.js';
import {tabs} from './workspace.js';

export function datasetsPage(main) {
  main.innerHTML = tabs('Datasets', [['datasets','Sources'],['datasets/labels','Labels & splits'],['datasets/releases','Releases']], 'datasets') +
    '<div class="split"><section class="panel stack"><h2>Source collections</h2>' +
    '<label>Source type<select id="ds-kind"><option value="synthetic">Import synthetic</option><option value="physical">From guided recordings</option></select></label>' +
    '<label>M1 collection<select id="ds-source"></select></label><p id="ds-hint" class="help"></p>' +
    '<button id="ds-inspect">Inspect source</button><p role="status" id="ds-message"></p><h3>Registered on M1</h3><ul id="ds-registered"></ul></section>' +
    '<section class="panel stack" id="ds-preview"><h2>Label preview</h2><p>Select a collection to check its images and labels before registration.</p></section></div>';
  const el = id => main.querySelector('#ds-'+id);
  const kind=el('kind'), source=el('source'), preview=el('preview'), message=el('message');
  let options, alive=true, loading=false;
  async function request(action, params={}) {
    const res=await fetch('/dataset-sources',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({action,kind:kind.value,key:source.value,...params})});
    const data=await res.json();
    if (!res.ok || data.error) throw Error(data.error || 'Dataset request failed');
    return data;
  }
  function controls() {
    kind.disabled=source.disabled=loading || !options;
    el('inspect').disabled=loading || !source.value;
    for (const b of preview.querySelectorAll('button, select')) b.disabled=loading;
  }
  async function work(fn) {
    if (loading) return;
    loading=true; controls(); message.textContent='Checking M1…';
    try { await fn(); } catch(e) { if(alive) message.textContent=e.message; }
    finally { loading=false; if(alive) controls(); }
  }
  function choices() {
    source.innerHTML=options[kind.value].map(id=>'<option>'+esc(id)+'</option>').join('');
    preview.innerHTML='<h2>Label preview</h2><p>Inspect the selected collection.</p>';
    el('hint').textContent=kind.value==='synthetic'?'Choose a package staged in .storage/dataset-inbox on M1.':'References the photos already archived on M1.';
    controls();
  }
  function registered() {
    const list=el('registered');
    list.innerHTML=options.registered.map(id=>'<li><button>'+esc(id)+'</button></li>').join('') || '<li>No registered sources yet.</li>';
    list.querySelectorAll('button').forEach(b=>b.onclick=()=>browse(b.textContent,0));
  }
  function browse(key,index) {
    return work(async()=>{
      const d=await request('registered',{key,index}); if(!alive) return;
      message.textContent='Registered on M1 · '+d.samples+' samples';
      preview.innerHTML='<h2>'+esc(d.metadata.name)+'</h2><p>'+esc(d.sample.id)+' · '+esc(d.sample.split)+'</p><img class="dataset-board" alt="Registered board preview"><code>'+esc(d.sample.placement)+'</code><label>Sample <select></select></label>';
      preview.querySelector('img').src='data:image/jpeg;base64,'+d.preview;
      const select=preview.querySelector('select');
      for(let i=0;i<d.samples;i++) select.add(new Option(String(i+1),String(i)));
      select.selectedIndex=index; select.onchange=()=>browse(key,select.selectedIndex);
    });
  }
  function inspect(index=0) {
    return work(async()=>{
      const d=await request('inspect',{index}); if(!alive) return;
      message.textContent=d.samples+' usable samples · '+d.rejected_count+' rejected';
      const row=d.sample;
      preview.innerHTML='<h2>'+esc(d.metadata.name)+'</h2><p>'+esc(d.metadata.origin)+' · '+esc(d.metadata.version)+' · '+esc(d.metadata.license)+'</p>' +
        '<img class="dataset-board" alt="Selected board and available square labels"><p>'+esc(row.id)+' · '+esc(row.split)+'</p><code>'+esc(row.placement)+'</code>' +
        '<p>Flat crops '+(row.flat_crop?'available':'unavailable')+' · Projected crops '+(row.projected_crop?'available':'unavailable')+'</p>'+
        '<label>Preview sample <select></select></label><details><summary>Class counts and rejected samples</summary><pre></pre></details><button class="primary">Register and verify on M1</button>';
      preview.querySelector('img').src='data:image/jpeg;base64,'+d.preview;
      const select=preview.querySelector('select');
      for(let i=0;i<d.samples;i++) select.add(new Option(String(i+1),String(i)));
      select.selectedIndex=index; select.onchange=()=>inspect(select.selectedIndex);
      preview.querySelector('pre').textContent=JSON.stringify({classes:d.counts,splits:d.splits,rejected:d.rejected},null,2);
      preview.querySelector('button').onclick=()=>work(async()=>{
        const result=await request('register',{fingerprint:d.fingerprint});
        if(!alive) return;
        if(!options.registered.includes(result.id)) options.registered.push(result.id);
        registered(); message.textContent='DVC restore verified · '+result.samples+' samples';
      });
    });
  }
  kind.onchange=choices;
  source.onchange=()=>{preview.innerHTML='<h2>Label preview</h2><p>Inspect the selected collection.</p>';};
  el('inspect').onclick=()=>inspect();
  work(async()=>{ options=await request('list'); if(!alive)return; choices(); registered(); message.textContent=options.free_gib+' GiB available on M1'; });
  return {destroy(){alive=false;}};
}

export function releasesPage(main) {
  main.innerHTML = tabs('Datasets', [['datasets', 'Sources'], ['datasets/labels', 'Labels & splits'],
    ['datasets/releases', 'Releases']], 'datasets/releases') +
    '<div class="split"><section class="panel stack"><h2>New release</h2>' +
    '<label>Release ID<input id="release-name" value="real-chesscog-v2"></label>' +
    '<label>Parent release<select id="release-parent"></select></label>' +
    '<label class="choice"><input id="release-real" type="checkbox" checked>Include physical pilot</label>' +
    '<label>Position corrections for a child release, JSON sample ID to corrected FEN<textarea id="release-corrections" rows="3" placeholder="{}"></textarea></label>' +
    '<fieldset><legend>Registered synthetic sources</legend><div id="release-sources"></div></fieldset>' +
    '<button id="release-check">Check split and labels</button><p id="release-status" role="status"></p>' +
    '<h3>Existing releases</h3><ul id="release-existing"></ul>' +
    '<a href="#compare">View linked experiments, runs and reports</a></section>' +
    '<section class="panel stack"><h2>Draft checks</h2><div id="release-draft">' +
    'Choose sources and run the checks before freezing.</div></section></div>';
  const el = id => main.querySelector('#release-' + id);
  let draft, busy = false, alive = true;
  async function send(action, data = {}) {
    const response = await fetch('/dataset-sources', {method: 'POST',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify({action, ...data})});
    const result = await response.json();
    if (!response.ok || result.error) throw Error(result.error || 'M1 request failed');
    return result;
  }
  const selected = () => Array.from(el('sources').querySelectorAll('input:checked'), x => x.value);
  function status(message) { if (alive) el('status').textContent = message; }
  async function run(fn) {
    if (busy) return;
    busy = true;
    el('check').disabled = true;
    try { await fn(); } catch (e) { status(e.message); }
    finally { busy = false; if (alive) el('check').disabled = false; }
  }
  run(async () => {
    const catalog = await send('release-list');
    if (!alive) return;
    el('sources').innerHTML = catalog.synthetic.map(id =>
      '<label class="choice"><input type="checkbox" value="' + esc(id) + '">' + esc(id) + '</label>').join('') ||
      '<p>No synthetic source registered yet.</p>';
    el('existing').innerHTML = catalog.releases.map(id => '<li><a href="#compare/release:' +
      encodeURIComponent(id) + '">' + esc(id) + '</a></li>').join('');
    el('parent').innerHTML = '<option value="">None</option>' + catalog.releases.map(id =>
      '<option value="' + esc(id) + '">' + esc(id) + '</option>').join('');
    const reset = () => { draft = null; el('draft').textContent = 'Run checks for this selection.'; };
    el('sources').onchange = reset;
    el('parent').onchange = reset;
    el('real').onchange = reset;
    el('corrections').oninput = reset;
    status('Select sources or create a real-only release.');
  });
  el('check').onclick = () => run(async () => {
    status('Checking source versions, labels and splits on M1…');
    const sources = selected();
    const parent = el('parent').value || null;
    const include_real = el('real').checked;
    const corrections = JSON.parse(el('corrections').value || '{}');
    const result = await send('release-draft', {synthetic: sources, parent, include_real, corrections});
    if (!alive) return;
    draft = result;
    const box = el('draft');
    box.innerHTML = '<p>' + Object.entries(result.samples).map(([k,v]) => esc(k) + ' ' + v).join(' · ') +
      '</p><p>' + result.sources.length + ' versioned sources · ' + result.missing_labels +
      ' missing labels · ' + result.duplicate_images + ' repeated image hashes</p>' +
      '<p>Release metadata estimate ' + Math.ceil(result.storage_bytes / 1024) + ' KiB</p>' +
      '<p>' + result.pilot_gaps.map(esc).join(' · ') +
      '</p><p>' + (result.changes ? 'Parent changes · added ' + result.changes.added.length +
        ' · removed ' + result.changes.removed.length + ' · revised ' + result.changes.revised.length +
        ' · corrected labels ' + result.changes.corrected_labels.length :
        'First release') +
      '</p><details><summary>Source and class counts, pinned sources</summary><pre></pre></details>' +
      '<details><summary>Split membership IDs</summary><pre class="release-membership"></pre></details>' +
      '<button class="primary" id="release-freeze">Freeze in M1 DVC</button>';
    box.querySelector('pre').textContent = JSON.stringify({source_counts: result.source_counts,
      classes: result.classes, sources: result.sources}, null, 2);
    box.querySelector('.release-membership').textContent = JSON.stringify(result.split_membership, null, 2);
    el('freeze').onclick = () => run(async () => {
      const name = el('name').value.trim();
      if (!confirm('Freeze release ' + name + ' with these source versions and splits?')) return;
      status('Publishing and verifying DVC restore…');
      const frozen = await send('release-freeze',
        {name, synthetic: sources, fingerprint: draft.manifest_hash, parent, include_real, corrections});
      if (!alive) return;
      el('existing').insertAdjacentHTML('beforeend', '<li>' + esc(frozen.id) + '</li>');
      el('freeze').disabled = true;
      status('Verified M1 release ' + frozen.id);
    });
    status('Checks passed. Review the draft, then freeze.');
  });
  return {destroy() { alive = false; }};
}
