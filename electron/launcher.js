// electron/launcher.js — Local Desktop WebGL2 App Shell & CDP Framebuffer Harness (Pure Node 24 CommonJS)

const http = require('http');
const net = require('net');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { auditAllGlb } = require('../tests/audit_glb.js');

const PROJECT_ROOT = path.resolve(__dirname, '..');
const APP_WINDOW_TITLE = '임진왜란 1592: 조선 방어전 (Joseon Fortress Defense)';

const PROTECTED_READ_ONLY_FILES = new Set([
  'SPEC.md',
  'spec.md',
  'layout.json',
  'visual_critic_rubric.md',
  'gameplay_critic_rubric.md',
  'GUARDRAILS.md',
  'CRITIC_DISPATCH.md',
  'HARNESS_LOGIC.md',
]);

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.cjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.svg': 'image/svg+xml',
  '.ico': 'image/x-icon',
  '.wasm': 'application/wasm',
};

function detectBrowserBinary() {
  const candidates = [
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  ];
  for (const bin of candidates) {
    if (fs.existsSync(bin)) return bin;
  }
  throw new Error(
    'No signed Edge/Chrome WebGL2 runtime binary found in Program Files.'
  );
}

function parseCliArgs(argv) {
  const layout = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, 'layout.json'), 'utf8'));
  let captureScenes = false;
  let captureBusanjin = false;
  let headlessVerify = false;
  let seed = layout.terrain_generation.seed;
  let out = '';

  for (let i = 0; i < argv.length; i++) {
    const arg = argv[i];
    if (arg === '--capture-scenes') {
      captureScenes = true;
    } else if (arg === '--capture-busanjin') {
      captureBusanjin = true;
    } else if (arg === '--headless-verify') {
      headlessVerify = true;
    } else if (arg.startsWith('--seed=')) {
      const n = Number(arg.slice('--seed='.length));
      if (Number.isFinite(n)) seed = n;
    } else if (arg === '--seed' && argv[i + 1]) {
      const n = Number(argv[++i]);
      if (Number.isFinite(n)) seed = n;
    } else if (arg.startsWith('--out=')) {
      out = arg.slice('--out='.length);
    } else if (arg === '--out' && argv[i + 1]) {
      out = argv[++i];
    }
  }

  return { captureScenes, captureBusanjin, headlessVerify, seed, out };
}

function allocateEphemeralPort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.unref();
    srv.on('error', reject);
    srv.listen(0, '127.0.0.1', () => {
      const addr = srv.address();
      const port = addr && typeof addr === 'object' ? addr.port : 0;
      srv.close(() => resolve(port));
    });
  });
}

function readJsonBody(req) {
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on('data', (chunk) => chunks.push(chunk));
    req.on('end', () => {
      const raw = Buffer.concat(chunks).toString('utf8').trim();
      if (!raw) {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(raw));
      } catch (err) {
        reject(err);
      }
    });
    req.on('error', reject);
  });
}

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    'Content-Length': Buffer.byteLength(body),
  });
  res.end(body);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function cdpCall(wsUrl, commands) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    let nextId = 1;
    const pending = new Map();
    const results = [];
    let closed = false;

    const finishError = (err) => {
      if (closed) return;
      closed = true;
      try {
        ws.close();
      } catch (_) {}
      reject(err);
    };

    const timer = setTimeout(() => {
      finishError(new Error('CDP WebSocket command timed out after 25s'));
    }, 25000);

    const sendNext = (idx) => {
      if (idx >= commands.length) {
        clearTimeout(timer);
        closed = true;
        try {
          ws.close();
        } catch (_) {}
        resolve(results);
        return;
      }
      const cmd = commands[idx];
      const id = nextId++;
      pending.set(id, { idx, method: cmd.method });
      ws.send(JSON.stringify({ id, method: cmd.method, params: cmd.params || {} }));
    };

    ws.addEventListener('open', () => {
      sendNext(0);
    });

    ws.addEventListener('message', (ev) => {
      try {
        const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : ev.data.toString());
        if (!msg.id || !pending.has(msg.id)) return;
        const entry = pending.get(msg.id);
        pending.delete(msg.id);
        if (msg.error) {
          finishError(new Error(`CDP ${entry.method} error: ${msg.error.message}`));
          return;
        }
        results[entry.idx] = msg.result;
        sendNext(entry.idx + 1);
      } catch (err) {
        finishError(err);
      }
    });

    ws.addEventListener('error', (err) => {
      finishError(new Error(`CDP WebSocket error: ${err?.message || 'connection failed'}`));
    });
  });
}

async function capturePageViaCdp(cdpPort, outPath, windowSpec) {
  const fullOutPath = path.isAbsolute(outPath)
    ? path.normalize(outPath)
    : path.resolve(PROJECT_ROOT, outPath);

  const relCheck = path.relative(PROJECT_ROOT, fullOutPath);
  if (relCheck.startsWith('..') || path.isAbsolute(relCheck)) {
    throw new Error(`Refusing to write capture outside project root: ${outPath}`);
  }

  let target = null;
  for (let attempt = 0; attempt < 25; attempt++) {
    try {
      const resp = await fetch(`http://127.0.0.1:${cdpPort}/json/list`);
      if (resp.ok) {
        const list = await resp.json();
        target =
          list.find(
            (t) =>
              t.type === 'page' &&
              t.webSocketDebuggerUrl &&
              String(t.url || '').includes('/electron/index.html')
          ) || list.find((t) => t.type === 'page' && t.webSocketDebuggerUrl);
        if (target) break;
      }
    } catch (_) {}
    await sleep(120);
  }

  if (!target || !target.webSocketDebuggerUrl) {
    throw new Error(`Unable to locate active CDP page target on port ${cdpPort}`);
  }

  const width = (windowSpec && windowSpec.width) || 1920;
  const height = (windowSpec && windowSpec.height) || 1080;

  const results = await cdpCall(target.webSocketDebuggerUrl, [
    { method: 'Page.enable', params: {} },
    {
      method: 'Emulation.setDeviceMetricsOverride',
      params: {
        width,
        height,
        deviceScaleFactor: 1,
        mobile: false,
      },
    },
    {
      method: 'Page.captureScreenshot',
      params: {
        format: 'png',
        fromSurface: true,
        captureBeyondViewport: false,
        clip: { x: 0, y: 0, width, height, scale: 1 },
      },
    },
  ]);

  const shot = results[2];
  if (!shot || !shot.data) {
    throw new Error('CDP Page.captureScreenshot returned empty image data');
  }

  const pngBuffer = Buffer.from(shot.data, 'base64');
  fs.mkdirSync(path.dirname(fullOutPath), { recursive: true });
  fs.writeFileSync(fullOutPath, pngBuffer);
  return { fullOutPath, bytes: pngBuffer.length };
}

async function closeBrowserViaCdp(cdpPort) {
  try {
    const resp = await fetch(`http://127.0.0.1:${cdpPort}/json/version`);
    if (!resp.ok) return;
    const info = await resp.json();
    if (info && info.webSocketDebuggerUrl) {
      await cdpCall(info.webSocketDebuggerUrl, [{ method: 'Browser.close', params: {} }]);
    }
  } catch (_) {}
}

function assertWritableOutputPath(outPath) {
  const fullPath = path.isAbsolute(outPath)
    ? path.normalize(outPath)
    : path.resolve(PROJECT_ROOT, outPath);
  const rel = path.relative(PROJECT_ROOT, fullPath);
  if (rel.startsWith('..') || path.isAbsolute(rel)) {
    throw new Error(`Write path outside project root is forbidden: ${outPath}`);
  }
  const base = path.basename(fullPath);
  if (PROTECTED_READ_ONLY_FILES.has(rel) || PROTECTED_READ_ONLY_FILES.has(base)) {
    throw new Error(`Write to protected Read-Only file is forbidden: ${rel}`);
  }
  if (rel.replace(/\\/g, '/').startsWith('tests/')) {
    throw new Error(`Write inside protected tests/ directory is forbidden: ${rel}`);
  }
  return fullPath;
}

async function main() {
  const cli = parseCliArgs(process.argv.slice(2));
  const isAutomated = Boolean(cli.captureScenes || cli.captureBusanjin || cli.headlessVerify);
  const browserBin = detectBrowserBinary();
  const cdpPort = await allocateEphemeralPort();
  const userDataDir = fs.mkdtempSync(path.join(os.tmpdir(), 'korea-defense-desktop-'));

  let shuttingDown = false;
  let browserProc = null;
  let server = null;
  let clientConnected = false;

  const cleanupTempDir = () => {
    for (let i = 0; i < 4; i++) {
      try {
        if (fs.existsSync(userDataDir)) {
          fs.rmSync(userDataDir, { recursive: true, force: true });
        }
        return;
      } catch (_) {}
    }
  };

  const shutdown = async (exitCode = 0) => {
    if (shuttingDown) return;
    shuttingDown = true;

    await closeBrowserViaCdp(cdpPort);

    if (browserProc && !browserProc.killed) {
      try {
        browserProc.kill();
      } catch (_) {}
    }

    if (server) {
      await new Promise((resolve) => {
        try {
          server.close(() => resolve());
        } catch (_) {
          resolve();
        }
      });
    }

    await sleep(180);
    cleanupTempDir();
    process.exit(Number(exitCode) || 0);
  };

  server = http.createServer(async (req, res) => {
    try {
      const parsedUrl = new URL(req.url || '/', 'http://127.0.0.1');
      const pathname = decodeURIComponent(parsedUrl.pathname);

      if (req.method === 'GET' && pathname === '/__api/layout.js') {
        clientConnected = true;
        const rawLayout = fs.readFileSync(path.join(PROJECT_ROOT, 'layout.json'), 'utf8');
        const campaignPath = path.join(PROJECT_ROOT, 'data', 'joseon_campaign.json');
        const rawCampaign = fs.existsSync(campaignPath)
          ? fs.readFileSync(campaignPath, 'utf8')
          : 'null';
        const busanjinDemPath = path.join(
          PROJECT_ROOT,
          'godot',
          'data',
          'maps',
          '01_busanjin_map.json'
        );
        const rawBusanjinDem = fs.existsSync(busanjinDemPath)
          ? fs.readFileSync(busanjinDemPath, 'utf8')
          : 'null';
        const busanjin1592Path = path.join(PROJECT_ROOT, 'data', 'busanjin_1592_map.json');
        const rawBusanjin1592 = fs.existsSync(busanjin1592Path)
          ? fs.readFileSync(busanjin1592Path, 'utf8')
          : 'null';
        const jsPayload =
          `window.__WINDOW_TITLE__ = ${JSON.stringify(APP_WINDOW_TITLE)};\n` +
          `window.__LAYOUT_CONFIG__ = ${rawLayout};\n` +
          `window.__JOSEON_CAMPAIGN__ = ${rawCampaign};\n` +
          `window.__BUSANJIN_1592_MAP__ = ${rawBusanjin1592};\n` +
          `window.__JOSEON_DEM_MAPS__ = Object.assign(window.__JOSEON_DEM_MAPS__ || {}, { "01_busanjin": ${rawBusanjinDem} });\n` +
          `if (typeof document !== "undefined") { document.title = ${JSON.stringify(APP_WINDOW_TITLE)}; }\n`;
        res.writeHead(200, {
          'Content-Type': 'application/javascript; charset=utf-8',
          'Cache-Control': 'no-store',
          'Content-Length': Buffer.byteLength(jsPayload),
        });
        res.end(jsPayload);
        return;
      }

      if (req.method === 'GET' && pathname === '/__api/cli-args') {
        clientConnected = true;
        const glbAudit = auditAllGlb(PROJECT_ROOT);
        sendJson(res, 200, {
          captureScenes: cli.captureScenes,
          captureBusanjin: cli.captureBusanjin,
          headlessVerify: cli.headlessVerify,
          seed: cli.seed,
          out: cli.out,
          glbAudit,
        });
        return;
      }

      if (req.method === 'GET' && pathname === '/__api/discover-modules') {
        const findExportInDir = (relDir, symbolName, fallbackRel) => {
          const fullDir = path.join(PROJECT_ROOT, relDir);
          if (!fs.existsSync(fullDir)) return fallbackRel;
          const entries = fs.readdirSync(fullDir).filter((f) => f.endsWith('.js'));
          const exportRe = new RegExp(
            `export\\s+(?:default\\s+)?(?:class|function|const)\\s+${symbolName}\\b|export\\s*\\{[^}]*\\b${symbolName}\\b`
          );
          for (const file of entries) {
            const content = fs.readFileSync(path.join(fullDir, file), 'utf8');
            if (exportRe.test(content)) {
              return `/${relDir.replace(/\\/g, '/')}/${file}`;
            }
          }
          return fallbackRel;
        };

        sendJson(res, 200, {
          combat: findExportInDir('src/combat', 'CombatSystem', '/src/combat/combat.js'),
          render3d: findExportInDir('src/render3d', 'SceneManager3D', '/src/render3d/sceneManager.js'),
          ui: findExportInDir('src/ui', 'HUDManager', '/src/ui/hud.js'),
        });
        return;
      }

      if (req.method === 'POST' && pathname === '/__api/capture-page') {
        const body = await readJsonBody(req);
        if (!body.outPath) {
          sendJson(res, 400, { ok: false, error: 'Missing outPath' });
          return;
        }
        const layout = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, 'layout.json'), 'utf8'));
        const result = await capturePageViaCdp(cdpPort, body.outPath, layout.window);
        console.log(`[Launcher] Captured 1920x1080 PNG -> ${result.fullOutPath} (${result.bytes} bytes)`);
        sendJson(res, 200, { ok: true, path: result.fullOutPath, bytes: result.bytes });
        return;
      }

      if (req.method === 'POST' && pathname === '/__api/write-png-base64') {
        const body = await readJsonBody(req);
        if (!body.outPath) {
          sendJson(res, 400, { ok: false, error: 'Missing outPath' });
          return;
        }
        const rawPayload = body.dataUrl || body.base64 || body.pngBase64 || body.data || '';
        if (typeof rawPayload !== 'string' || !rawPayload.trim()) {
          sendJson(res, 400, { ok: false, error: 'Missing base64 PNG payload' });
          return;
        }
        const fullOutPath = assertWritableOutputPath(body.outPath);
        const cleanedBase64 = rawPayload.trim().replace(/^data:image\/png;base64,/i, '');
        const pngBuffer = Buffer.from(cleanedBase64, 'base64');
        if (
          pngBuffer.length < 8 ||
          pngBuffer[0] !== 0x89 ||
          pngBuffer[1] !== 0x50 ||
          pngBuffer[2] !== 0x4e ||
          pngBuffer[3] !== 0x47
        ) {
          sendJson(res, 400, { ok: false, error: 'Decoded payload is not a valid PNG binary' });
          return;
        }
        fs.mkdirSync(path.dirname(fullOutPath), { recursive: true });
        fs.writeFileSync(fullOutPath, pngBuffer);
        console.log(
          `[Launcher] Wrote 1920x1080 base64 PNG -> ${fullOutPath} (${pngBuffer.length} bytes)`
        );
        sendJson(res, 200, { ok: true, path: fullOutPath, bytes: pngBuffer.length });
        return;
      }

      if (req.method === 'POST' && pathname === '/__api/write-file') {
        const body = await readJsonBody(req);
        if (!body.outPath) {
          sendJson(res, 400, { ok: false, error: 'Missing outPath' });
          return;
        }
        const fullOutPath = assertWritableOutputPath(body.outPath);
        const text =
          typeof body.content === 'string'
            ? body.content
            : JSON.stringify(body.content, null, 2);
        fs.mkdirSync(path.dirname(fullOutPath), { recursive: true });
        fs.writeFileSync(fullOutPath, text, 'utf8');
        console.log(`[Launcher] Wrote file -> ${fullOutPath}`);
        sendJson(res, 200, { ok: true, path: fullOutPath });
        return;
      }

      if (req.method === 'POST' && pathname === '/__api/log') {
        const body = await readJsonBody(req);
        const lvl = (body.level || 'INFO').toUpperCase();
        const msg = body.message || '';
        if (lvl === 'ERROR') {
          console.error(`[Renderer:${lvl}] ${msg}`, body.data || '');
        } else {
          console.log(`[Renderer:${lvl}] ${msg}`);
        }
        sendJson(res, 200, { ok: true });
        return;
      }

      if (req.method === 'POST' && pathname === '/__api/quit') {
        let body = {};
        try {
          body = await readJsonBody(req);
        } catch (_) {}
        const code = Number(body.code) || 0;
        sendJson(res, 200, { ok: true });
        setImmediate(() => {
          shutdown(code);
        });
        return;
      }

      // Static project file serving (strictly confined to PROJECT_ROOT)
      const relReq = pathname === '/' ? '/electron/index.html' : pathname;
      const safeFull = path.resolve(PROJECT_ROOT, '.' + relReq);
      const relFromRoot = path.relative(PROJECT_ROOT, safeFull);
      if (relFromRoot.startsWith('..') || path.isAbsolute(relFromRoot)) {
        res.writeHead(403);
        res.end('Forbidden');
        return;
      }

      if (!fs.existsSync(safeFull) || fs.statSync(safeFull).isDirectory()) {
        res.writeHead(404);
        res.end(`Not Found: ${pathname}`);
        return;
      }

      const ext = path.extname(safeFull).toLowerCase();
      const mime = MIME_TYPES[ext] || 'application/octet-stream';
      const fileBuf = fs.readFileSync(safeFull);
      res.writeHead(200, {
        'Content-Type': mime,
        'Cache-Control': 'no-store',
        'Content-Length': fileBuf.length,
      });
      res.end(fileBuf);
    } catch (err) {
      console.error('[Launcher] HTTP error:', err);
      if (!res.headersSent) {
        sendJson(res, 500, { ok: false, error: err?.message || String(err) });
      }
    }
  });

  await new Promise((resolve, reject) => {
    server.on('error', reject);
    server.listen(0, '127.0.0.1', () => resolve());
  });

  const httpPort = server.address().port;
  const appUrl = `http://127.0.0.1:${httpPort}/electron/index.html`;
  const layout = JSON.parse(fs.readFileSync(path.join(PROJECT_ROOT, 'layout.json'), 'utf8'));
  const winW = (layout.window && layout.window.width) || 1920;
  const winH = (layout.window && layout.window.height) || 1080;

  const browserArgs = isAutomated
    ? [
        '--headless=new',
        `--user-data-dir=${userDataDir}`,
        `--window-size=${winW},${winH}`,
        '--force-device-scale-factor=1',
        `--remote-debugging-port=${cdpPort}`,
        '--remote-allow-origins=*',
        '--enable-webgl',
        '--use-gl=angle',
        '--use-angle=d3d11',
        '--ignore-gpu-blocklist',
        '--disable-background-timer-throttling',
        '--disable-renderer-backgrounding',
        '--disable-backgrounding-occluded-windows',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-extensions',
        '--mute-audio',
        appUrl,
      ]
    : [
        `--app=${appUrl}`,
        `--user-data-dir=${userDataDir}`,
        `--window-size=${winW},${winH}`,
        '--force-device-scale-factor=1',
        `--remote-debugging-port=${cdpPort}`,
        '--remote-allow-origins=*',
        '--enable-webgl',
        '--ignore-gpu-blocklist',
        '--no-first-run',
        '--no-default-browser-check',
        '--disable-extensions',
      ];

  console.log(
    `[Launcher] Starting "${APP_WINDOW_TITLE}" (${isAutomated ? 'Automated WebGL2 Harness' : 'Interactive Desktop App'}) via ${path.basename(browserBin)} on ${appUrl}`
  );

  browserProc = spawn(browserBin, browserArgs, {
    cwd: PROJECT_ROOT,
    stdio: 'ignore',
    windowsHide: isAutomated,
  });

  browserProc.on('error', (err) => {
    console.error('[Launcher] Failed to launch browser process:', err);
    shutdown(1);
  });

  browserProc.on('exit', (code) => {
    if (shuttingDown) return;
    if (isAutomated) {
      // On Windows, Edge/Chrome launcher stubs may exit with code 0 after delegating to child process.
      // Wait for explicit POST /__api/quit unless process crashed before connecting.
      if (code !== 0 && !clientConnected) {
        console.error(`[Launcher] Automated browser exited early with code ${code}`);
        shutdown(code || 1);
      }
    } else {
      // Interactive mode: if direct app process exited (not a stub delegation while CDP is alive), shut down cleanly
      setTimeout(async () => {
        if (shuttingDown) return;
        try {
          const r = await fetch(`http://127.0.0.1:${cdpPort}/json/version`);
          if (r.ok) return; // Browser still running via delegated process
        } catch (_) {}
        shutdown(0);
      }, 600);
    }
  });

  if (isAutomated) {
    // Safety watchdog so headless CLI can never hang indefinitely if renderer crashes
    const safetyTimer = setTimeout(() => {
      console.error('[Launcher] Automated verification watchdog timeout (300s) reached.');
      shutdown(1);
    }, 300000);
    safetyTimer.unref();
  }

  process.on('SIGINT', () => shutdown(0));
  process.on('SIGTERM', () => shutdown(0));
}

main().catch((err) => {
  console.error('[Launcher] Fatal error:', err);
  process.exit(1);
});
