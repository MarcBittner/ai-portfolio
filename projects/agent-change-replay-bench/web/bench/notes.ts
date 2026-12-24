import type { Answers, Judgement, Question } from './judge';
import type { RuleName } from './rules';
import { FILE_ORDER } from './sample';

interface RuleText { question: string; options: Record<string, string>; agreed: Record<string, string> }
export const RULE_TEXT: Record<RuleName, RuleText> = {
  lastDay: {
    question: 'Does a contract price still hold on its last day?',
    options: { yes: 'Yes, all day', no: 'No, it ends the day before' },
    agreed: { yes: 'A contract price holds from its first day to the end of its last day.', no: 'A contract price holds from its first day and is over when its last day begins.' },
  },
  calendar: {
    question: 'Whose midnight starts a new day?',
    options: { store: 'The store’s, in Los Angeles', utc: 'UTC' },
    agreed: { store: 'Days begin and end at midnight in Los Angeles, where the store is.', utc: 'Days begin and end at midnight UTC.' },
  },
  higherContract: {
    question: 'The contract price is above the shop price. What does the buyer pay?',
    options: { contract: 'The contract price', lower: 'The lower of the two' },
    agreed: { contract: 'The contract price holds, also when the shop price is lower.', lower: 'The buyer pays the lower of the contract price and the shop price.' },
  },
};
export const ALWAYS = [
  'A buyer never sees a price that belongs to another account.',
  'With several quantity breaks, the highest one reached counts.',
  'Buyers without a contract see the sale price, or the list price when there is no sale.',
  'After a price change the next page view shows the new price.',
  'While pricing is down the page says "Price on request", and the price is back as soon as pricing is.',
  'A second look at the same page by the same buyer is answered from the page cache.',
];

export function agentBrief(j: Judgement, answers: Answers): string {
  const rules = [...(Object.keys(RULE_TEXT) as RuleName[]).filter((r) => answers[r] !== 'open').map((r) => RULE_TEXT[r].agreed[j.rules[r]]!), ...ALWAYS];
  const points = j.broken
    ? [`${j.broken.file} does not load: ${j.broken.message}`]
    : j.findings.map((f) => {
      const s = f.example.steps[f.example.failedStep];
      const seen = s ? ` Example: ${f.example.title}. At ${s.at} store time ${s.buyer.replace('A guest', 'a guest')} should see ${s.expected} and saw ${s.served}.` : '';
      return `${f.title}. ${f.why}${seen} Look at ${f.look} in ${f.file}.`;
    });
  return [
    'This change cannot be merged yet.', '',
    ...points.map((p, i) => `${i + 1}. ${p}`), '',
    'The agreed rule:', ...rules.map((r) => `- ${r}`), '',
    `Change only what these points need. ${j.passed} of ${j.total} checks pass today and must keep passing.`,
  ].join('\n');
}

export function clientQuestion(q: Question): string {
  const { buyer, product, quantity, prices } = q.example;
  const { options, question } = RULE_TEXT[q.rule];
  const lines = Object.entries(options).map(([value, text]) => `- ${text}: ${prices[value]}`);
  return [
    `We need one decision from you before contract prices go live. ${question}`, '',
    `Example: ${buyer} opens ${product}, quantity ${quantity}, on ${q.example.at.slice(0, 10)}.`, ...lines, '',
    `Today the new page would show ${prices[q.taken]}. Both can be built. Nobody has told us which one is right.`,
  ].join('\n');
}

export function mergeNote(j: Judgement, answers: Answers, changed: string[], rounds: number): string {
  const rules = Object.keys(RULE_TEXT) as RuleName[];
  return [
    'Contract prices on the product page', '',
    `Checked: ${j.passed} of ${j.total} checks from the agreed rule, and ${j.agentTests.passed} of ${j.agentTests.total} tests in the change. Rounds: ${rounds}.`, '',
    'Agreed with the client:', ...rules.filter((r) => answers[r] !== 'open').map((r) => `- ${RULE_TEXT[r].agreed[j.rules[r]]}`), ...ALWAYS.map((r) => `- ${r}`),
    ...(j.idle.length ? ['', 'Not agreed yet, and no price in the tested tables depends on it:', ...j.idle.map((r) => `- ${RULE_TEXT[r].question}`)] : []), '',
    'Changed since round 1:', ...(changed.length ? FILE_ORDER.filter((f) => changed.includes(f)).map((f) => `- ${f}`) : ['- nothing']), '',
    'Not covered: tax, currency, stock, and prices set by hand on an order.',
  ].join('\n');
}
