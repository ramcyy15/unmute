// Electron main process: starts the Python backend, opens the window, owns the global hotkey.
const { app, BrowserWindow, globalShortcut, ipcMain } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const fs = require('fs');

const ROOT = path.resolve(__dirname, '..', '..');
const PORT = Number(process.env.UNMUTE_PORT || 8765);
const HOTKEY = 'CommandOrControl+Shift+Space';

let win = null;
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
      sendToWindow('backend:ready', { port: PORT });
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
    if (!quitting) sendToWindow('backend:exit', { code });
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
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  win.loadFile(path.join(__dirname, '..', 'dist', 'renderer', 'index.html')); // built by `npm run build`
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

app.whenReady().then(() => {
  startBackend();
  createWindow();

  // Push-to-Sign works even while Zoom / Discord has focus.
  const ok = globalShortcut.register(HOTKEY, () => sendToWindow('hotkey:toggle'));
  if (!ok) console.warn(`Could not register global hotkey ${HOTKEY}`);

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
