import type { ConfirmChannel, ConsumeMessage } from "amqplib";

/** A message that can never succeed. It goes straight to the dead-letter queue. */
export class PoisonError extends Error {}

export type Outcome = "handled" | "retried" | "poisoned" | "exhausted";

export type ConsumerOptions = {
  queue: string;
  maxAttempts: number;
  retryDelayMs: number;
  prefetch: number;
  handle: (body: Buffer, publishedAt: number) => Promise<void>;
  onOutcome?: (outcome: Outcome) => void;
};

export const retryQueue = (q: string) => `${q}.retry`;
export const deadQueue = (q: string) => `${q}.dead`;

export async function declare(channel: ConfirmChannel, queue: string, retryDelayMs: number) {
  await channel.assertQueue(queue, { durable: true });
  await channel.assertQueue(retryQueue(queue), {
    durable: true,
    arguments: { "x-message-ttl": retryDelayMs, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": queue },
  });
  await channel.assertQueue(deadQueue(queue), { durable: true });
}

/**
 * The house rule for every RabbitMQ consumer: acknowledge only after the work is committed or the
 * message is confirmed somewhere else, retry a bounded number of times, never requeue in a hot loop.
 */
export async function consume(channel: ConfirmChannel, o: ConsumerOptions) {
  await declare(channel, o.queue, o.retryDelayMs);
  await channel.prefetch(o.prefetch);

  const forward = (queue: string, msg: ConsumeMessage, headers: Record<string, unknown>) =>
    new Promise<void>((resolve, reject) =>
      channel.sendToQueue(queue, msg.content, { persistent: true, headers: { ...msg.properties.headers, ...headers } }, (err) =>
        err ? reject(err) : resolve(),
      ),
    );

  await channel.consume(o.queue, async (msg) => {
    if (!msg) return;
    const attempt = Number(msg.properties.headers?.["x-attempts"] ?? 0) + 1;
    let outcome: Outcome = "handled";
    try {
      try {
        await o.handle(msg.content, Number(msg.properties.headers?.["x-published-at"] ?? Date.now()));
      } catch (error) {
        const reason = error instanceof Error ? error.message : String(error);
        outcome = error instanceof PoisonError ? "poisoned" : attempt >= o.maxAttempts ? "exhausted" : "retried";
        const target = outcome === "retried" ? retryQueue(o.queue) : deadQueue(o.queue);
        await forward(target, msg, { "x-attempts": attempt, "x-reason": reason, "x-poison": outcome === "poisoned" });
      }
      channel.ack(msg);
      o.onOutcome?.(outcome);
    } catch {
      channel.nack(msg, false, true);
    }
  });
}
