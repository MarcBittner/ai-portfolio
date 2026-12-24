import { isReleaseFile } from "./core/release.ts";
import type { ReleaseFile } from "./core/types.ts";

/** Present only when the page runs inside the Electron shell in desktop/. */
export interface DeskShell {
  openFolder(kind: "release" | "bridge"): Promise<{ path: string; files: ReleaseFile[] } | null>;
  onReleaseChange(handler: (files: ReleaseFile[]) => void): void;
}

declare global {
  interface Window {
    desk?: DeskShell;
  }
}

const LIMIT = 1024 ** 3;

export async function readFolder(list: FileList): Promise<{ path: string; files: ReleaseFile[] }> {
  const wanted = [...list].filter((f) => isReleaseFile(f.webkitRelativePath || f.name));
  const large = wanted.find((f) => f.size > LIMIT);
  if (large) throw new Error(`${large.name} is over 1 GB. A browser tab cannot check it; use the command line version.`);
  const files: ReleaseFile[] = [];
  for (const f of wanted) files.push({ name: f.webkitRelativePath || f.name, bytes: new Uint8Array(await f.arrayBuffer()) });
  return { path: list[0]?.webkitRelativePath.split("/")[0] || "chosen files", files };
}

export function save(name: string, text: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([text], { type: "text/plain" }));
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
