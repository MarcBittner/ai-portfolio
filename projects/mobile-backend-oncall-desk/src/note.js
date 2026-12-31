import { done, SYSTEMS } from './deletion.js';

const n = (x) => x.toLocaleString('en-US');
const secs = (ms) => (ms === null ? 'no answer' : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1)} s`);
const failed = (k) => k.blocked + k.noAnswer;

export function note({ runs, deletion, contract }) {
  const parts = [];
  const now = runs.at(-1);
  const first = runs[0];
  if (!now) {
    parts.push('Gift card checks: nothing has been run yet.');
  } else {
    let s = `Gift card checks, 9:41 to 9:44 PM Eastern. Automated traffic sent ${n(now.bot.sent)} balance checks from ${n(now.addresses)} addresses. With the rules now in place we stopped ${n(now.bot.blocked)} of them. ${n(now.cardsReadByBots)} times the bots still read a real card's balance. `;
    s += `Shoppers: ${n(failed(now.shopper))} of ${n(now.shopper.sent)} checks did not get through`;
    s += now.shopper.blocked ? `, ${n(now.shopper.blocked)} of them because our rule stopped them by mistake.` : '.';
    s += ` Store associates: ${n(failed(now.store))} of ${n(now.store.sent)} did not get through. A typical answer to a real person took ${secs(now.p50Ms)}.`;
    if (runs.length > 1) s += ` Under the first rules we ran, real people had ${n(failed(first.shopper) + failed(first.store))} failed checks; now it is ${n(failed(now.shopper) + failed(now.store))}.`;
    parts.push(s);
    const open = [];
    if (now.cardsReadByBots) open.push('the cards the bots read should be checked for money taken');
    if (now.shopper.blocked) open.push('shoppers who were stopped need a way through, for example signing in');
    if (now.bot.blocked < now.bot.sent * 0.8) open.push('the rules are not yet tight enough and I am still working on them');
    if (open.length) parts.push(`What is not solved: ${open.join('; ')}.`);
  }
  if (!deletion) parts.push('Deletion requests: none opened.');
  else if (done(deletion)) parts.push(`Deletion request ${deletion.id} is complete after ${deletion.round} rounds. Every system was searched again afterwards. Some records stay because we must keep them, with the person's identity removed.`);
  else {
    const open = Object.entries(deletion.systems).filter(([k, s]) => s.state !== 'proved').map(([k]) => SYSTEMS[k].label.toLowerCase());
    parts.push(`Deletion request ${deletion.id} is still open. We cannot yet prove removal in: ${open.join(', ')}. I will not call it done until we can.`);
  }
  if (!contract) parts.push('Releases: no change has been checked.');
  else {
    const hit = contract.apps.filter((a) => a.breaks.length).map((a) => a.label);
    parts.push(contract.ships
      ? `Release: "${contract.label}"${contract.keepOld ? ', with the old fields kept for now,' : ''} passed the check for every app version we support.`
      : `Release: I held back "${contract.label}". It would break ${hit.join(' and ')}.`);
  }
  return parts.join('\n\n');
}
