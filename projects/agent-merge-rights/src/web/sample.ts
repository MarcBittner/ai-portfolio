import type { MergeRequest } from "../core/rights.ts";
import type { Files } from "../engine/types.ts";
import pipeline from "../../sample/.gitlab-ci.yml?raw";
import history from "../../sample/history.json";

const PREFIX = "../../sample/";
const raw = import.meta.glob<string>(["../../sample/**/*", "!../../sample/history.json"], { query: "?raw", import: "default", eager: true });

export const sampleFiles: Files = { ...Object.fromEntries(Object.entries(raw).map(([path, text]) => [path.slice(PREFIX.length), text])), ".gitlab-ci.yml": pipeline };
export const sampleHistory: MergeRequest[] = history.requests;
export const agentShare = sampleHistory.filter((request) => request.author === "coding-agent").length;

export const historyAsLog = (): string =>
  sampleHistory.map((request, index) => `commit ${(index + 0xabc0000).toString(16).padStart(40, "0")}\nAuthor: ${request.author} <${request.author}@example.test>\n\n    ${request.title}\n\n${request.files.join("\n")}\n`).join("\n");
