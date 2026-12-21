export class HttpError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export class Unavailable extends Error {}

export function dbFailure(where: string, e: { message: string; code?: string }): Error {
  const down = !e.code || /^PGRST00[0-3]$/.test(e.code) || /fetch failed|ECONN|ETIMEDOUT/i.test(e.message);
  return new (down ? Unavailable : Error)(`${where}: ${e.message}`);
}
