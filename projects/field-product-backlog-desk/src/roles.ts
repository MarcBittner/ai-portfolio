import { ROLES, type Role } from "./domain.js";

const CUES: Record<Role, [RegExp, number][]> = {
  authorizing_official: [
    [/authoriz(ing|ation)|\baccredit|\bATO\b|authority to (operate|connect)|approval to connect/i, 3],
    [/boundary|data flow|risk acceptance|accept(s|ing)? the risk|security control|our network|leaves the device|audit log|encrypt/i, 2],
  ],
  buyer: [
    [/contract|procure|fiscal|funding|funded|budget|price|cost|licen[sc]|purchase|vendor|renewal|option year/i, 3],
    [/program office|per unit|pilot/i, 1],
  ],
  mission_owner: [
    [/readiness|mission|sortie|schedule to hold|commander|squadron rate|availability rate|backlog of jets|deploy(ment|ing) next/i, 3],
    [/my (team|people|crews|shop|unit)|overnight|across shifts/i, 2],
  ],
  end_user: [
    [/\bI (type|write|have to|need to talk|lose|spend|walk|carry|copy|click|redo|check|cannot|can't)|takes me|my hands|hands are|glove/i, 3],
    [/\bI\b|\bme\b/i, 1],
  ],
};

export interface Guess {
  role: Role;
  matched: string[];
  confident: boolean;
  by: "rules" | "local model";
}

export function classify(text: string): Guess {
  const scored = ROLES.map((role) => {
    let score = 0;
    const matched: string[] = [];
    for (const [re, weight] of CUES[role]) {
      const hit = re.exec(text);
      if (hit) {
        score += weight;
        matched.push(hit[0]);
      }
    }
    return { role, score, matched };
  }).sort((a, b) => b.score - a.score);
  const [first, second] = scored;
  if (!first || first.score === 0) return { role: "end_user", matched: [], confident: false, by: "rules" };
  return { role: first.role, matched: first.matched, confident: first.score - (second?.score ?? 0) >= 2, by: "rules" };
}

/** Uses an Ollama-compatible model on the same machine or network when one is configured, else the rules. */
export async function classifyLocal(text: string, url: string | undefined, model: string, fetcher: typeof fetch = fetch): Promise<Guess> {
  const fallback = classify(text);
  if (!url) return fallback;
  try {
    const res = await fetcher(`${url}/api/generate`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ model, stream: false, prompt: `Who is speaking? Answer with one of ${ROLES.join(", ")}.\n\n${text}` }),
      signal: AbortSignal.timeout(4000),
    });
    const answer = ((await res.json()) as { response?: unknown }).response;
    const role = typeof answer === "string" ? ROLES.find((r) => r === answer.trim().toLowerCase()) : undefined;
    return role ? { role, matched: [], confident: true, by: "local model" } : fallback;
  } catch {
    return fallback;
  }
}
