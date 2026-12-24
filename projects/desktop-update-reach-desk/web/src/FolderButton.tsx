import { useRef } from "react";
import type { ReleaseFile } from "./core/types.ts";
import { readFolder } from "./files.ts";

interface Props {
  kind: "release" | "bridge";
  label: string;
  onFiles: (path: string, files: ReleaseFile[]) => void;
  onError: (message: string) => void;
}

export function FolderButton({ kind, label, onFiles, onError }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const take = async (read: Promise<{ path: string; files: ReleaseFile[] } | null>) => {
    try {
      const found = await read;
      if (found) onFiles(found.path, found.files);
    } catch (error) {
      onError((error as Error).message);
    }
  };
  return (
    <>
      <button type="button" onClick={() => (window.desk ? void take(window.desk.openFolder(kind)) : input.current?.click())}>{label}</button>
      <input ref={input} type="file" hidden multiple aria-label={label} {...{ webkitdirectory: "" }}
        onChange={(e) => {
          const { files } = e.target;
          if (files?.length) void take(readFolder(files)).finally(() => { if (input.current) input.current.value = ""; });
        }} />
    </>
  );
}
