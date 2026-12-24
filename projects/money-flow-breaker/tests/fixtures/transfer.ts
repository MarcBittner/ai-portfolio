import { defineFlow, NoAnswer } from 'money-flow-breaker';
import type { Flow } from 'money-flow-breaker';

/**
 * A small flow that is not the sample. It writes down, then asks before it repeats.
 * Planted fault: when the question itself gets no answer, it takes that for "not there".
 */
export const transfer = (options: { planted: boolean; steps?: number }): Flow =>
  defineFlow({
    name: 'Transfer',
    open(env) {
      const total = options.steps ?? 1;
      const db = { step: 1, asked: false };
      const bank: string[] = [];
      const ref = (n: number) => `transfer-${n}`;
      const row = (reference: string) => ({ reference, date: '', cents: 700, status: 'done' });
      const finished = () => db.step > total;
      return {
        due: () => (finished() ? null : env.now()),
        async work(worker) {
          const n = db.step;
          let there = false;
          if (db.asked) {
            try {
              there = await worker.call(`transfer/ask about ${n}`, () => bank.includes(ref(n)));
            } catch (error) {
              if (!(error instanceof NoAnswer) || !options.planted) return true;
            }
          } else await worker.commit(`transfer/write ${n} down`, () => (db.asked = true));
          if (!there) await worker.call(`transfer/send ${n}`, () => bank.push(ref(n)));
          await worker.commit(`transfer/finish ${n}`, () => {
            if (db.step === n) Object.assign(db, { step: n + 1, asked: false });
          });
          return true;
        },
        view: () => ({
          told: { text: finished() ? 'Sent' : 'Sending', done: finished() ? ref(total) : null },
          ours: Array.from({ length: db.step - 1 }, (_, i) => row(ref(i + 1))),
          theirs: bank.map(row),
          questions: [],
          finished: finished(),
        }),
      };
    },
  });
