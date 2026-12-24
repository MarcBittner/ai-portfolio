import { defineFlow } from 'money-flow-breaker';

export default defineFlow({
  name: 'Refund',
  open(env) {
    const db = { sent: false }; // your tables
    const bank: string[] = []; // a stand-in that remembers what it did
    const row = () => ({ reference: 'refund-1', date: '', cents: 2500, status: 'done' });
    return {
      due: () => (db.sent ? null : env.now()),
      async work(worker) {
        await worker.call('refund/send the money', () => bank.push('refund-1'));
        await worker.commit('refund/write it down', () => (db.sent = true));
        return true;
      },
      view: () => ({
        told: { text: db.sent ? 'Refunded' : 'In progress', done: db.sent ? 'refund-1' : null },
        ours: db.sent ? [row()] : [],
        theirs: bank.map(row),
        questions: [],
        finished: db.sent,
      }),
    };
  },
});
