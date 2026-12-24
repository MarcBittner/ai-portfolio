import { strToU8, unzipSync, zipSync } from "fflate";
import { writeCiTest } from "../ci-test.ts";
import { isRelevant, stripRoot } from "../core/load.ts";
import { fixesSql, writeNote } from "../core/note.ts";
import type { Message, Port } from "../supervise.ts";
import type { Files, Result } from "../core/types.ts";

export function openWorker(): Port {
  const worker = new Worker(new URL("../worker.ts", import.meta.url), { type: "module" });
  return {
    send: (job) => worker.postMessage(job),
    listen: (message, ended) => {
      worker.onmessage = (event: MessageEvent<Message>) => message(event.data);
      worker.onerror = (event) => ended(`Postgres stopped working: ${event.message}`);
    },
    stop: () => worker.terminate(),
  };
}

const TOO_BIG = 2_000_000;

async function fromList(list: { path: string; file: File }[]): Promise<Files> {
  const [only] = list;
  if (list.length === 1 && only?.path.endsWith(".zip")) {
    const packed = unzipSync(new Uint8Array(await only.file.arrayBuffer()), { filter: (entry) => isRelevant(entry.name) && entry.originalSize < TOO_BIG });
    const text = new TextDecoder();
    return stripRoot(Object.fromEntries(Object.entries(packed).map(([name, bytes]) => [name, text.decode(bytes)])));
  }
  const wanted = list.filter(({ path, file }) => isRelevant(path) && file.size < TOO_BIG);
  return stripRoot(Object.fromEntries(await Promise.all(wanted.map(async ({ path, file }) => [path, await file.text()] as const))));
}

export const fromPicker = (list: FileList): Promise<Files> => fromList([...list].map((file) => ({ path: file.webkitRelativePath || file.name, file })));

export async function fromDrop(data: DataTransfer): Promise<Files> {
  const found: { path: string; file: File }[] = [];
  const walk = async (entry: FileSystemEntry): Promise<void> => {
    const path = entry.fullPath.slice(1);
    if (entry.isFile) return void found.push({ path, file: await new Promise<File>((ok, no) => (entry as FileSystemFileEntry).file(ok, no)) });
    if (!isRelevant(`${path}/x.ts`)) return;
    const reader = (entry as FileSystemDirectoryEntry).createReader();
    for (;;) { // a reader hands out at most a hundred entries at a time
      const some = await new Promise<FileSystemEntry[]>((ok, no) => reader.readEntries(ok, no));
      if (!some.length) return;
      await Promise.all(some.map(walk));
    }
  };
  const entries = [...data.items].map((item) => item.webkitGetAsEntry()).filter((entry) => entry !== null);
  await Promise.all(entries.map(walk));
  return fromList(found);
}

export function download(result: Result, fixed: string[], code: Files): void {
  const pack = {
    "risk-note.md": writeNote(result, fixed), "tenant-fixes.sql": fixesSql(result), "tenant-isolation.test.mjs": writeCiTest(result),
    ...Object.fromEntries(Object.entries(code).map(([name, text]) => [`changed-files/${name}`, text])),
  };
  const zip = zipSync(Object.fromEntries(Object.entries(pack).map(([name, text]) => [name, strToU8(text)])));
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([zip], { type: "application/zip" }));
  link.download = "takeover-review.zip";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
