import type { Result, Work } from "./types";

async function call(url: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(url, { ...init, signal: AbortSignal.timeout(60_000) });
  } catch {
    throw new Error("The checker did not answer. Your work is still here. Try again.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(
      typeof body?.detail === "string"
        ? body.detail
        : "The checker could not finish. Your work is still here. Try again.",
    );
  }
  return response;
}

const post = (url: string, body: unknown) =>
  call(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

const get = async <T,>(url: string): Promise<T> => (await call(url)).json();

export const loadSample = () => get<Work>("/api/sample");
export const loadHotfix = () =>
  get<{ version: Work["versions"][number]; as_of: string }>("/api/sample/hotfix");
export const check = async (work: Work): Promise<Result> =>
  (await post("/api/check", work)).json();
export const approve = async (state: Work, document_id: string) =>
  (await post("/api/approve", { state, document_id })).json() as Promise<{
    text_hash: string;
    version: string;
  }>;
export const releaseNote = async (work: Work): Promise<string> =>
  (await (await post("/api/release-note", work)).json()).text;

async function upload<T>(url: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  return (await call(url, { method: "POST", body: form })).json();
}

export const openSolution = (file: File) =>
  upload<{ files: Record<string, string>; version: string }>("/api/solution", file);
export const openGuide = (file: File) =>
  upload<{ title: string; text: string }>("/api/document", file);

export async function download(url: string, body: unknown): Promise<void> {
  const response = await post(url, body);
  const name = /filename="([^"]+)"/.exec(response.headers.get("Content-Disposition") ?? "");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(await response.blob());
  link.download = name?.[1] ?? "download.docx";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 10_000);
}
