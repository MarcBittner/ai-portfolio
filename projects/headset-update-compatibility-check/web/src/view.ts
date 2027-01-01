/** JSON spread over lines; anything else is shown as it came. */
export function pretty(text: string): string {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

export function meaning(status: number): string {
  const known: Record<number, string> = {
    200: 'OK: accepted and stored',
    400: 'Bad Request: refused, the server cannot use it',
    409: 'Conflict: refused, it clashes with what is stored',
    422: 'Unprocessable: refused, a value is not allowed',
  };
  return `${status} ${known[status] ?? ''}`.trim();
}

/** The older app's replay first: it is the one that cannot be updated. */
export function oldFirst<T extends { app: string }>(replays: T[]): T[] {
  return [...replays].sort((a, b) => a.app.localeCompare(b.app, 'en', { numeric: true }));
}
