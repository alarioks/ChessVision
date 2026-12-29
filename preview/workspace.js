// One place for the order, labels and availability of top-level destinations.
// A planned page has a real URL. Replace its content when its service is ready.
import {$, $$, esc, fmt, icon, state} from './ui.js';

const groups = {
  Workspace: [
    ['live', 'Live inspection', 'eye'],
    ['collect', 'Collect', 'camera'],
    ['experiments', 'Experiments', 'flask']
  ],
  Research: [
    ['datasets', 'Datasets', 'storage'],
    ['training', 'Training', 'chip'],
    ['compare', 'Compare', 'balance'],
    ['reports', 'Reports', 'file'],
    ['models', 'Models', 'cube']
  ],
  'On the Pi': [
    ['board', 'Board setup', 'target'],
    ['tracker', 'Game tracker', 'knight'],
    ['deployment', 'Deployment', 'upload']
  ]
};

const planned = {
  datasets: [
    ['sources', 'Sources', '6.7a', 'Build a dataset from recorded games or synthetic positions.',
      ['From guided recordings', 'Check each frame against its game and ply. Keep retakes with the original game.'],
      ['Import synthetic', 'Verify the source, license and label mapping on M1 before importing images.']],
    ['labels', 'Labels & splits', '6.8–6.9', 'Review labels and decide which games each model can see.',
      ['Square labels', 'Inspect the 64 labels on each board. Mark visibility separately from piece identity.'],
      ['Split checks', 'Find shared games, repeated frames and gaps in class or lighting coverage.']],
    ['releases', 'Releases', '6.10a', 'Freeze a reproducible dataset on M1.',
      ['Release checks', 'Review source counts, split changes, missing labels and required disk space.'],
      ['DVC versions', 'Save a manifest and verify a fresh restore. A correction creates a new version.']]
  ],
  training: [
    ['runs', 'Runs', '8.4b', 'Launch and monitor training on M1.',
      ['New training run', 'Choose a dataset release, model, seed and training settings. Guild AI will track the run.'],
      ['Run history', 'Follow progress, inspect logs, resume checkpoints and trace each result to its inputs.']],
    ['searches', 'Searches', '8.4c', 'Find useful settings with a bounded Guild AI search.',
      ['Search space', 'Choose allowed parameter ranges, a validation metric and a trial budget.'],
      ['Trials', 'Inspect each trial and compare successful runs on the same validation split.']],
    ['viewers', 'Viewers', '8.4b', 'Open optional research tools through the private M1 connection.',
      ['Guild View', 'Explore the selected run, its flags, recorded files and related trials.'],
      ['TensorBoard', 'Inspect learning curves for selected runs and compare metrics by epoch.']]
  ],
  compare: [
    ['runs', 'Experiments', '8.5a', 'Compare experiments using the same evaluation data.',
      ['Run selection', 'Check split, release, preprocessing and metric compatibility before comparing scores.'],
      ['Error analysis', 'Inspect occupancy, piece identity and full-board errors by source, lighting and class.']],
    ['replay', 'Tracker replay', '9.11a', 'Check how well candidate models reconstruct recorded games.',
      ['Game replay', 'Inspect missed moves and recovery events with the exact model and tracker settings.'],
      ['Pi evidence', 'Link timing, correctness and failure cases to deployment decisions.']]
  ],
  reports: [
    ['create', 'Generate report', '7.1a–8.5a', 'Turn a reproducible comparison into a report.',
      ['Evidence', 'Link the source dataset, settings, code revision, model and run IDs.'],
      ['Export', 'Save metrics, plots, error examples and limitations with the study.']]
  ],
  models: [
    ['versions', 'Versions', '8.9a', 'Manage saved model versions on M1.',
      ['Checkpoints', 'Trace each checkpoint to its dataset release, training run and evaluation.'],
      ['Model registry', 'Review DVC versions and mark candidates for testing on the Pi.']],
    ['bundles', 'Pi bundles', '8.9–8.9a', 'Prepare a model for the Raspberry Pi.',
      ['ONNX export', 'Package the model with class order, crop settings and input dimensions.'],
      ['Verification', 'Check prediction parity, latency and memory on the target Pi before deployment.']]
  ],
  tracker: [
    ['live', 'Live game', '10.1', 'Record a physical chess game on the Pi.',
      ['Live position', 'Display the last confirmed board and move list beside the camera.'],
      ['Corrections', 'Resolve uncertain moves without losing the last accepted position.']],
    ['games', 'Saved games', '9.7–9.8', 'Return to a recorded game.',
      ['Game history', 'Replay confirmed moves and corrections or restore an interrupted game.'],
      ['PGN export', 'Download a game with its move history and player details.']]
  ],
  deployment: [
    ['target', 'Raspberry Pi', '10.1a', 'Activate a verified model bundle on the Pi.',
      ['Preflight', 'Check the target, free space, runtime compatibility and benchmark evidence.'],
      ['Activation', 'Confirm the exact bundle, load it on the Pi and run a prediction check.']],
    ['history', 'History & rollback', '10.1a', 'Keep a record of every deployment attempt.',
      ['Deployment history', 'Review model hashes, device checks and the active version.'],
      ['Rollback', 'Restore a previously verified bundle and check it before enabling play.']]
  ]
};

const related = {
  datasets: ['collect/sessions', 'View guided sessions'],
  training: ['experiments', 'Browse experiments'],
  compare: ['reports', 'Read study reports'],
  reports: ['reports', 'Read study reports'],
  models: ['deployment', 'View deployment plan'],
  tracker: ['live', 'Open live inspection'],
  deployment: ['models', 'View model plan']
};
const links = Object.fromEntries(Object.entries(groups).flatMap(([section, rows]) =>
  rows.map(([id, title, glyph]) => [id, {section, title, glyph}])));
const sidebar = $('#sidebar'), menu = $('#open-menu');
const mobile = matchMedia('(max-width: 1100px)');

function drawer(open, focus = true) {
  const visible = mobile.matches && open;
  sidebar.classList.toggle('opened', visible);
  sidebar.inert = mobile.matches && !open;
  $('#workspace').inert = visible;
  $('#scrim').hidden = !visible;
  menu.setAttribute('aria-expanded', String(visible));
  if (visible) $('#close-menu').focus();
  else if (focus && mobile.matches) menu.focus();
}

export function initNavigation() {
  $('#sections').innerHTML = Object.entries(groups).map(([group, rows]) =>
    '<div class="nav-group"><h2>' + group + '</h2>' + rows.map(([name, title, glyph]) => {
      const future = Object.hasOwn(planned, name) && !['datasets','reports','training','compare','models'].includes(name);
      return `<a href="#${name}"${future ? ' title="Planned" aria-label="' + title + ', planned"' : ''}>
        ${icon(glyph)}${title}${future ? icon('clock') : ''}</a>`;
    }).join('') + '</div>').join('');
  menu.innerHTML = icon('menu');
  menu.onclick = () => drawer(true);
  $('#close-menu').innerHTML = icon('close');
  $('#close-menu').onclick = $('#scrim').onclick = () => drawer(false);
  sidebar.addEventListener('click', e => {
    if (mobile.matches && e.target.closest('a, #guide')) drawer(false);
  }, true);
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && sidebar.classList.contains('opened')) drawer(false);
  });
  $('.skip-link').onclick = e => {
    e.preventDefault();
    $('#main').focus();
  };
  mobile.addEventListener('change', () => drawer(false, false));
  drawer(false, false);
}

export function markSection(name, id) {
  if (name === 'archive' && id?.startsWith('report-')) name = 'reports';
  if (!Object.hasOwn(links, name)) name = 'experiments';
  for (const link of $$('#sections a')) {
    if (link.hash === '#' + name) link.setAttribute('aria-current', 'page');
    else link.removeAttribute('aria-current');
  }
  const {section, title} = links[name];
  $('#breadcrumb').innerHTML = `<span>${section} &nbsp;/&nbsp; </span><strong>${title}</strong>`;
  drawer(false, false);
}

export function tabs(title, entries, selected) {
  return `<div class="heading"><h1>${esc(title)}</h1></div>
    <nav class="tabs workspace-tabs" aria-label="${esc(title)}">${entries.map(([href, label]) =>
      `<a href="#${href}"${selected === href ? ' aria-current="page"' : ''}>${esc(label)}</a>`).join('')}</nav>`;
}

export const reportTabs = (create = false) => tabs('Reports',
  [['reports', 'Study reports'], ['reports/create', 'Generate report'], ['compare', 'Research lineage']],
  create ? 'reports/create' : 'reports');

export const isPlanned = (name, id) => Object.hasOwn(planned, name) && (name !== 'reports' || id === 'create');

export function plannedPage(main, name, id) {
  const pages = planned[name], title = links[name].title;
  const [key, , step, description, ...items] = pages.find(p => p[0] === id) || pages[0];
  const [href, text] = related[name];
  const url = value => name + (value === pages[0][0] ? '' : '/' + value);
  main.innerHTML = (name === 'reports' ? reportTabs(true) :
    tabs(title, pages.map(([k, label]) => [url(k), label]), url(key))) +
    `<section class="panel roadmap">
      <h2>${icon('clock')}Planned for Step ${step}</h2>
      <p>${description}</p>
      <dl>${items.map(([label, detail]) => `<div><dt>${label}</dt><dd>${detail}</dd></div>`).join('')}</dl>
      <a href="#${href}">${text} ${icon('arrow')}</a>
    </section>`;
  return {};
}

export function boardPage(main) {
  const g = state.options.board;
  main.innerHTML = `<div class="heading"><h1>Board setup</h1></div>
    <div class="split"><section class="panel board-settings"><h2>Physical board</h2>
      <p class="help">These are the Pi settings used for new captures. Verify the playing grid and all four markers before locking.</p>
      <dl>${[['Square', g.square_mm + ' mm'], ['Playing area', 8 * g.square_mm + ' × ' + 8 * g.square_mm + ' mm'],
        ['King height', g.king_height_mm + ' mm'], ['Marker side', g.marker_mm + ' mm'],
        ['Marker gap', g.marker_gap_mm + ' mm'], ['Marker IDs', Object.entries(g.markers).map(([k,v]) => k + ' at ' + v).join(' · ')]]
        .map(([k,v]) => `<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl>
      <p class="help">Editing measurements and saving board profiles is planned for Step 10.0.</p>
    </section><aside class="panel board-settings"><h2>Camera alignment</h2>
      <p class="help">Check that a1 is at the bottom left of the aligned board. A new session takes its own 30-frame lock.</p>
      <dl><div><dt>Markers</dt><dd id="board-markers"></dd></div>
      <div><dt>Alignment</dt><dd id="board-fit"></dd></div></dl>
      <a href="#live">Open live inspection ${icon('arrow')}</a></aside></div>`;
  return {update(s) {
    $('#board-markers').textContent = s.fresh ? (s.markers?.length || 0) + ' of 4' : '—';
    $('#board-fit').textContent = s.fresh && s.alignment_error != null ? fmt(s.alignment_error, 1) + ' px' : '—';
  }};
}
