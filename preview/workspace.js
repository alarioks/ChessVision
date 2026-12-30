// One place for the order, labels and availability of top-level destinations.
// A planned page has a real URL. Replace its content when its service is ready.
import {$, $$, esc, fmt, icon, state} from './ui.js';

const groups = {
  Workspace: [
    ['live', 'Live inspection', 'eye'],
    ['collect', 'Collect', 'camera'],
    ['experiments', 'Experiments', 'flask'],
    ['deployment', 'Deployment', 'upload']
  ]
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
      return `<a href="#${name}">${icon(glyph)}${title}</a>`;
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
