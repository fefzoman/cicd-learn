// Optional file:// browser smoke, with an isolated Chrome profile and downloads.
import assert from 'node:assert/strict';
import {spawn} from 'node:child_process';
import {mkdtemp, readFile, rm, writeFile} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {setTimeout as sleep} from 'node:timers/promises';

const folder = await mkdtemp(join(tmpdir(), 'cicd-browser-'));
const bin = process.env.CHROME_BIN || (process.platform === 'darwin'
  ? '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' : 'chromium');
const chrome = spawn(bin, ['--headless', '--disable-gpu', '--no-first-run',
  '--disable-background-networking', '--remote-debugging-port=0',
  `--user-data-dir=${folder}`, 'about:blank'], {stdio: 'ignore'});
let error;
chrome.on('error', e => { error = e; });
let ws, send, sessionId;
const screenshots = process.env.CICD_SCREENSHOTS;

async function until(fn, what) {
  for (let i = 0; i < 100; i++) {
    if (error) throw error;
    if (chrome.exitCode !== null) throw new Error('Chrome exited');
    const result = await fn();
    if (result) return result;
    await sleep(60);
  }
  throw new Error('Timed out: ' + what);
}

try {
  const [port, path] = (await until(() => readFile(join(folder, 'DevToolsActivePort'), 'utf8')
    .catch(e => { if (e.code !== 'ENOENT') throw e; }), 'Chrome startup')).trim().split('\n');
  ws = new WebSocket(`ws://127.0.0.1:${port}${path}`);
  await until(() => ws.readyState === WebSocket.OPEN, 'CDP connection');
  const pending = new Map();
  let id = 0;
  ws.onmessage = ({data}) => {
    const reply = JSON.parse(data);
    const callback = pending.get(reply.id);
    if (callback) callback(reply);
  };
  send = (method, params = {}) => new Promise((accept, reject) => {
    const n = ++id;
    const timer = setTimeout(() => { pending.delete(n); reject(new Error(method + ' timed out')); }, 8000);
    pending.set(n, reply => {
      clearTimeout(timer);
      pending.delete(n);
      if (reply.error) reject(new Error(reply.error.message));
      else accept(reply.result);
    });
    ws.send(JSON.stringify({id: n, method, params, sessionId}));
  });
  const {targetId} = await send('Target.createTarget', {url: 'about:blank'});
  ({sessionId} = await send('Target.attachToTarget', {targetId, flatten: true}));
  const ev = async expression => {
    const reply = await send('Runtime.evaluate', {expression, returnByValue: true});
    assert(!reply.exceptionDetails, reply.exceptionDetails?.exception?.description);
    return reply.result.value;
  };
  await send('Page.enable');
  await send('Page.addScriptToEvaluateOnNewDocument', {source: `
    window.courseErrors = [];
    addEventListener('error', e => courseErrors.push(e.message));
    addEventListener('unhandledrejection', e => courseErrors.push(String(e.reason)));
  `});
  const url = pathToFileURL(resolve('index.html')).href;
  const load = async (suffix, expected) => {
    const nav = await send('Page.navigate', {url: url + suffix});
    assert(!nav.errorText, nav.errorText);
    await until(() => ev(`location.href === ${JSON.stringify(url + suffix)}
      && !document.getElementById('theme')?.hidden
      && document.querySelector('article:not([hidden])')?.id === '${expected}'`), suffix);
  };
  const key = async (key, code) => {
    for (const type of ['keyDown', 'keyUp']) {
      await send('Input.dispatchKeyEvent', {type, key, code: key, windowsVirtualKeyCode: code,
        text: key === 'Enter' && type === 'keyDown' ? '\r' : undefined});
    }
  };
  const click = selector => ev(`document.querySelector(${JSON.stringify(selector)}).click()`);
  const assertVisible = id => until(() => ev(`!document.getElementById('${id}').hidden`), id);
  await send('Emulation.setDeviceMetricsOverride', {width: 390, height: 844, deviceScaleFactor: 1, mobile: false});
  await load('?first#CI01', 'CI01');
  await until(() => ev("document.activeElement.closest('article')?.id === 'CI01'"), 'direct-link focus');
  assert.equal(await ev("document.getElementById('contents').open"), false);
  await ev("document.querySelector('#contents summary').focus()");
  await key('Enter', 13);
  await until(() => ev("document.getElementById('contents').open"), 'keyboard opens contents');
  await key('Tab', 9);
  assert.equal(await ev("document.activeElement.hash"), '#home');
  await click('[data-record=CI01]');
  await assertVisible('progress');
  assert.equal(await ev("document.getElementById('chapter').value"), 'CI01');
  await click('#done');
  await click('.site a[href="#home"]');
  await assertVisible('home');
  assert.equal(await ev("document.getElementById('resume').hash"), '#CI01-lab');
  await click('#resume');
  await assertVisible('CI01');
  await until(() => ev("document.activeElement.id === 'CI01-lab'"), 'focus on next task');
  await click('[data-record=CI01]');
  await assertVisible('progress');
  await ev(`notes.value = '<b>literal</b>'; notes.dispatchEvent(new Event('input'));
    lab.value = 'simulated'; lab.dispatchEvent(new Event('input'))`);
  await send('Page.setDownloadBehavior', {behavior: 'allow', downloadPath: folder});
  await click('#export');
  const backup = join(folder, 'cicd-learn-progress.json');
  const saved = JSON.parse(await until(() => readFile(backup, 'utf8')
    .catch(e => { if (e.code !== 'ENOENT') throw e; }), 'backup download'));
  assert.deepEqual(saved.entries.CI01, {done: true, lab: 'simulated', notes: '<b>literal</b>'});
  await ev("notes.value = 'edit'; notes.dispatchEvent(new Event('input'))");
  const {root} = await send('DOM.getDocument');
  const {nodeId} = await send('DOM.querySelector', {nodeId: root.nodeId, selector: '#backup'});
  await send('DOM.setFileInputFiles', {nodeId, files: [backup]});
  await until(() => ev("notes.value === '<b>literal</b>'"), 'restore progress');
  const invalid = join(folder, 'invalid.json');
  await writeFile(invalid, JSON.stringify({...saved, entries: {CI01: {...saved.entries.CI01, lab: 'live-pass'}}}));
  await send('DOM.setFileInputFiles', {nodeId, files: [invalid]});
  await until(() => ev("document.getElementById('status').textContent.startsWith('Invalid backup')"), 'reject invalid import');
  assert.equal(await ev("notes.value"), '<b>literal</b>');
  await load('?reload#progress', 'progress');
  assert.equal(await ev("notes.value"), '<b>literal</b>');
  const older = join(folder, 'older-v1.json');
  await writeFile(older, JSON.stringify({version: 1, theme: 'light', path: 'intensive',
    entries: Object.fromEntries(Array.from({length: 7}, (_, i) => [
      'CI0' + (i + 1), {done: true, lab: 'simulated', notes: 'legacy'}
    ]))}));
  const {root: reloadedRoot} = await send('DOM.getDocument');
  const {nodeId: reloadedInput} = await send('DOM.querySelector',
    {nodeId: reloadedRoot.nodeId, selector: '#backup'});
  await send('DOM.setFileInputFiles', {nodeId: reloadedInput, files: [older]});
  await until(() => ev("document.getElementById('path').value === 'intensive'"), 'older version 1 import');
  await load('?intensive#home', 'home');
  assert.equal(await ev("document.getElementById('resume').hash"), '#CI09');
  assert.equal(await ev(`document.querySelector('aside nav:not([hidden]) a[href="#CI08"]')`), null);
  await load('?intensive#CI07', 'CI07');
  await ev("document.querySelector('#CI07 .pager:not([hidden]) span:last-child a').focus()");
  await key('Enter', 13);
  await assertVisible('CI09');
  await load('?intensive#CI08-lab', 'CI08');
  assert.equal(await ev("document.querySelector('#CI08 .pager:not([hidden]) a').hash"), '#CI09');
  await load('?intensive#CI13-live', 'CI13');
  await until(() => ev("document.activeElement.id === 'CI13-live'"), 'full extension bookmark');
  await load('?intensive#progress', 'progress');
  await ev("document.getElementById('path').value = 'full'; document.getElementById('path').dispatchEvent(new Event('change'))");
  await load('?full#home', 'home');
  assert.equal(await ev("document.getElementById('resume').hash"), '#CI08');
  await load('?full#progress', 'progress');
  await ev("void Object.defineProperty(window, 'localStorage', {configurable: true, get() {throw new Error('blocked')}})");
  await ev("notes.value = 'tab only'; notes.dispatchEvent(new Event('input'))");
  assert.match(await ev("document.getElementById('status').textContent"), /storage unavailable/i);
  assert.equal(await ev('notes.value'), 'tab only');

  const chapters = ['home', ...Array.from({length: 18}, (_, i) => `CI${String(i+1).padStart(2, '0')}`), 'progress'];
  for (const width of [1440, 390]) {
    await send('Emulation.setDeviceMetricsOverride', {width, height: 900, deviceScaleFactor: 1, mobile: false});
    for (const theme of ['light', 'dark']) {
      if (await ev('document.documentElement.dataset.theme') !== theme) await click('#theme');
      assert.equal(await ev("document.getElementById('theme').getAttribute('aria-pressed')"), String(theme === 'dark'));
      for (const chapter of chapters) {
        await ev(`location.hash = '${chapter}'`);
        await assertVisible(chapter);
        assert.equal(await ev('document.documentElement.dataset.theme'), theme);
        assert(await ev(`document.documentElement.scrollWidth <= ${width} &&
          [...document.querySelectorAll('article:not([hidden]) svg')].every(s => {
            const b = s.viewBox.baseVal;
            return [...s.querySelectorAll('text')].every(t => {
              const r = t.getBBox();
              return r.x >= 0 && r.y >= 0 && r.x + r.width <= b.width && r.y + r.height <= b.height;
            });
          })`), `${chapter} overflow or clipped SVG text at ${width}, ${theme}`);
        assert(await ev(`[...document.querySelectorAll('article:not([hidden]) .scroll')].every(region => {
          const start = region.scrollLeft;
          region.scrollLeft = region.scrollWidth;
          const ok = region.scrollWidth <= region.clientWidth ||
            (region.scrollLeft > start && region.tabIndex === 0 && Boolean(region.getAttribute('aria-label')));
          region.scrollLeft = start;
          return ok;
        })`), `${chapter} scroll region at ${width}, ${theme}`);
        assert(await ev(`[...document.querySelectorAll('article:not([hidden]) :is(td,th)')]
          .every(cell => getComputedStyle(cell).textAlign === 'left')`), `${chapter} table alignment`);
        if (screenshots && ['home', 'CI01', 'CI08', 'CI12', 'CI14'].includes(chapter)) {
          await sleep(75);
          await ev(`(() => {
            const page = document.querySelector('article:not([hidden])');
            const target = page.querySelector('figure, table') || page.querySelector('h1');
            target.scrollIntoView({block:'center'});
          })()`);
          await sleep(75);
          const {data} = await send('Page.captureScreenshot', {format: 'png'});
          await writeFile(join(screenshots, `${chapter}-${width}-${theme}.png`), Buffer.from(data, 'base64'));
        }
      }
    }
  }
  assert.deepEqual(await ev('courseErrors'), []);
  await send('Emulation.setScriptExecutionDisabled', {value: true});
  await send('Page.navigate', {url: url + '?no-js#CI18'});
  await until(() => ev(`location.search === '?no-js' &&
    !document.getElementById('CI18')?.hidden && document.getElementById('tracker')?.hidden`), 'no-JS content');
  console.log('Browser passed: all chapters at 1440px/390px in both themes; direct links, keyboard, resume, JSON backup and storage fallback.');
} finally {
  if (ws?.readyState === WebSocket.OPEN) {
    sessionId = undefined;
    await send('Browser.close').catch(() => {});
    ws.close();
  }
  if (chrome.exitCode === null) chrome.kill();
  await sleep(200);
  await rm(folder, {force: true, recursive: true});
}
