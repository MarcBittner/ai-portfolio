import { contextBridge, ipcRenderer } from "electron";
import type { DeskShell } from "../../web/src/files.ts";

const shell: DeskShell = {
  openFolder: (kind) => ipcRenderer.invoke("open-folder", kind),
  onReleaseChange: (handler) => { ipcRenderer.on("release-changed", (_event, files) => handler(files)); },
};
contextBridge.exposeInMainWorld("desk", shell);
