// The only bridge between the window and Electron: a few events and a few calls.
const { contextBridge, ipcRenderer } = require('electron');

const on = (channel) => (callback) => {
  const listener = (_event, payload) => callback(payload);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
};

contextBridge.exposeInMainWorld('unmute', {
  info: () => ipcRenderer.invoke('app:info'),
  restartBackend: () => ipcRenderer.invoke('backend:restart'),
  openExternal: (url) => ipcRenderer.invoke('app:open-external', url),
  setOverlay: (enabled) => ipcRenderer.invoke('overlay:set-enabled', enabled),
  showMain: () => ipcRenderer.invoke('overlay:show-main'),
  onBackendReady: on('backend:ready'),
  onBackendExit: on('backend:exit'),
  onBackendLog: on('backend:log'),
  onHotkey: on('hotkey:toggle'),
});
