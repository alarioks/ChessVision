import {$, busy, api, dialog, errorBox, esc, notify, state} from './ui.js';

export function manageButton(meta) {
  return meta.group === 'reports' ? '' : '<button type="button" id="manage-experiment">Manage</button>';
}

export function bindManage(root, meta, reload, canLeave) {
  const control = $('#manage-experiment', root);
  if (control) control.onclick = () => {
    if (canLeave && !canLeave()) return;
    openManager(meta, reload);
  };
}

function openManager(meta, reload) {
  const box = dialog('Manage experiment', `<form class="form-stack">
    <label>Experiment name
      <input name="name" value="${esc(meta.name)}" maxlength="80" required>
    </label>
    <p role="alert" class="problem" hidden></p>
    <div class="actions">
      <button type="submit" class="primary">Save name</button>
      <button id="delete-experiment" type="button">Delete experiment…</button>
    </div>
  </form>`);
  $('input', box).select();
  $('form', box).onsubmit = event => {
    event.preventDefault();
    return submit(box, meta, 'rename', {name: $('input', box).value}, reload);
  };
  $('#delete-experiment', box).onclick = () => {
    const confirm = dialog('Move experiment to Trash?', `<form class="form-stack">
      <p><strong>${esc(meta.name)}</strong> will disappear from the experiment list.
        Its recording and results stay in storage. You can restore it from Trash.</p>
      <p role="alert" class="problem" hidden></p>
      <div class="actions">
        <button type="button" id="cancel-trash">Cancel</button>
        <button type="submit" class="danger">Move to Trash</button>
      </div></form>`);
    $('#cancel-trash', confirm).onclick = () => openManager(meta, reload);
    $('form', confirm).onsubmit = event => {
      event.preventDefault();
      return submit(confirm, meta, 'trash', {confirm: meta.id}, () => { location.hash = '#trash'; });
    };
  };
}

async function submit(root, meta, action, payload, next) {
  const problem = $('.problem', root);
  if (busy(state.live)) return errorBox(problem, 'Wait for the current job to finish.');
  const submitButton = $('button[type=submit]', root);
  submitButton.disabled = true;
  errorBox(problem, '');
  try {
    await api('archive/' + meta.id + '/' + action, payload);
    const modal = $('#modal');
    if (modal.open) modal.close();
    notify({rename: 'Experiment renamed.', trash: 'Experiment moved to Trash.',
            restore: 'Experiment restored.'}[action]);
    next();
  } catch (error) { errorBox(problem, error); }
  finally { submitButton.disabled = false; }
}

export function trashedPage(root, meta, reload) {
  root.innerHTML = `<a class="back" href="#trash">Back to Trash</a>
    <div class="heading"><h1>${esc(meta.name)}</h1></div>
    <section class="panel form-stack">
      <p>This experiment is in Trash. Restore it to open its recording and results.</p>
      <p role="alert" class="problem" hidden></p>
      <div class="actions"><button class="primary" id="restore-experiment" type="submit">Restore experiment</button></div>
    </section>`;
  $('#restore-experiment', root).onclick = () => submit(root, meta, 'restore', {confirm: meta.id}, reload);
  return {};
}
