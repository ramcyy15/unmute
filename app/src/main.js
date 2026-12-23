// Electron main process: starts the Python backend, opens the window, owns the global hotkey.
const { app, BrowserWindow, globalShortcut, ipcMain, screen, shell } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const ROOT = path.resolve(__dirname, '..', '..');
const PORT = Number(process.env.UNMUTE_PORT || 8765);
const HOTKEY = 'CommandOrControl+Shift+Space';

let win = null;
let overlay = null;         // floating mini view, shown while Unmute is in the background
let overlayEnabled = false; // the renderer turns it on once the main screens are open
let backend = null;
let backendReady = false;
let quitting = false;

function pythonPath() {
  const venv = path.join(ROOT, '.venv', 'Scripts', 'python.exe');
  return fs.existsSync(venv) ? venv : 'python';
}

function sendToWindow(channel, payload) {
  if (win && !win.isDestroyed()) win.webContents.send(channel, payload);
}

// Backend lifecycle events go to both windows (each keeps its own connection).
function sendToAll(channel, payload) {
  for (const w of [win, overlay]) if (w && !w.isDestroyed()) w.webContents.send(channel, payload);
}

const RENDERER = path.join(__dirname, '..', 'dist', 'renderer', 'index.html'); // built by `npm run build`
const WEB_PREFERENCES = {
  preload: path.join(__dirname, 'preload.js'),
  contextIsolation: true,
  nodeIntegration: false,
  sandbox: true,
};

function startBackend() {
  const script = path.join(ROOT, 'backend', 'scripts', 'server.py');
  backend = spawn(pythonPath(), ['-u', script, '--port', String(PORT)], {
    cwd: ROOT,
    env: { ...process.env, PYTHONUNBUFFERED: '1', GLOG_minloglevel: '2' },
    windowsHide: true,
  });
  backend.stdout.on('data', (buf) => {
    const text = buf.toString();
    process.stdout.write(`[backend] ${text}`);
    if (!backendReady && text.includes('UNMUTE_READY')) {
      backendReady = true;
      sendToAll('backend:ready', { port: PORT });
    }
  });
  backend.stderr.on('data', (buf) => {
    const text = buf.toString();
    // MediaPipe prints a lot of harmless INFO/WARNING lines on stderr.
    if (/Traceback|Error|Exception/.test(text)) sendToWindow('backend:log', text);
    process.stderr.write(`[backend] ${text}`);
  });
  backend.on('exit', (code) => {
    backendReady = false;
    backend = null;
    if (!quitting) sendToAll('backend:exit', { code });
  });
}

function stopBackend() {
  if (backend) {
    backend.kill();
    backend = null;
  }
}

function createWindow() {
  win = new BrowserWindow({
    width: 1280,
    height: 800,
    minWidth: 980,
    minHeight: 640,
    backgroundColor: '#F7F7F5',
    title: 'Unmute',
    autoHideMenuBar: true,
    webPreferences: WEB_PREFERENCES,
  });
  win.loadFile(RENDERER);
  for (const event of ['blur', 'focus', 'minimize', 'restore', 'show', 'hide']) win.on(event, updateOverlay);
  win.on('closed', () => {
    win = null;
    app.quit(); // the mini view alone would keep the app running
  });
  // Show renderer warnings/errors in the terminal (helps when the window is blank).
  win.webContents.on('console-message', (event) => {
    if (event.level === 'warning' || event.level === 'error') console.log(`[renderer ${event.level}] ${event.message}`);
  });
  win.webContents.on('did-fail-load', (_e, code, desc, url) => console.log(`[renderer] failed to load ${url}: ${desc} (${code})`));
  win.webContents.on('did-finish-load', () => {
    console.log('[renderer] loaded');
    if (backendReady) sendToWindow('backend:ready', { port: PORT });
  });
}

// Small always-on-top card (bottom right) with signing state, current signs and the last sentence,
// so the user does not have to switch away from the call to see what Unmute understood.
function createOverlay() {
  const W = 420, H = 150;
  const area = screen.getPrimaryDisplay().workArea;
  overlay = new BrowserWindow({
    width: W, height: H,
    x: area.x + area.width - W - 12, y: area.y + area.height - H - 12,
    frame: false, transparent: true, resizable: false, maximizable: false, minimizable: false,
    fullscreenable: false, skipTaskbar: true, show: false, hasShadow: false, alwaysOnTop: true,
    title: 'Unmute mini view',
    webPreferences: WEB_PREFERENCES,
  });
  overlay.setAlwaysOnTop(true, 'screen-saver'); // stay above full-screen calls too
  overlay.loadFile(RENDERER, { hash: 'overlay' });
  overlay.on('closed', () => { overlay = null; });
}

function updateOverlay() {
  if (!overlay || overlay.isDestroyed() || !win || win.isDestroyed()) return;
  const away = win.isMinimized() || !win.isVisible() || !win.isFocused();
  const overlayFocused = overlay.isFocused();
  if (overlayEnabled && (away || overlayFocused)) {
    if (!overlay.isVisible()) overlay.showInactive();
  } else if (overlay.isVisible()) {
    overlay.hide();
  }
}

app.whenReady().then(() => {
  startBackend();
  createWindow();
  createOverlay();

  ipcMain.handle('overlay:set-enabled', (_event, enabled) => {
    overlayEnabled = !!enabled;
    updateOverlay();
  });
  ipcMain.handle('overlay:show-main', () => {
    if (!win || win.isDestroyed()) return;
    if (win.isMinimized()) win.restore();
    win.show();
    win.focus();
  });

  // Push-to-Sign works even while Zoom / Discord has focus.
  const ok = globalShortcut.register(HOTKEY, () => sendToWindow('hotkey:toggle'));
  if (!ok) console.warn(`Could not register global hotkey ${HOTKEY}`);

  // Download pages in the setup checklist open in the user's browser (https only).
  ipcMain.handle('app:open-external', (_event, url) => {
    if (typeof url === 'string' && /^https:\/\/[^\s]+$/.test(url)) return shell.openExternal(url);
  });
  ipcMain.handle('app:info', () => ({ port: PORT, hotkey: HOTKEY, ready: backendReady }));
  ipcMain.handle('backend:restart', () => {
    stopBackend();
    backendReady = false;
    startBackend();
  });
});

app.on('before-quit', () => {
  quitting = true;
  globalShortcut.unregisterAll();
  stopBackend();
});

app.on('window-all-closed', () => app.quit());
