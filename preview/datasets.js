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
