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
  quit: () => ipcRenderer.send('app:quit'),
  displays: () => ipcRenderer.invoke('app:displays'),
  onDisplays: cb => ipcRenderer.on('displays', (_e, v) => cb(v)),
  recStart: ext => ipcRenderer.invoke('rec:start', ext),
  expOpen: () => ipcRenderer.invoke('exp:open'),
  expClose: () => ipcRenderer.invoke('exp:close'),
  recChunk: buf => ipcRenderer.invoke('rec:chunk', buf),
  recEnd: name => ipcRenderer.invoke('rec:end', name),
  recShow: file => ipcRenderer.send('rec:show', file),
  googleSignIn: () => ipcRenderer.invoke('auth:google'),
  cancelSignIn: () => ipcRenderer.send('auth:cancel')
});
