// Douze Punkte Simulator desktop – control window + scoreboard window on the second monitor, with automatic updates
const { app, BrowserWindow, screen, Menu, ipcMain, shell, dialog } = require('electron');
const path = require('path');
const fs = require('fs');
const os = require('os');

let autoUpdater = null;
try { autoUpdater = require('electron-updater').autoUpdater; } catch (e) { autoUpdater = null; }

const PAGE = path.join(__dirname, 'app', 'index.html');
const PRELOAD = path.join(__dirname, 'preload.js');
const ICON = path.join(__dirname, 'app', 'icon.png');
let ctl = null, board = null, lastUpdate = null;

// keep the saved contests and settings of installs made under the old name (VoteNight)
app.setPath('userData', path.join(app.getPath('appData'), 'VoteNight'));

if (!app.requestSingleInstanceLock()) { app.quit(); }
app.on('second-instance', () => { if (ctl) { if (ctl.isMinimized()) ctl.restore(); ctl.focus(); } });

const send = (ch, v) => { if (ctl && !ctl.isDestroyed()) ctl.webContents.send(ch, v); };
const web = { preload: PRELOAD, contextIsolation: true, sandbox: true, nodeIntegration: false };

function guard(win) {
  // links open in the real browser, never inside the app
  win.webContents.setWindowOpenHandler(({ url }) => { if (/^https?:/i.test(url)) shell.openExternal(url); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e, url) => { if (!url.startsWith('file:')) { e.preventDefault(); if (/^https?:/i.test(url)) shell.openExternal(url); } });
}

function createControl() {
  ctl = new BrowserWindow({ width: 1440, height: 900, minWidth: 900, minHeight: 600, backgroundColor: '#06072a', title: 'Douze Punkte Simulator', icon: ICON, show: false, webPreferences: web });
  guard(ctl);
  ctl.loadFile(PAGE);
  ctl.once('ready-to-show', () => { ctl.maximize(); ctl.show(); });
  ctl.on('closed', () => { ctl = null; if (board && !board.isDestroyed()) board.close(); });
}

function otherDisplay() {
  const all = screen.getAllDisplays();
  const here = ctl ? screen.getDisplayMatching(ctl.getBounds()) : screen.getPrimaryDisplay();
  return all.find(d => d.id !== here.id) || null;
}

function openBoard() {
  if (board && !board.isDestroyed()) { board.focus(); return; }
  const d = otherDisplay();
  const opts = { backgroundColor: '#06072a', title: 'Douze Punkte Simulator – Scoreboard', icon: ICON, show: false, autoHideMenuBar: true, webPreferences: web };
  if (d) Object.assign(opts, { x: d.bounds.x, y: d.bounds.y, width: d.bounds.width, height: d.bounds.height, frame: false });
  else Object.assign(opts, { width: 1280, height: 760 });
  board = new BrowserWindow(opts);
  board.setMenuBarVisibility(false);
  guard(board);
  board.loadFile(PAGE, { hash: 'board' });
  board.once('ready-to-show', () => { board.show(); if (d) board.setFullScreen(true); });
  board.on('closed', () => { board = null; send('board', false); });
  send('board', true);
}
function closeBoard() { if (board && !board.isDestroyed()) board.close(); }
function toggleBoard() { if (board && !board.isDestroyed()) closeBoard(); else openBoard(); }

/* ---------- updates ---------- */
const updatesConfigured = () => app.isPackaged && fs.existsSync(path.join(process.resourcesPath, 'app-update.yml'));
function report(o) { lastUpdate = o; send('update', o); }
function checkUpdates(manual) {
  if (!autoUpdater || !updatesConfigured()) { report({ state: 'off' }); if (manual) dialog.showMessageBox(ctl, { type: 'info', message: 'Automatic updates are not set up in this version yet.', buttons: ['OK'] }); return; }
  report({ state: 'checking' });
  autoUpdater.checkForUpdates().catch(e => report({ state: 'error', msg: String(e && e.message || e) }));
}
function setupUpdater() {
  if (!autoUpdater || !updatesConfigured()) return;
  autoUpdater.autoDownload = true;
  autoUpdater.autoInstallOnAppQuit = true;
  autoUpdater.on('update-available', i => report({ state: 'downloading', version: i.version }));
  autoUpdater.on('update-not-available', () => report({ state: 'latest' }));
  autoUpdater.on('download-progress', p => report({ state: 'downloading', version: lastUpdate && lastUpdate.version, percent: Math.round(p.percent || 0) }));
  autoUpdater.on('update-downloaded', i => report({ state: 'ready', version: i.version }));
  autoUpdater.on('error', e => report({ state: 'error', msg: String(e && e.message || e) }));
  setTimeout(() => checkUpdates(false), 5000);
  setInterval(() => checkUpdates(false), 3 * 3600 * 1000);
}

/* ---------- video export: a hidden Full HD scoreboard window that is recorded while the show runs ---------- */
let exp = null;
ipcMain.handle('exp:open', () => new Promise(res => {
  if (exp && !exp.isDestroyed()) { res(true); return; }
  // rendered off screen at 960×540 with a scale factor of 2 = exactly 1920×1080 pixels, so it also works on small or scaled screens
  exp = new BrowserWindow({ show: false, frame: false, width: 960, height: 540, useContentSize: true, backgroundColor: '#06072a', webPreferences: Object.assign({}, web, { backgroundThrottling: false, offscreen: { deviceScaleFactor: 2 } }) });
  exp.webContents.setFrameRate(60);
  guard(exp);
  exp.on('closed', () => { exp = null; });
  exp.webContents.once('did-finish-load', () => setTimeout(() => res(true), 1200));
  exp.loadFile(PAGE, { hash: 'board' });
}));
ipcMain.handle('exp:close', () => { if (exp && !exp.isDestroyed()) exp.close(); exp = null; return true; });

/* ---------- recording the scoreboard window (only offered with two screens) ---------- */
let rec = null; // { tmp, fd, ext }
ipcMain.handle('app:displays', () => screen.getAllDisplays().length);
ipcMain.handle('rec:start', (_e, ext) => {
  if (rec) return true;
  ext = ext === 'mp4' ? 'mp4' : 'webm';
  const tmp = path.join(os.tmpdir(), 'douzepunkte-rec-' + Date.now() + '.' + ext);
  rec = { tmp, ws: fs.createWriteStream(tmp), ext }; // written in the background so the recording never stalls the app
  return true;
});
ipcMain.handle('rec:chunk', (_e, buf) => { if (rec && buf) rec.ws.write(Buffer.from(buf)); return true; });
ipcMain.handle('rec:end', async (_e, name) => {
  if (!rec) return null;
  const { tmp, ws, ext } = rec; rec = null; await new Promise(r => ws.end(r));
  const stamp = new Date().toISOString().slice(0, 16).replace('T', ' ').replace(':', '-');
  const safe = String(name || 'Scoreboard').replace(/[\\/:*?"<>|]+/g, ' ').trim().slice(0, 60) || 'Scoreboard';
  const r = await dialog.showSaveDialog(ctl, { title: 'Save the scoreboard recording', defaultPath: path.join(app.getPath('videos'), `Douze Punkte - ${safe} - ${stamp}.${ext}`), filters: [ext === 'mp4' ? { name: 'MP4 video', extensions: ['mp4'] } : { name: 'WebM video', extensions: ['webm'] }] });
  if (r.canceled || !r.filePath) { fs.rmSync(tmp, { force: true }); return null; }
  try { fs.renameSync(tmp, r.filePath); } catch (e) { fs.copyFileSync(tmp, r.filePath); fs.rmSync(tmp, { force: true }); }
  return r.filePath;
});
ipcMain.on('rec:show', (_e, f) => { if (f) shell.showItemInFolder(f); });

/* ---------- profile: Google sign-in in the real browser (Google does not allow it inside apps) ---------- */
// the client secret is added when the installer is built (GitHub secret GOOGLE_DESKTOP_SECRET -> app/gauth.json)
const GOOGLE_DESKTOP = { id: '512127773800-npoo87i6np9k2g6dennsr8smkmqm674r.apps.googleusercontent.com', secret: (() => { try { return require('./app/gauth.json').secret || ''; } catch (e) { return ''; } })() };
let authSrv = null;
ipcMain.handle('auth:google', () => new Promise((resolve) => {
  const http = require('http'), crypto = require('crypto');
  if (authSrv) { try { authSrv.close(); } catch (e) {} authSrv = null; }
  const b64 = b => b.toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  const verifier = b64(crypto.randomBytes(32)), state = b64(crypto.randomBytes(16));
  const challenge = b64(crypto.createHash('sha256').update(verifier).digest());
  let done = false, timer = null, redirect = '';
  const finish = v => { if (done) return; done = true; clearTimeout(timer); setTimeout(() => { try { srv.close(); } catch (e) {} if (authSrv === srv) authSrv = null; }, 500); if (ctl && !ctl.isDestroyed()) { if (ctl.isMinimized()) ctl.restore(); ctl.show(); ctl.focus(); } resolve(v); };
  const page = (title, text) => `<!doctype html><meta charset="utf-8"><title>${title}</title><body style="font-family:system-ui,sans-serif;background:#12103a;color:#fff;display:grid;place-items:center;height:100vh;margin:0;text-align:center"><div><div style="font-size:54px;font-weight:800;color:#ffb400">12</div><h1 style="font-size:24px">${title}</h1><p style="opacity:.8">${text}</p></div>`;
  const srv = http.createServer(async (req, res) => {
    const u = new URL(req.url, 'http://127.0.0.1');
    if (u.pathname !== '/') { res.writeHead(404); res.end(); return; }
    const code = u.searchParams.get('code');
    if (u.searchParams.get('state') !== state || !code) {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(page('Sign-in cancelled', 'You can close this tab and go back to Douze Punkte Simulator.'));
      finish({ error: u.searchParams.get('error') || 'cancelled' }); return;
    }
    try {
      const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams({ code, client_id: GOOGLE_DESKTOP.id, client_secret: GOOGLE_DESKTOP.secret, redirect_uri: redirect, grant_type: 'authorization_code', code_verifier: verifier }) });
      const j = await r.json();
      if (!j.id_token) throw new Error(j.error_description || j.error || 'no token');
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(page('You are signed in', 'You can close this tab and go back to Douze Punkte Simulator.'));
      finish({ idToken: j.id_token });
    } catch (e) {
      res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' }); res.end(page('Sign-in failed', 'Please go back to Douze Punkte Simulator and try again.'));
      finish({ error: String(e.message || e) });
    }
  });
  authSrv = srv;
  srv.on('error', e => finish({ error: String(e.message || e) }));
  srv.listen(0, '127.0.0.1', () => {
    redirect = 'http://127.0.0.1:' + srv.address().port;
    const q = new URLSearchParams({ client_id: GOOGLE_DESKTOP.id, redirect_uri: redirect, response_type: 'code', scope: 'openid email profile', code_challenge: challenge, code_challenge_method: 'S256', state, prompt: 'select_account' });
    shell.openExternal('https://accounts.google.com/o/oauth2/v2/auth?' + q);
    timer = setTimeout(() => finish({ error: 'timeout' }), 5 * 60 * 1000);
  });
}));
ipcMain.on('auth:cancel', () => { if (authSrv) { try { authSrv.close(); } catch (e) {} authSrv = null; } });

ipcMain.handle('board:toggle', () => { toggleBoard(); return !!board; });
ipcMain.handle('board:isOpen', () => !!(board && !board.isDestroyed()));
ipcMain.handle('app:version', () => app.getVersion());
ipcMain.handle('update:last', () => lastUpdate);
ipcMain.on('update:check', () => checkUpdates(true));
ipcMain.on('app:quit', () => app.quit());
ipcMain.on('update:install', () => { if (autoUpdater && lastUpdate && lastUpdate.state === 'ready') { setImmediate(() => autoUpdater.quitAndInstall(false, true)); } });

function buildMenu() {
  const tpl = [
    { label: 'File', submenu: [{ role: 'quit', label: 'Exit' }] },
    { label: 'Scoreboard', submenu: [
      { label: 'Open Scoreboard window', accelerator: 'CmdOrCtrl+Shift+B', click: openBoard },
      { label: 'Close Scoreboard window', accelerator: 'CmdOrCtrl+Shift+W', click: closeBoard }] },
    { label: 'View', submenu: [
      { role: 'resetZoom', label: 'Actual size' }, { role: 'zoomIn', label: 'Zoom in' }, { role: 'zoomOut', label: 'Zoom out' },
      { type: 'separator' }, { role: 'togglefullscreen', label: 'Full screen' }, { role: 'toggleDevTools', label: 'Toggle developer tools' }] },
    { label: 'Help', submenu: [
      { label: 'Check for updates', click: () => checkUpdates(true) },
      { label: 'About Douze Punkte Simulator', click: () => dialog.showMessageBox(ctl, { type: 'info', title: 'About Douze Punkte Simulator', message: 'Douze Punkte Simulator ' + app.getVersion(), detail: 'A scoreboard for song-contest style voting shows.\nSample contest data: Wikipedia contributors, CC BY-SA 4.0.\nFlag images: the supplied flag set (rectangle, square, circle). Fonts: Outfit, Syne, Exo 2 (SIL OFL).\nCountry photos: Wikimedia Commons contributors – author and licence are shown on each photo.', buttons: ['OK'] }) }] }
  ];
  Menu.setApplicationMenu(Menu.buildFromTemplate(tpl));
}

app.whenReady().then(() => {
  buildMenu();
  // the control window asks to record: hand it the scoreboard window as the picture and the app's own sound
  const { session } = require('electron');
  session.defaultSession.setDisplayMediaRequestHandler((req, cb) => {
    const src = exp && !exp.isDestroyed() ? exp : board;
    if (!ctl || !src || src.isDestroyed() || req.frame !== ctl.webContents.mainFrame) { cb(null); return; }
    try { cb({ video: src.webContents.mainFrame, audio: ctl.webContents.mainFrame, enableLocalEcho: true }); } catch (e) { cb(null); }
  });
  createControl();
  setupUpdater();
  screen.on('display-added', () => send('displays', screen.getAllDisplays().length));
  screen.on('display-removed', () => send('displays', screen.getAllDisplays().length));
});
app.on('window-all-closed', () => app.quit());
