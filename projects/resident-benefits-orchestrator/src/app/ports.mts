import type { Service } from "../domain/enrollment.mjs";

export type CallResult = "ok" | "error" | "timeout";

export interface ProviderPort {
  activate(service: Service, key: string, done: (result: CallResult) => void): void;
  /** Activations the provider actually performed, including ones whose reply was lost. */
  activations(): ReadonlyMap<string, number>;
}

export interface Clock {
  now(): number;
  after(ms: number, fn: () => void): void;
}
