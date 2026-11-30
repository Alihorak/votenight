const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('votenight', {
  desktop: true,
  toggleBoard: () => ipcRenderer.invoke('board:toggle'),
  isBoardOpen: () => ipcRenderer.invoke('board:isOpen'),
  onBoard: cb => ipcRenderer.on('board', (_e, v) => cb(v)),
  version: () => ipcRenderer.invoke('app:version'),
  lastUpdate: () => ipcRenderer.invoke('update:last'),
  onUpdate: cb => ipcRenderer.on('update', (_e, v) => cb(v)),
  checkUpdates: () => ipcRenderer.send('update:check'),
  installUpdate: () => ipcRenderer.send('update:install'),
  quit: () => ipcRenderer.send('app:quit')
});
