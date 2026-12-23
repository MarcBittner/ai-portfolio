export function parseEvents(buffer: string): { events: unknown[]; rest: string } {
  const parts = buffer.split("\n\n");
  const rest = parts.pop() ?? "";
  return { events: parts.filter((p) => p.startsWith("data: ")).map((p) => JSON.parse(p.slice(6))), rest };
}
