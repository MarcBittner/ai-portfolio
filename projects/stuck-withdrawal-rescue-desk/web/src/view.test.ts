import { Interface, Transaction, Wallet } from 'ethers';
import { describe, expect, it } from 'vitest';
import type { Desk, Signature, Withdrawal } from './types';
import { advise, esc, readBytes } from './view';

const wallet = new Wallet('0x' + '11'.repeat(32));
const payee = '0x7099797051812dc3A010C7d01b50e0d17dc79C8a';
const w = { id: 'W-1', payee: '0x70997970C51812dc3A010C7d01b50e0d17dc79C8', amount: '5.00 DUSD', units: '5000000', nonce: 3, minutes: 47, signatures: [] } as unknown as Withdrawal;
const erc20 = new Interface(['function transfer(address to, uint256 value)']);

async function signed(over: object = {}, kind: 'PAY' | 'CANCEL' = 'PAY'): Promise<Signature> {
  const raw = await wallet.signTransaction({
    chainId: 31337, type: 2, nonce: 3, gasLimit: 80000, maxFeePerGas: 2n, maxPriorityFeePerGas: 1n, value: 0n,
    to: '0x' + '22'.repeat(20), data: erc20.encodeFunctionData('transfer', [w.payee, 5000000n]), ...over,
  });
  return { nonce: 3, kind, hash: Transaction.from(raw).hash!, raw, maxFee: '12 gwei', tip: '', sent: '', seen: '' };
}

describe('reading the signed bytes in the browser', () => {
  it('accepts a payment that says what the desk says', async () => {
    expect(readBytes(await signed(), w, wallet.address)).toMatchObject({ ok: true });
  });
  it('catches another amount, payee, nonce, signer and hash', async () => {
    const other = erc20.encodeFunctionData('transfer', [w.payee, 5000001n]);
    expect(readBytes(await signed({ data: other }), w, wallet.address).ok).toBe(false);
    expect(readBytes(await signed({ data: erc20.encodeFunctionData('transfer', [wallet.address, 5000000n]) }), w, wallet.address).ok).toBe(false);
    expect(readBytes(await signed({ nonce: 4 }), w, wallet.address).ok).toBe(false);
    expect(readBytes(await signed(), w, payee).ok).toBe(false);
    expect(readBytes({ ...(await signed()), hash: '0x00' }, w, wallet.address).ok).toBe(false);
    expect(readBytes({ ...(await signed()), raw: '0xzz' }, w, wallet.address).ok).toBe(false);
  });
  it('accepts a cancel only when it moves nothing', async () => {
    expect(readBytes(await signed({ to: wallet.address, data: '0x' }, 'CANCEL'), w, wallet.address).ok).toBe(true);
    expect(readBytes(await signed({ to: wallet.address, data: '0x', value: 1n }, 'CANCEL'), w, wallet.address).ok).toBe(false);
  });
});

describe('the first line on the page', () => {
  const step = (move: string, withdrawal = 'W-1', answer = 'GO') => ({ withdrawal, nonce: 3, move, answer, reason: 'Raise the ceiling.' });
  const desk = (headline: object, books: object = {}) => ({
    chain: { baseFeeGwei: '30', confirmations: 3 }, withdrawals: [{ ...w, signatures: [{ maxFee: '12 gwei', kind: 'PAY' }] }],
    headline: { blocker: null, waiting: [], waitingAmount: '9.00 DUSD', steps: [], open: 0, confirming: 0, ...headline },
    books: { onChain: 3, ledger: 3, paidTwice: [], ...books },
  }) as unknown as Desk;

  it('names the stuck nonce, who waits, and offers the speed-up', () => {
    const a = advise(desk({ blocker: 'W-1', waiting: ['W-2', 'W-3'], steps: [step('SPEED_UP')], open: 3 }));
    expect(a.title).toBe('W-1 is stuck on nonce 3 and blocks 2 more');
    expect(a.text).toContain('offers 12 gwei and the next block costs 30 gwei');
    expect(a.action?.path).toBe('/api/withdrawals/W-1/speed-up');
  });
  it('offers no button when the ceiling forbids the move, and says why', () => {
    const a = advise(desk({ blocker: 'W-1', steps: [step('SPEED_UP', 'W-1', 'NOT_NOW')], open: 1 }));
    expect(a.action).toBeUndefined();
    expect(a.text).toContain('Raise the ceiling.');
  });
  it('sends all lost signatures in one go', () => {
    const a = advise(desk({ blocker: 'W-1', steps: [step('REBROADCAST'), step('REBROADCAST', 'W-2')], open: 2 }));
    expect(a.action).toMatchObject({ path: '/api/rebroadcast', label: 'Send all 2 again, same bytes' });
  });
  it('asks for blocks, then for depth, then reports the end', () => {
    expect(advise(desk({ open: 2 })).title).toBe('2 payments are ready for the next block');
    expect(advise(desk({ confirming: 1 })).title).toBe('1 withdrawal is in a block, not final yet');
    expect(advise(desk({})).title).toBe('Nobody is waiting');
    expect(advise(desk({}, { paidTwice: ['W-1'] })).tone).toBe('bad');
  });
  it('does not call the work done while a cancelled or failed withdrawal is unpaid', () => {
    const unpaid = (phase: string) => {
      const d = desk({});
      Object.assign(d.withdrawals[0], { phase, moves: [{ move: 'send-again', answer: 'GO', reason: 'The nonce is used up.', fee: null }] });
      return advise(d);
    };
    expect(unpaid('CANCELLED').title).toBe('W-1 has not been paid');
    expect(unpaid('CANCELLED').action?.path).toBe('/api/withdrawals/W-1/send-again');
    expect(unpaid('REVERTED').title).toBe('W-1 has not been paid');
    expect(unpaid('REVERTED').action).toBeUndefined();
    expect(unpaid('PAID').title).toBe('Nobody is waiting');
  });
  it('escapes what visitors type', () => expect(esc('<img onerror="x">')).not.toMatch(/[<>"]/));
});
