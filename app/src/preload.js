// The only bridge between the window and Electron: a few events and two calls.
const { contextBridge, ipcRenderer } = require('electron');

const on = (channel) => (callback) => {
  const listener = (_event, payload) => callback(payload);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
};

contextBridge.exposeInMainWorld('unmute', {
  info: () => ipcRenderer.invoke('app:info'),
  restartBackend: () => ipcRenderer.invoke('backend:restart'),
  onBackendReady: on('backend:ready'),
  onBackendExit: on('backend:exit'),
  onBackendLog: on('backend:log'),
  onHotkey: on('hotkey:toggle'),
});
