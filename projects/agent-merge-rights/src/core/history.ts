import type { MergeRequest } from "./rights.ts";

/** Reads `git log --first-parent -m --name-only`. On the main branch one commit there is one merged request. */
export function parseGitLog(text: string): MergeRequest[] {
  const requests: MergeRequest[] = [];
  let current: MergeRequest | null = null;
  for (const raw of text.split(/\r?\n/)) {
    const start = /^commit ([0-9a-f]{7,40})\b/.exec(raw);
    if (start) {
      current = { id: start[1]!.slice(0, 8), title: "", author: "", files: [] };
      requests.push(current);
    } else if (!current || raw.trim() === "") continue;
    else if (raw.startsWith("Author:")) current.author = raw.slice(7).replace(/<.*/, "").trim();
    else if (/^(AuthorDate|CommitDate|Commit|Date|Merge):/.test(raw)) continue;
    else if (raw.startsWith("    ")) current.title ||= raw.trim();
    else current.files.push(raw.trim().replace(/^"(.*)"$/, "$1"));
  }
  return requests.filter((request) => request.files.length > 0);
}
