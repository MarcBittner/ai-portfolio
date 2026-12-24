export interface Message {
  key: string;
  to: string;
  body: string;
}

export class ProviderTimeout extends Error {}

/** Stands in for an SMS provider: it honours idempotency keys and can lose its own answer. */
export class SandboxProvider {
  readonly deliveries: Message[] = [];
  /** When set, the next batch is cut off after this many messages and no receipt comes back. */
  loseNextAfter?: number = 4;

  lookup(key: string): Message | undefined {
    return this.deliveries.find((d) => d.key === key);
  }

  sendBatch(batch: Message[]): number {
    const loseAfter = this.loseNextAfter;
    this.loseNextAfter = undefined;
    let accepted = 0;
    for (const message of batch) {
      if (loseAfter !== undefined && accepted === loseAfter) break;
      if (this.lookup(message.key)) continue;
      this.deliveries.push(message);
      accepted += 1;
    }
    if (loseAfter !== undefined) throw new ProviderTimeout("The SMS provider did not answer in time.");
    return accepted;
  }
}
