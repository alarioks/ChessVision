import {$, $$, api, date, esc, icon, notify, state} from './ui.js';

const activeFilters = {scope: 'experiment', search: '', test: ''};
const trashFilters = {scope: 'experiment', search: '', test: ''};
const reportFilters = {scope: 'reports', search: '', test: ''};
const groups = {experiment: 'Experiments', support: 'Supporting data', reports: 'Study reports'};

export function category(item) {
  return state.options.tests[item.test]?.[0] || item.category || 'Other';
}

function status(item) {
  if (item.trashed) return ['In Trash', 'warning'];
  if (item.status === 'incomplete') return ['Incomplete', 'warning'];
  if (item.status === 'pending') return ['Sync pending', 'warning'];
  if (item.archived) return [item.replay ? 'On M1' : item.report_count ? 'Results only' : 'Archive only', 'done'];
  if (item.stale) return ['Review changed', 'warning'];
  if (item.published) return ['Pi + M1', 'done'];
  if (item.latest) return ['Analyzed', 'done'];
  if (item.stopped_early) return ['Stopped early', 'warning'];
  return ['On Pi', ''];
}

function table(items, empty) {
  if (!items.length) return `<div class="empty">${empty}</div>`;
  if (items[0].group === 'reports') {
    return `<div class="table">${items.map(item => `<a class="study-link" href="#archive/${item.id}">
      ${icon('book')}<span><strong>${esc(item.name)}</strong><small>${esc(item.path)}</small></span>
      ${icon('chevron')}</a>`).join('')}</div>`;
  }
  const rows = items.map(item => {
    const [label, style] = status(item);
    const link = item.archived || !item.local ? 'archive/' + item.id : 'experiment/' + item.id + '/review';
    return `<a class="table-row" href="#${link}">
      <strong>${esc(item.name)}</strong><span>${esc(category(item))}</span>
      <time ${item.captured_at ? `datetime="${esc(item.captured_at)}"` : ''}>${date(item.captured_at)}</time>
      <span class="badge ${style}">${item.published ? icon('check') : ''}${label}</span>${icon('chevron')}</a>`;
  });
  return `<div class="table"><div class="table-row table-header">
    <span>${items[0].group === 'experiment' ? 'Experiment' : 'Collection'}</span><span>Test</span>
    <span>Captured</span><span>Status</span></div>${rows.join('')}</div>`;
}

export function recentExperiments(library) {
  const rows = library.items.filter(r => !r.trashed && r.group === 'experiment' && r.status !== 'incomplete');
  const empty = library.m1.online ? 'Choose New experiment to record your first test.' :
    'M1 is offline. New Pi recordings will appear here.';
  return table(rows.slice(0, 4), empty);
}

export function catalogPage(initial, trash = false, reportsOnly = false) {
  const filters = reportsOnly ? reportFilters : trash ? trashFilters : activeFilters;
  let library = initial, refreshing = false;
  const area = $('#list');
  const render = () => {
    const {m1, reports, unavailable} = library;
    const deleted = library.trash || [];
    const items = trash ? deleted : library.items;
    const counts = Object.fromEntries(Object.keys(groups).map(key =>
      [key, key === 'reports' ? reports.length : items.filter(item => item.group === key).length]));
    area.innerHTML = `<div class="row catalog-line">
      <div class="segments scopes" role="group" aria-label="Library sections" ${trash || reportsOnly ? 'hidden' : ''}>
      ${Object.entries(groups).map(([key, label]) =>
        `<button data-group="${key}" aria-pressed="${filters.scope === key}">${label} <span>${counts[key]}</span></button>`).join('')}
      </div>
      <div class="sync">${trash || reportsOnly ? '' : `<a href="#trash">Trash${deleted.length ? ' (' + deleted.length + ')' : ''}</a>`}<span class="${m1.online ? 'connected' : 'warn'}"><i class="dot"></i>
        ${m1.online ? 'M1 connected' : 'M1 offline'}</span>
        <button id="reload" class="plain link">${icon('repeat')}Refresh</button></div></div>
      ${m1.online ? '' : `<p class="caution">${m1.updated_at ?
          'Showing the saved M1 index from ' + date(m1.updated_at) + '.' : 'Showing local Pi experiments.'}
          Reconnect M1 to open reports or reanalyze.</p>`}
      ${unavailable.length ? `<p class="problem">Could not index ${unavailable.length} records. Check
        ${unavailable.map(esc).join(', ')}.</p>` : ''}
      <div class="filters">
        <label class="search">${icon('search')}<input type="search" aria-label="Search experiments"
          placeholder="Search by name, ID or folder" value="${esc(filters.search)}"></label>
        <select aria-label="Filter by test" ${!trash && filters.scope === 'reports' ? 'hidden' : ''}>
          <option value="">All tests</option>
        </select>
      </div><div id="filtered"></div>`;
    const rows = trash ? items : filters.scope === 'reports' ? reports : items.filter(item => item.group === filters.scope);
    const search = $('input', area), kind = $('select', area);
    for (const test of [...new Set(rows.map(category))].sort()) {
      kind.add(new Option(test, test, false, test === filters.test));
    }
    const filter = () => {
      filters.search = search.value;
      filters.test = kind.value;
      const text = search.value.trim().toLowerCase();
      const selected = rows.filter(r => (!kind.value || category(r) === kind.value) &&
        [r.name, r.path, r.id, category(r)].some(name => name?.toLowerCase().includes(text)));
      const message = rows.length ? 'No matches. Try a different search or test.' :
        trash && m1.online ? 'Trash is empty.' : m1.online ? 'No entries in this section.' : 'Connect M1 and refresh to load your history.';
      $('#filtered', area).innerHTML = table(selected, message);
    };
    $$('[data-group]', area).forEach(b => b.onclick = () => {
      filters.scope = b.dataset.group;
      filters.test = filters.search = '';
      render();
      $('[aria-pressed=true]', area).focus({preventScroll: true});
    });
    search.oninput = filter;
    kind.onchange = filter;
    $('#reload', area).onclick = () => refresh(true);
    filter();
  };
  async function refresh(force = false) {
    if (refreshing) return;
    refreshing = true;
    const button = $('#reload', area);
    button.disabled = true;
    button.textContent = 'Refreshing…';
    try {
      const updated = await api(force ? 'experiments?refresh=1' : 'experiments');
      const changed = JSON.stringify(updated.items) !== JSON.stringify(library.items) ||
        JSON.stringify(updated.trash) !== JSON.stringify(library.trash) ||
        JSON.stringify(updated.reports) !== JSON.stringify(library.reports) ||
        JSON.stringify(updated.unavailable) !== JSON.stringify(library.unavailable) ||
        updated.m1.online !== library.m1.online;
      library = updated;
      if (area.isConnected && changed) {
        const typing = document.activeElement === $('input', area);
        render();
        if (typing) $('input', area).focus({preventScroll: true});
      }
    } catch (error) { notify(error.message, true); }
    finally {
      refreshing = false;
      button.disabled = false;
      button.innerHTML = icon('repeat') + 'Refresh';
    }
  }
  render();
  if (library.m1.checking) refresh();
  let connected = state.live.publisher;
  return {update(s) {
    if (s.disconnected || s.publisher === connected) return;
    connected = s.publisher;
    refresh(true);
  }};
}
