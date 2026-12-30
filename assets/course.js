'use strict';
const get = id => document.getElementById(id);
const pages = [...document.querySelectorAll('main > article')];
const lessons = pages.filter(page => page.dataset.week);
const intensive = lessons.filter(p => p.dataset.week !== '+')
  .sort((a, b) => Number(a.dataset.week) - Number(b.dataset.week));
const ids = lessons.map(page => page.id);
const key = 'cicd-learn.progress.v1';
const statuses = ['pending', 'simulated', 'local', 'blocked'];
const blank = () => ({done: false, lab: 'pending', notes: ''});
let state = {version: 1, path: 'full', theme: 'light', entries: {}};
const notice = text => { get('status').textContent = text; };

function validated(value) {
  if (!value || value.version !== 1 || !['full', 'intensive'].includes(value.path)
      || !['light', 'dark'].includes(value.theme)
      || !value.entries || Array.isArray(value.entries) || typeof value.entries !== 'object') {
    throw new Error('Invalid backup');
  }
  const entries = {};
  for (const [id, entry] of Object.entries(value.entries)) {
    if (!ids.includes(id) || !entry || typeof entry.done !== 'boolean'
        || !statuses.includes(entry.lab) || typeof entry.notes !== 'string' || entry.notes.length > 4000) {
      throw new Error('Invalid chapter entry');
    }
    entries[id] = {done: entry.done, lab: entry.lab, notes: entry.notes};
  }
  return {version: 1, path: value.path, theme: value.theme, entries};
}

function save(message = '') {
  try {
    localStorage.setItem(key, JSON.stringify(state));
    notice(message);
  } catch {
    notice('Browser storage unavailable. Export JSON before closing this tab.');
  }
}

function render() {
  get('path').value = state.path;
  const row = state.entries[get('chapter').value] || blank();
  get('done').checked = row.done;
  get('lab').value = row.lab;
  get('notes').value = row.notes;
  document.documentElement.dataset.theme = state.theme;
  get('theme').setAttribute('aria-pressed', String(state.theme === 'dark'));
  for (const node of document.querySelectorAll('[data-route]')) {
    node.hidden = node.dataset.route !== state.path;
  }
  const next = (state.path === 'full' ? lessons : intensive).find(p =>
    !state.entries[p.id]?.done || ['pending', 'blocked'].includes(state.entries[p.id].lab));
  const resume = get('resume');
  const chapter = next?.id;
  const entry = state.entries[chapter];
  const lab = chapter && entry?.done;
  resume.href = chapter ? '#' + chapter + (lab ? '-lab' : '') : '#progress';
  resume.textContent = chapter ? 'Resume: ' + chapter + (lab ? ' · run or retry the lab' : ' · study the chapter')
    : 'Review recorded evidence →';
}

function route(focus = false) {
  const target = get(location.hash.slice(1));
  const page = target?.closest('article') || (target?.id === 'main'
    ? pages.find(p => !p.hidden) : null) || get('home');
  for (const item of pages) item.hidden = item !== page;
  document.querySelectorAll('aside nav a').forEach(a => {
    if (a.hash === '#' + page.id) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  const extension = target?.closest('section[data-route="full"]');
  if (extension) extension.hidden = false;
  if (target?.id === 'main') get('main').focus();
  else if (focus || target) {
    if (target && target !== page) {
      target.setAttribute('tabindex', '-1');
      target.focus();
    } else page.querySelector('h1').focus();
  }
}

try {
  const stored = localStorage.getItem(key);
  if (stored) state = validated(JSON.parse(stored));
} catch {
  notice('No readable browser backup. Use Progress to import or export JSON.');
}

for (const id of ['tracker', 'resume', 'theme']) get(id).hidden = false;
get('chapter').onchange = render;
get('path').onchange = event => { state.path = event.target.value; save(); render(); };
get('theme').onclick = () => { state.theme = state.theme === 'light' ? 'dark' : 'light'; save(); render(); };
for (const id of ['done', 'lab', 'notes']) get(id).oninput = () => {
  state.entries[get('chapter').value] = {done: get('done').checked,
    lab: get('lab').value, notes: get('notes').value};
  save();
  if (id !== 'notes') render();
};
get('export').onclick = () => {
  const url = URL.createObjectURL(new Blob([JSON.stringify(state, null, 2)], {type: 'application/json'}));
  const link = document.createElement('a');
  link.href = url;
  link.download = 'cicd-learn-progress.json';
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
};
get('backup').onchange = async event => {
  const file = event.target.files[0];
  try {
    if (!file || file.size > 600000) throw new Error('No file or backup too large');
    state = validated(JSON.parse(await file.text()));
    render();
    save('Progress imported.');
  } catch {
    notice('Invalid backup. Existing progress kept.');
  } finally {
    event.target.value = '';
  }
};
document.querySelectorAll('[data-record]').forEach(link => {
  link.onclick = () => { get('chapter').value = link.dataset.record; render(); };
});
const compact = matchMedia('(max-width:48rem)');
get('contents').open = !compact.matches;
compact.addEventListener('change', ({matches}) => { get('contents').open = !matches; });
addEventListener('hashchange', () => route(true));
render();
route();
