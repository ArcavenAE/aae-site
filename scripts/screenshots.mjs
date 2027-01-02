// Full-page screenshots of a built site at phone and desktop widths, for a pull
// request to show. CI only: it drives the runner's own Chrome over the DevTools
// protocol with what Node has built in, so nothing is installed for it.
//
//   node scripts/screenshots.mjs <base-url> <out-dir> <label> <path>...
import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { setTimeout as sleep } from 'node:timers/promises';

const [base, out, label, ...paths] = process.argv.slice(2);
if (!base || !out || !label || paths.length === 0) {
  console.error('usage: screenshots.mjs <base-url> <out-dir> <label> <path>...');
  process.exit(2);
}
const widths = [
  { name: 'phone', width: 390, height: 844, scale: 2, mobile: true },
  { name: 'desktop', width: 1280, height: 800, scale: 1, mobile: false },
  { name: 'desktop-1920', width: 1920, height: 1080, scale: 1, mobile: false },
  { name: 'desktop-2560', width: 2560, height: 1440, scale: 1, mobile: false },
];

const profile = mkdtempSync(join(tmpdir(), 'shots-'));
const chrome = spawn(process.env.CHROME || 'google-chrome', [
  '--headless=new',
  '--no-sandbox',
  '--hide-scrollbars',
  '--no-first-run',
  '--remote-debugging-port=0',
  `--user-data-dir=${profile}`,
  'about:blank',
], { stdio: 'ignore' });

async function debuggerUrl() {
  // 30 seconds: a busy CI runner has taken more than 10 to start Chrome.
  for (let i = 0; i < 300; i += 1) {
    try {
      const [port] = readFileSync(join(profile, 'DevToolsActivePort'), 'utf8').split('\n');
      const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();
      const page = pages.find((p) => p.type === 'page');
      if (page) return page.webSocketDebuggerUrl;
    } catch {
      // Chrome is still starting.
    }
    await sleep(100);
  }
  throw new Error('Chrome did not open a DevTools port');
}

try {
  const socket = new WebSocket(await debuggerUrl());
  await new Promise((resolve, reject) => {
    socket.onopen = resolve;
    socket.onerror = () => reject(new Error('could not connect to Chrome'));
  });
  let id = 0;
  const waiting = new Map();
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    const pending = waiting.get(message.id);
    if (!pending) return;
    waiting.delete(message.id);
    if (message.error) pending.reject(new Error(message.error.message));
    else pending.resolve(message.result);
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      id += 1;
      waiting.set(id, { resolve, reject });
      socket.send(JSON.stringify({ id, method, params }));
    });

  mkdirSync(out, { recursive: true });
  for (const path of paths) {
    for (const w of widths) {
      await send('Emulation.setDeviceMetricsOverride', {
        width: w.width, height: w.height, deviceScaleFactor: w.scale, mobile: w.mobile,
      });
      await send('Page.navigate', { url: new URL(path, base).href });
      let ready = false;
      for (let i = 0; i < 100 && !ready; i += 1) {
        await sleep(100);
        const { result } = await send('Runtime.evaluate', {
          expression: "document.readyState === 'complete' && document.fonts.status === 'loaded' && location.href !== 'about:blank'",
          returnByValue: true,
        });
        ready = result.value === true;
      }
      if (!ready) throw new Error(`${path} did not finish loading`);
      await sleep(300);
      const { data } = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true });
      const slug = path.replaceAll('/', '') || 'home';
      const file = join(out, `${slug}-${w.name}-${label}.png`);
      writeFileSync(file, Buffer.from(data, 'base64'));
      console.log(`wrote ${file}`);
      // A narrow screen hides the sidebar behind a button: show it open too.
      if (w.mobile && path !== '/') {
        const { result } = await send('Runtime.evaluate', {
          expression: "(() => { const b = document.querySelector('button.sl-menu-button'); if (b) b.click(); return !!b; })()",
          returnByValue: true,
        });
        if (result.value) {
          await sleep(400);
          const menu = await send('Page.captureScreenshot', { format: 'png' });
          const open = join(out, `${slug}-${w.name}-menu-${label}.png`);
          writeFileSync(open, Buffer.from(menu.data, 'base64'));
          console.log(`wrote ${open}`);
        }
      }
    }
  }
  socket.close();
} finally {
  chrome.kill();
}
