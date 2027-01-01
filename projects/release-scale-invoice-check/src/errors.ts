/** The text does not parse, or uses something this checker does not run. Never a pass. */
export class CannotCheck extends Error {
  constructor(message: string, readonly line?: number) { super(message); }
}

/** The platform's own kind of error, which ends the run. */
export class Stopped extends Error {
  constructor(readonly error: string, readonly line: number) { super(error); }
}
