import { type Enrollment, type MoveIn, type Service, open, record } from "../domain/enrollment.mjs";
import type { Clock, ProviderPort } from "./ports.mjs";

export interface Span {
  atMs: number;
  moveIn: string;
  service: Service;
  attempt: number;
  outcome: string;
}

export interface Ledger {
  enrollments: Map<string, Enrollment>;
  acceptedMs: Map<string, number>;
  finishedMs: Map<string, number>;
  spans: Span[];
}

export interface Design {
  submit(moveIn: MoveIn): void;
  ledger: Ledger;
}

export interface Deps {
  clock: Clock;
  providers: ProviderPort;
  workers: number;
}

const MAX_ATTEMPTS = 6;
const BREAKER_AFTER = 5;
const BREAKER_OPEN_MS = 15_000;

const newLedger = (): Ledger => ({ enrollments: new Map(), acceptedMs: new Map(), finishedMs: new Map(), spans: [] });

/** A fixed pool: a job holds its slot until it calls release. */
function pool(size: number) {
  const waiting: ((release: () => void) => void)[] = [];
  let head = 0;
  let busy = 0;
  const pump = () => {
    while (busy < size && head < waiting.length) {
      const job = waiting[head++]!;
      busy++;
      job(() => {
        busy--;
        pump();
      });
    }
  };
  return (job: (release: () => void) => void) => {
    waiting.push(job);
    pump();
  };
}

/**
 * The request handler calls every provider in turn and replies at the end. A failed step makes the
 * caller retry the whole request, and each retry sends a new provider key.
 */
export function syncChain({ clock, providers, workers }: Deps): Design {
  const ledger = newLedger();
  const slot = pool(workers);

  const attemptRequest = (moveIn: MoveIn, attempt: number) => {
    slot((release) => {
      const step = (i: number) => {
        const service = moveIn.services[i];
        if (!service) {
          ledger.acceptedMs.set(moveIn.id, clock.now());
          ledger.finishedMs.set(moveIn.id, clock.now());
          return release();
        }
        providers.activate(service, `${moveIn.id}#${attempt}`, (result) => {
          ledger.spans.push({ atMs: clock.now(), moveIn: moveIn.id, service, attempt, outcome: result });
          if (result === "ok") {
            ledger.enrollments.set(moveIn.id, record(ledger.enrollments.get(moveIn.id)!, service, "active"));
            return step(i + 1);
          }
          release();
          if (attempt < 3) return clock.after(2000 * attempt, () => attemptRequest(moveIn, attempt + 1));
          ledger.acceptedMs.set(moveIn.id, clock.now());
          ledger.finishedMs.set(moveIn.id, clock.now());
        });
      };
      step(0);
    });
  };

  return {
    ledger,
    submit(moveIn) {
      ledger.enrollments.set(moveIn.id, open(moveIn));
      attemptRequest(moveIn, 1);
    },
  };
}

/**
 * Accept the move-in and its outbox rows together, reply at once, then let workers activate each
 * service independently with a stable key, backoff and a per-provider circuit breaker.
 */
export function outbox({ clock, providers, workers }: Deps): Design {
  const ledger = newLedger();
  const slot = pool(workers);
  const breaker = new Map<Service, { failures: number; openUntil: number }>();

  const finish = (id: string, service: Service, state: "active" | "needs-person") => {
    const next = record(ledger.enrollments.get(id)!, service, state);
    ledger.enrollments.set(id, next);
    if (!Object.values(next.services).includes("pending")) ledger.finishedMs.set(id, clock.now());
  };

  const dispatch = (id: string, service: Service, attempt: number) => {
    slot((release) => {
      const b = breaker.get(service) ?? { failures: 0, openUntil: 0 };
      breaker.set(service, b);
      if (clock.now() < b.openUntil) {
        release();
        return clock.after(b.openUntil - clock.now() + (ledger.spans.length % 20) * 50, () => dispatch(id, service, attempt));
      }
      providers.activate(service, id, (result) => {
        release();
        ledger.spans.push({ atMs: clock.now(), moveIn: id, service, attempt, outcome: result });
        if (result === "ok") {
          b.failures = 0;
          return finish(id, service, "active");
        }
        if (++b.failures >= BREAKER_AFTER) {
          b.failures = 0;
          b.openUntil = clock.now() + BREAKER_OPEN_MS;
        }
        if (attempt >= MAX_ATTEMPTS) return finish(id, service, "needs-person");
        clock.after(1000 * 2 ** (attempt - 1), () => dispatch(id, service, attempt + 1));
      });
    });
  };

  return {
    ledger,
    submit(moveIn) {
      if (ledger.enrollments.has(moveIn.id)) return;
      ledger.enrollments.set(moveIn.id, open(moveIn));
      ledger.acceptedMs.set(moveIn.id, clock.now() + 12);
      for (const service of moveIn.services) dispatch(moveIn.id, service, 1);
    },
  };
}
