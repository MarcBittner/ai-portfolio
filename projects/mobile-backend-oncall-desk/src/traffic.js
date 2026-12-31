// One made-up evening, 9:41 to 9:44 PM Eastern. `kind` is the answer key: no rule reads it.
export const WINDOW_SEC = 180;

function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t ^= t + Math.imul(t ^ (t >>> 7), 61 | t);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

const HOLIDAY = '610500';
const RANGES = [HOLIDAY, '610511', '610522', '610533', '610544'];

export function evening(seed = 41) {
  const r = rng(seed);
  const int = (n) => Math.floor(r() * n);
  const pad = (n, w) => String(n).padStart(w, '0');
  const cards = new Set();
  const newCard = (range) => {
    const c = range + pad(int(1e6), 6);
    cards.add(c);
    return c;
  };
  const out = [];
  const add = (q) => out.push(q);

  for (let s = 0; s < 240; s++) {
    const card = newCard(r() < 0.45 ? HOLIDAY : RANGES[1 + int(4)]);
    const account = r() < 0.65 ? `acct-${1000 + s}` : null;
    const start = r() * (WINDOW_SEC - 12);
    const tries = r() < 0.2 ? 2 : 1;
    for (let i = 0; i < tries; i++) {
      const typo = i === 0 && tries === 2 && r() < 0.4;
      add({ t: start + i * 6, kind: 'shopper', app: 'shopper', device: `phone-${s}`, account, ip: `198.51.${s % 100}.${s % 250}`, card: typo ? card.slice(0, 11) + ((Number(card[11]) + 1) % 10) : card });
    }
  }

  for (let a = 0; a < 6; a++) {
    for (let i = 0; i < 16; i++) {
      add({ t: i * 11 + r() * 8, kind: 'store', app: 'store', device: `store-tablet-${a}`, account: `associate-${a}`, ip: '203.0.113.10', card: newCard(RANGES[int(5)]) });
    }
  }

  const guess = () => (r() < 0.6 ? HOLIDAY : RANGES[1]) + pad(int(1e6), 6);
  const real = [...cards];
  const botCard = () => (r() < 0.03 ? real[int(real.length)] : guess());
  for (let i = 0; i < 3000; i++) {
    const t = 40 + (i / 3000) * 120 + r() * 0.5;
    const ip = `192.0.${int(4)}.${int(105)}`;
    const p = r();
    let device;
    let account = null;
    if (p < 0.15) device = `emu-${int(3)}`;
    else if (p < 0.35) {
      const n = int(5);
      account = `acct-taken-${n}`;
      device = `spoof-${int(400)}`;
    } else device = `spoof-${int(700)}`;
    add({ t, kind: 'bot', app: 'shopper', device, account, ip, card: botCard() });
  }

  out.sort((a, b) => a.t - b.t);
  return { requests: out, cards };
}
