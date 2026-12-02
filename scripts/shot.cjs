// 用 CDP 精确设定视口给 HTML 截图，并断言没有横向溢出。
// 用法：node shot.cjs <html路径> <宽度> <输出png> [高度]
const {spawn} = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const {pathToFileURL} = require('node:url');

const [source, widthText, output, heightText] = process.argv.slice(2);
const width = Number(widthText || 390);
// Chrome 路径：优先环境变量 CHROME_PATH，其次各平台常见安装位置
const CHROME_CANDIDATES = [
  process.env.CHROME_PATH,
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
  '/usr/bin/chromium-browser',
].filter(Boolean);
const CHROME = CHROME_CANDIDATES.find(p => fs.existsSync(p));
if (!CHROME) {
  console.error('找不到 Chrome；请设置环境变量 CHROME_PATH 指向浏览器可执行文件。');
  process.exit(2);
}

(async () => {
  const child = spawn(CHROME, ['--headless=new', '--disable-gpu', '--hide-scrollbars',
    '--no-first-run', '--no-default-browser-check', '--remote-debugging-port=0',
    '--user-data-dir=' + path.join(process.env.TEMP || '.', 'shot-profile-' + width), 'about:blank'],
    {windowsHide: true});
  const endpoint = await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(Error('Chrome 启动超时')), 25000);
    let output = '';
    child.stderr.on('data', data => {
      output += data;
      const match = output.match(/DevTools listening on (ws:\/\/[^\s]+)/);
      if (match) { clearTimeout(timer); resolve(match[1]); }
    });
    child.on('error', reject);
  });
  const ws = new WebSocket(endpoint);
  await new Promise((resolve, reject) => { ws.onopen = resolve; ws.onerror = reject; });
  let id = 0;
  const pending = new Map();
  ws.onmessage = event => {
    const message = JSON.parse(event.data);
    if (message.id) {
      const task = pending.get(message.id);
      pending.delete(message.id);
      message.error ? task.reject(Error(JSON.stringify(message.error))) : task.resolve(message.result);
    }
  };
  const call = (method, params = {}, sessionId) => new Promise((resolve, reject) => {
    const n = ++id;
    pending.set(n, {resolve, reject});
    ws.send(JSON.stringify({id: n, method, params, ...(sessionId ? {sessionId} : {})}));
  });
  try {
    const target = await call('Target.createTarget', {url: 'about:blank'});
    const {sessionId} = await call('Target.attachToTarget', {targetId: target.targetId, flatten: true});
    const send = (method, params = {}) => call(method, params, sessionId);
    await send('Page.enable');
    await send('Runtime.enable');
    await send('Emulation.setDeviceMetricsOverride',
      {width, height: Number(heightText || 900), deviceScaleFactor: 1, mobile: width < 640});
    await send('Page.navigate', {url: pathToFileURL(path.resolve(source)).href});
    const evaluate = async expression => {
      const result = await send('Runtime.evaluate', {expression, returnByValue: true});
      if (result.exceptionDetails) throw Error(JSON.stringify(result.exceptionDetails));
      return result.result.value;
    };
    for (let i = 0; i < 100; i++) {
      if (await evaluate("document.readyState==='complete'")) break;
      await new Promise(resolve => setTimeout(resolve, 100));
    }
    const probe = await evaluate(`(() => {
      const wide = Array.from(document.querySelectorAll('body *'))
        .filter(node => node.getBoundingClientRect().right > window.innerWidth + 1)
        .slice(0, 5)
        .map(node => node.tagName + (node.className ? '.' + String(node.className).split(' ')[0] : ''));
      return {
        viewport: window.innerWidth,
        pageWidth: document.documentElement.scrollWidth,
        fullHeight: document.documentElement.scrollHeight,
        overflowing: wide,
      };
    })()`);
    const height = Math.min(probe.fullHeight, heightText ? Number(heightText) : 20000);
    await send('Emulation.setDeviceMetricsOverride',
      {width, height, deviceScaleFactor: 1, mobile: width < 640});
    const shot = await send('Page.captureScreenshot',
      {format: 'png', captureBeyondViewport: true, clip: {x: 0, y: 0, width, height, scale: 1}});
    fs.writeFileSync(output, Buffer.from(shot.data, 'base64'));
    console.log(`视口 ${probe.viewport}px · 页面宽 ${probe.pageWidth}px · 高 ${probe.fullHeight}px`);
    console.log('横向溢出：' + (probe.pageWidth <= probe.viewport ? '无' : '有 → ' + probe.overflowing.join(', ')));
    console.log('已保存 ' + output);
  } finally {
    await call('Browser.close').catch(() => {});
    ws.close();
    if (process.platform === 'win32') {
      spawn('taskkill', ['/pid', String(child.pid), '/T', '/F'], {windowsHide: true, stdio: 'ignore'});
    } else {
      child.kill();
    }
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
