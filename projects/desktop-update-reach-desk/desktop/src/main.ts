import { type FSWatcher, watch } from "node:fs";
import { readdir, readFile } from "node:fs/promises";
import { extname, join, resolve, sep } from "node:path";
import { app, BrowserWindow, dialog, ipcMain, protocol } from "electron";
import { isReleaseFile } from "../../web/src/core/release.ts";

const PAGE = resolve(__dirname, "../../web/dist");
const TYPES: Record<string, string> = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json" };

// A page loaded from file:// may not fetch its own samples, so the page gets a scheme of its own.
protocol.registerSchemesAsPrivileged([{ scheme: "desk", privileges: { standard: true, secure: true, supportFetchAPI: true } }]);

async function serve(request: Request): Promise<Response> {
  const path = resolve(PAGE, `.${decodeURIComponent(new URL(request.url).pathname).replace(/\/$/, "/index.html")}`);
  if (!path.startsWith(PAGE + sep)) return new Response(null, { status: 404 });
  try {
    return new Response(new Uint8Array(await readFile(path)), { headers: { "content-type": TYPES[extname(path)] ?? "application/octet-stream" } });
  } catch {
    return new Response(null, { status: 404 });
  }
}

async function readFolder(folder: string) {
  const names = (await readdir(folder, { recursive: true })).map((n) => n.split(sep).join("/")).filter(isReleaseFile);
  return Promise.all(names.map(async (name) => ({ name, bytes: new Uint8Array(await readFile(join(folder, name))) })));
}

let watcher: FSWatcher | null = null;

function follow(folder: string, window: BrowserWindow) {
  watcher?.close();
  let timer: NodeJS.Timeout | undefined;
  watcher = watch(folder, { recursive: true }, (_event, name) => {
    if (!name || !isReleaseFile(name.split(sep).join("/"))) return;
    clearTimeout(timer);
    // A build writes its files over several seconds. Reading them halfway would report faults that are not there.
    timer = setTimeout(() => {
      readFolder(folder).then((files) => { if (!window.isDestroyed()) window.webContents.send("release-changed", files); }, () => {});
    }, 1500);
  });
  watcher.on("error", () => watcher?.close());
}

app.whenReady().then(() => {
  protocol.handle("desk", serve);
  const window = new BrowserWindow({ width: 1360, height: 960, webPreferences: { preload: join(__dirname, "preload.js") } });
  window.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
  window.webContents.on("will-navigate", (event) => event.preventDefault());
  ipcMain.handle("open-folder", async (_event, kind: unknown) => {
    const { filePaths } = await dialog.showOpenDialog(window, { properties: ["openDirectory"] });
    const folder = filePaths[0];
    if (!folder) return null;
    const files = await readFolder(folder);
    if (kind === "release") follow(folder, window);
    return { path: folder, files };
  });
  void window.loadURL("desk://app/");
});

app.on("window-all-closed", () => { watcher?.close(); app.quit(); });
