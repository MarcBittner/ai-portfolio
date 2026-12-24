export type DeliveryState = "waiting" | "delivered" | "abandoned";

export interface Delivery {
  id: string;
  url: string;
  state: DeliveryState;
  attempt: number;
  nextTryAt: number;
}

export const FIRST_DELAY_MS = 1_000;
export const LONGEST_DELAY_MS = 60_000;
export const MAX_DELIVERY_ATTEMPTS = 8;

export function delayBefore(attempt: number): number {
  return Math.min(FIRST_DELAY_MS * 2 ** attempt, LONGEST_DELAY_MS);
}

export function totalWait(attempts: number): number {
  let total = 0;
  let attempt = 0;
  while (attempt < attempts) {
    total += delayBefore(attempt);
    attempt += 1;
  }
  return total;
}

export function isRetryable(status: number): boolean {
  return status === 408 || status === 429 || status >= 500;
}

export function afterResponse(delivery: Delivery, status: number, now: number): Delivery {
  if (delivery.state !== "waiting") return delivery;
  const attempt = delivery.attempt + 1;
  if (status >= 200 && status < 300) return { ...delivery, attempt, state: "delivered" };
  if (!isRetryable(status) || attempt >= MAX_DELIVERY_ATTEMPTS) return { ...delivery, attempt, state: "abandoned" };
  return { ...delivery, attempt, nextTryAt: now + delayBefore(attempt) };
}

export function due(deliveries: Delivery[], now: number): Delivery[] {
  return deliveries.filter((delivery) => delivery.state === "waiting" && delivery.nextTryAt <= now);
}
