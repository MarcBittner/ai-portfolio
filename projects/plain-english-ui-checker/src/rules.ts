import { Action } from './types';

const MASK = (s: string) => {
  const quoted: string[] = [];
  const masked = s.replace(/"([^"]*)"/g, (_m, q: string) => {
    quoted.push(q);
    return `\u0001${quoted.length - 1}\u0001`;
  });
  return { masked, unmask: (t: string) => t.replace(/\u0001(\d+)\u0001/g, (_m, i: string) => quoted[Number(i)]) };
};

const blank: Action = { kind: 'click', clause: '', intent: '', context: '', want: 'button', value: '', subject: '' };

export function parseGoal(goal: string): Action[] {
  const { masked, unmask } = MASK(goal.trim().replace(/[.]+$/, ''));
  const clauses = masked
    .split(/\s*,\s*(?:and\s+|then\s+)?|\s+and then\s+|\s+then\s+|\s+and\s+(?=(?:check|verify|confirm|make sure|expect)\b)/i)
    .map((c) => c.trim())
    .filter(Boolean);
  const out: Action[] = [];
  for (const raw of clauses) {
    const text = unmask(raw);
    const c = raw.replace(/^(?:and|then)\s+/i, '');
    let m: RegExpMatchArray | null;
    if ((m = c.match(/^(?:check|verify|confirm|make sure|expect)\s+(?:that\s+)?(.+)$/i))) {
      const body = unmask(m[1]);
      let value = '';
      let subject = '';
      const q = m[1].match(/\u0001(\d+)\u0001/);
      const verb = body.match(/^(.*?)\s+(?:is|are|says|shows|reads|contains|has)\s+(.+)$/i);
      if (q) {
        value = unmask(q[0]);
        subject = '';
      } else if (verb && !/^\d/.test(body)) {
        subject = verb[1].replace(/^the\s+/i, '');
        value = verb[2];
      } else {
        const lead = body.match(/^(.+?)\s+(?:is|are)\s+(?:shown|visible|displayed|listed)$/i);
        value = lead ? lead[1] : body;
      }
      out.push({ ...blank, kind: 'assert', clause: text, value: value.replace(/^"|"$/g, ''), subject });
    } else if ((m = c.match(/^search for\s+(.+)$/i))) {
      const v = unmask(m[1]).replace(/^"|"$/g, '');
      out.push({ ...blank, kind: 'fill', clause: text, intent: 'search', want: 'textbox', value: v });
      out.push({ ...blank, kind: 'click', clause: text, intent: 'search', want: 'button' });
    } else if ((m = c.match(/^(?:type|enter|fill in|write|input)\s+(.+?)\s+(?:into|in)\s+(?:the\s+)?(.+?)(?:\s+(?:field|box|input))?$/i))) {
      out.push({ ...blank, kind: 'fill', clause: text, intent: unmask(m[2]), want: 'textbox', value: unmask(m[1]).replace(/^"|"$/g, '') });
    } else if ((m = c.match(/^(?:add|put)\s+(?:the\s+)?(.+?)\s+(?:to|in|into)\s+(?:the\s+|my\s+)?(?:cart|basket|bag)$/i))) {
      out.push({ ...blank, kind: 'click', clause: text, intent: 'add', context: unmask(m[1]) });
    } else if (/^(?:submit|send)\b/i.test(c)) {
      out.push({ ...blank, kind: 'click', clause: text, intent: 'submit', want: 'submit' });
    } else if ((m = c.match(/^(?:click|press|tap|open|go to|choose|select)\s+(?:on\s+)?(?:the\s+)?(.+?)(?:\s+(?:page|button|link|tab))?$/i))) {
      out.push({ ...blank, kind: 'click', clause: text, intent: unmask(m[1]) });
    } else {
      throw new Error(`cannot understand step: "${text}"`);
    }
  }
  if (!out.some((a) => a.kind === 'assert')) throw new Error('goal needs a "check that ..." step');
  return out;
}

export function describe(a: Action): string {
  if (a.kind === 'assert') return `check ${a.subject ? a.subject + ' = ' : ''}"${a.value}"`;
  if (a.kind === 'fill') return `type "${a.value}" into ${a.intent}`;
  return `click ${a.want === 'submit' ? 'submit' : a.intent}${a.context ? ' for ' + a.context : ''}`;
}
