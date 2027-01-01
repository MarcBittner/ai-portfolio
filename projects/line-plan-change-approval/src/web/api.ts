import type { View } from "../server/view";

const visit = Array.from(crypto.getRandomValues(new Uint8Array(16)), (b) => b.toString(16).padStart(2, "0")).join("");

export async function get<T>(path: string): Promise<T> {
  const res = await fetch(path, { headers: { "x-session": visit } });
  if (!res.ok) throw new Error("The program did not answer. Reload the page.");
  return res.json();
}

export async function post(path: string, body: object = {}): Promise<{ view: View | null; error: string | null }> {
  try {
    const res = await fetch(path, { method: "POST", headers: { "x-session": visit }, body: JSON.stringify(body) });
    const data = await res.json();
    return res.ok ? { view: data, error: null } : { view: data.view ?? null, error: data.error };
  } catch {
    return { view: null, error: "The program did not answer. Try again." };
  }
}
