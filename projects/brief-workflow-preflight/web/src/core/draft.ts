const NUMBER = /\d[\d,.]*\d%?|\d%/g;
const plain = (n: string) => n.replace(/[,%]/g, "").replace(/\.$/, "");

/** Why a model's draft cannot be used, or an empty string when it can. */
export function draftProblem(text: string, prompt: string): string {
  if (!text.trim()) return "the reply was empty";
  const given = new Set((prompt.match(NUMBER) ?? []).map(plain));
  const invented = (text.match(NUMBER) ?? []).filter((n) => !given.has(plain(n)));
  if (invented.length) return `it used a figure that is not in the prompt (${invented[0]})`;
  const placeholders = (text.match(/\[[A-Za-z][^\][\n]{1,40}\]/g) ?? []).filter((p) => !prompt.includes(p));
  if (placeholders.length) return `it changed a placeholder (${placeholders[0]}), so the real name could not be put back`;
  return "";
}

/** A draft made only of lines from the prompt, for when no model answers. */
export function plainDraft(prompt: string): string {
  const lines = new Map(
    prompt.split("\n").flatMap((l) => {
      const m = /^([A-Z][\w ]{1,30}): (.+)$/.exec(l.trim());
      return m ? [[m[1].toLowerCase(), m[2]] as const] : [];
    }),
  );
  const get = (...names: string[]) => names.map((n) => lines.get(n)).find(Boolean);
  const past = /"line":"([^"]+)"/.exec(prompt)?.[1];
  const ideas = [
    [get("product", "product name"), get("key message", "message")].filter(Boolean).join(": "),
    past && `Build on the earlier line "${past}".`,
    get("audience") && `Speak to ${get("audience")}${get("languages") ? `, in ${get("languages")}` : ""}.`,
  ].filter(Boolean);
  if (!ideas.length) return `Plain draft from the request: ${prompt.trim().slice(0, 200)}`;
  return ideas.map((idea, i) => `${i + 1}) ${idea}`).join("\n");
}
