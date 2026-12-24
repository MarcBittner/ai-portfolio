import { Interface, Transaction } from 'ethers';
import type { Desk, Signature, Withdrawal } from './types';

export const esc = (s: unknown) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
export const short = (hex: string) => `${hex.slice(0, 8)}…${hex.slice(-6)}`;
export const count = (n: number, one: string, many = one + 's') => `${n} ${n === 1 ? one : many}`;

export const MOVES: Record<string, string> = {
  'send-again': 'Send again', 'speed-up': 'Speed up', rebroadcast: 'Send same bytes', cancel: 'Cancel',
};
export const moveKey = (server: string) => server.toLowerCase().replace(/_/g, '-');

const erc20 = new Interface(['function transfer(address to, uint256 value)']);

/** Reads the signed bytes with a second library, so the server's word is not the only one. */
export function readBytes(s: Signature, w: Withdrawal, wallet: string): { ok: boolean; text: string } {
  try {
    const tx = Transaction.from(s.raw);
    if (tx.hash !== s.hash) return { ok: false, text: 'The bytes do not match the hash.' };
    if (tx.from?.toLowerCase() !== wallet.toLowerCase()) return { ok: false, text: 'Not signed by the hot wallet.' };
    if (tx.nonce !== s.nonce) return { ok: false, text: `The bytes say nonce ${tx.nonce}.` };
    if (s.kind === 'CANCEL') {
      const empty = tx.to?.toLowerCase() === wallet.toLowerCase() && tx.value === 0n && tx.data === '0x';
      return empty ? { ok: true, text: `Nonce ${tx.nonce}, moves nothing` } : { ok: false, text: 'This is not an empty transfer.' };
    }
    const call = erc20.parseTransaction({ data: tx.data });
    if (!call || call.args[0] !== w.payee || call.args[1] !== BigInt(w.units)) {
      return { ok: false, text: 'Payee or amount differ from the request.' };
    }
    return { ok: true, text: `Nonce ${tx.nonce}, pays ${w.amount} to ${short(call.args[0])}` };
  } catch {
    return { ok: false, text: 'The bytes cannot be read.' };
  }
}

export interface Advice {
  tone: 'bad' | 'wait' | 'good'; title: string; text: string; tempting?: string;
  action?: { label: string; path: string; body?: object; open?: string };
}

/** The one line an engineer on call needs first, and the next safe button. */
export function advise(d: Desk): Advice {
  const { blocker, waiting, steps, open, confirming } = d.headline;
  const first = steps[0];
  if (blocker && first) {
    const w = d.withdrawals.find((x) => x.id === blocker)!;
    const behind = waiting.length
      ? ` ${count(waiting.length, 'withdrawal waits', 'withdrawals wait')} behind it: ${d.headline.waitingAmount}.` : '';
    const lost = steps.every((s) => s.move === 'REBROADCAST');
    if (lost) {
      return {
        tone: 'bad', title: `Our node has lost ${steps.length === 1 ? blocker : count(steps.length, 'signed payment')}`,
        text: `${steps.map((s) => s.withdrawal).join(', ')}: signed, but not in a block and not in our node.${behind} The same bytes can go out again. They can be mined only once.`,
        action: { label: steps.length === 1 ? `Send same bytes for ${blocker}` : `Send all ${steps.length} again, same bytes`, path: '/api/rebroadcast', open: blocker },
      };
    }
    const cancel = w.signatures.at(-1)?.kind === 'CANCEL';
    const text = first.move === 'SPEED_UP'
      ? `Its ${cancel ? 'cancel' : 'payment'} offers ${w.signatures.at(-1)?.maxFee} and the next block costs ${d.chain.baseFeeGwei} gwei.${behind} The customer has waited ${count(w.minutes, 'minute')} and asks you to send it again.`
      : `It is signed, but our node does not have it.${behind}`;
    return {
      tone: 'bad', title: `${blocker} is stuck on nonce ${w.nonce}${waiting.length ? ` and blocks ${waiting.length} more` : ''}`,
      text: first.answer === 'GO' ? text : `${text} ${first.reason}`,
      tempting: first.move === 'SPEED_UP' && !cancel ? blocker : undefined,
      action: first.answer === 'GO'
        ? { label: `${MOVES[moveKey(first.move)]}${first.move === 'REBROADCAST' ? ' for' : ''} ${blocker}`, path: `/api/withdrawals/${blocker}/${moveKey(first.move)}`, open: blocker }
        : undefined,
    };
  }
  if (open > 0) {
    return {
      tone: 'wait', title: `${count(open, 'payment is', 'payments are')} ready for the next block`,
      text: 'Our node holds every signature and every offer is high enough. This private chain makes a block when you ask for one.',
      action: { label: 'Mine 1 block', path: '/api/chain/blocks', body: { blocks: 1 } },
    };
  }
  if (confirming > 0) {
    return {
      tone: 'wait', title: `${count(confirming, 'withdrawal is', 'withdrawals are')} in a block, not final yet`,
      text: `A new block can still be replaced. The ledger books a payment once it is ${d.chain.confirmations} blocks deep.`,
      action: { label: 'Mine 1 block', path: '/api/chain/blocks', body: { blocks: 1 } },
    };
  }
  const twice = d.books.paidTwice.length;
  const unpaid = d.withdrawals.find((w) => ['CANCELLED', 'REVERTED', 'FOREIGN'].includes(w.phase));
  if (unpaid && !twice) {
    const again = unpaid.moves.find((m) => m.move === 'send-again')!;
    return {
      tone: 'wait', title: `${unpaid.id} has not been paid`, text: `${again.reason} ${unpaid.amount} is still owed.`,
      action: unpaid.phase === 'CANCELLED' && again.answer === 'GO'
        ? { label: `Send again ${unpaid.id}`, path: `/api/withdrawals/${unpaid.id}/send-again`, open: unpaid.id } : undefined,
    };
  }
  return {
    tone: twice ? 'bad' : 'good', title: twice ? `${count(twice, 'withdrawal was', 'withdrawals were')} paid twice` : 'Nobody is waiting',
    text: `${count(d.books.onChain, 'payment')} on chain, ${count(d.books.ledger, 'entry', 'entries')} in the ledger. Request a withdrawal below, or reset the sample data.`,
  };
}
