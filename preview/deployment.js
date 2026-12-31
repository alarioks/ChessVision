import {$, api, esc, notify} from './ui.js';

const roles = {
  occupancy: 'Occupancy · empty or occupied',
  piece: 'Piece identity · 12 coloured pieces',
  visibility: 'Visibility · obstructed or readable',
  all13: 'All 13 classes · empty and 12 coloured pieces'
};

export function deploymentPage(main) {
  main.innerHTML = `<div class="heading"><small>PI MODELS</small><h1>Deployment</h1>
    <p class="help">Choose your exported ONNX files and the settings used to train them.</p></div>
    <div class="deploy-grid"><section class="panel deploy-section">
      <h2>Selected models</h2><div id="deploy-active"></div>
      <p class="help">Automatic recognition needs a visibility model and either an all-13 model or both occupancy and piece models.</p>
      <p class="help">Automatic recognition is experimental. Validate your models and thresholds before relying on a recorded game.</p>
    </section>
    <section class="panel deploy-section">
      <h2>Add a model version</h2>
      <p class="help">Select an ONNX file from M1 or upload one from this computer. The model is checked and saved on the Pi. Keras files need to be exported to ONNX first.</p>
      <form id="deploy-form">
        <label>Model type<select name="role">${Object.entries(roles).map(([key, label]) => `<option value="${key}">${label}</option>`).join('')}</select></label>
        <label>Version name<input name="name" maxlength="80" placeholder="e.g. occupancy-v1" required></label>
        <label>ONNX file on this computer<input name="file" type="file" accept=".onnx"></label>
        <div class="deploy-remote"><label>ONNX file on M1<select name="remote" id="deploy-remote"><option value="">No M1 file selected</option></select></label>
          <button id="deploy-refresh-m1" type="button">Refresh M1 files</button></div>
        <p class="help" id="deploy-remote-note">Searches models/, runs/ and Guild runs on M1. M1 imports are limited to 32 MiB.</p>
        <div class="deploy-options">
          <label>Width<input name="width" type="number" min="32" max="512" value="96" required></label>
          <label>Height<input name="height" type="number" min="32" max="512" value="128" required></label>
          <label>Tensor layout<select name="layout"><option>NHWC</option><option>NCHW</option></select></label>
          <label>Crop<select name="crop"><option value="box3d">3D box</option><option value="flat">Flat square</option></select></label>
          <label>Pixel scaling<select name="normalization">
            <option value="zero_one">0 to 1</option><option value="minus_one_one">−1 to 1</option>
            <option value="imagenet">ImageNet mean/std</option><option value="raw">0 to 255</option></select></label>
          <label>Model output<select name="output"><option value="probabilities">Probabilities</option><option value="logits">Logits</option></select></label>
        </div>
        <details><summary>Output class order</summary>
          <p class="help">Occupancy: empty, occupied. Visibility: obstructed, readable. A single output gives the probability or logit of the second class.</p>
          <p class="help">Piece: white pawn, knight, bishop, rook, queen, king, then the same six black pieces. Two-head models must output type first, colour second. All-13: empty followed by those 12 pieces.</p>
        </details>
        <div class="actions"><button class="primary" id="deploy-submit" type="submit">Upload and select</button>
          <button id="deploy-import" type="button">Import selected M1 file</button></div>
        <p id="deploy-error" class="problem" hidden></p>
      </form>
    </section></div>
    <section class="panel deploy-section deploy-history"><h2>Available versions</h2>
      <p class="help">Select an earlier version to roll back that model type.</p><div id="deploy-versions"></div></section>`;
  const error = $('#deploy-error'), form = $('#deploy-form');
  let alive = true, uploading = false;
  async function refreshRemote() {
    const response = await api('deployment/m1');
    if (!alive) return;
    $('#deploy-remote').innerHTML = '<option value="">No M1 file selected</option>' +
      response.files.map(file => `<option value="${esc(file.path)}">${esc(file.path)}</option>`).join('');
    $('#deploy-remote-note').textContent = response.files.length ?
      response.files.length + ' ONNX files found on M1.' : 'No ONNX files found on M1.';
  }
  $('#deploy-refresh-m1').onclick = () => refreshRemote().catch(e => {
    $('#deploy-remote-note').textContent = e.message;
  });
  $('#deploy-import').onclick = async () => {
    if (uploading) return;
    const values = new FormData(form), path = values.get('remote');
    if (!path || !values.get('name')) { error.hidden = false; error.textContent = 'Choose an M1 file and enter a version name.'; return; }
    const config = Object.fromEntries(['role','name','layout','crop','normalization','output'].map(key => [key, values.get(key)]));
    config.width = Number(values.get('width')); config.height = Number(values.get('height'));
    uploading = true; $('#deploy-import').disabled = true; error.hidden = true;
    try {
      const response = await fetch('/deployment/import', {method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify({path, config}), signal:AbortSignal.timeout(180000)});
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'M1 import failed.');
      await refresh(); notify('M1 model checked and selected.');
    } catch(e) { error.hidden = false; error.textContent = e.message; }
    finally { uploading = false; $('#deploy-import').disabled = false; }
  };
  async function refresh() {
    const result = await api('deployment');
    if (!alive) return;
    $('#deploy-active').innerHTML = Object.entries(roles).map(([role, name]) => {
      const entry = result.active[role];
      return `<div class="deploy-row"><span>${esc(name)}</span><strong>${entry ? esc(entry.name) : 'Not selected'}</strong></div>`;
    }).join('');
    $('#deploy-versions').innerHTML = result.versions.length ? result.versions.map(entry =>
      `<div class="deploy-row"><span><strong>${esc(entry.name)}</strong><small>${esc(roles[entry.role])} · ${esc(entry.sha256.slice(0,12))}</small></span>
       <button type="button" data-role="${esc(entry.role)}" data-id="${esc(entry.sha256)}">Select</button></div>`
    ).join('') : '<p class="help">No model versions installed yet.</p>';
    for (const button of document.querySelectorAll('[data-id][data-role]')) button.onclick = async () => {
      try { await api('deployment/activate', {role:button.dataset.role, sha256:button.dataset.id}); await refresh(); notify('Model selected.'); }
      catch (e) { error.hidden = false; error.textContent = e.message; }
    };
  }
  form.onsubmit = async e => {
    e.preventDefault();
    if (uploading) return;
    const values = new FormData(form), file = values.get('file');
    if (!(file instanceof File) || !file.name.toLowerCase().endsWith('.onnx')) {
      error.hidden = false; error.textContent = 'Choose an .onnx file.'; return;
    }
    const params = new URLSearchParams();
    for (const key of ['role','name','width','height','layout','crop','normalization','output']) params.set(key, values.get(key));
    uploading = true; $('#deploy-submit').disabled = true; error.hidden = true;
    try {
      const response = await fetch('/deployment/upload?' + params, {
        method:'POST', headers:{'Content-Type':'application/octet-stream'}, body:file
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || 'Model upload failed.');
      await refresh(); notify('Model checked and selected.');
    } catch (e) { error.hidden = false; error.textContent = e.message; }
    finally { uploading = false; $('#deploy-submit').disabled = false; }
  };
  refresh().catch(e => { error.hidden = false; error.textContent = e.message; });
  return {destroy() { alive = false; }};
}
