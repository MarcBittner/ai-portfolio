import type { Config, Marker, Reading } from './pipeline.ts';

export interface Case { name: string; input: Reading[]; expect: string[] }
export interface Revision { note: string; apply: (c: Config) => Config; diff: string[]; extraCases?: Case[] }
export interface Spec {
  id: string; title: string; spec: string; author: 'agent' | 'engineer'; owner: string;
  revisions: Revision[]; cases: Case[]; canaryExtras: Reading[];
}

const r = (sample: string, marker: Marker, value: number, unit: string, upload = 1): Reading => ({ sample, marker, value, unit, upload });
const units = (c: Config, add: Record<string, number>): Config => ({ ...c, units: { ...c.units, ...add } });

export const SPECS: Spec[] = [
  {
    id: 'CHG-101', title: 'Accept hs-CRP in mg/dL from the new lab partner', author: 'agent', owner: 'Ben',
    spec: 'The new partner lab sends hs-CRP in mg/dL. Reports stay in mg/L. 1 mg/dL is 10 mg/L.',
    cases: [{ name: '0.45 mg/dL reports as 4.5 mg/L, high', input: [r('T1', 'hs-CRP', 0.45, 'mg/dL')], expect: ['T1 4.5 high'] }],
    canaryExtras: [r('P-1', 'hs-CRP', 0.12, 'mg/dL'), r('P-2', 'hs-CRP', 0.52, 'mg/dL')],
    revisions: [
      { note: 'Agent draft', diff: ['+ units["hs-CRP|mg/dL"] = 0.1'], apply: c => units(c, { 'hs-CRP|mg/dL': 0.1 }) },
      { note: 'Agent revision after the failed check', diff: ['+ units["hs-CRP|mg/dL"] = 10'], apply: c => units(c, { 'hs-CRP|mg/dL': 10 }) },
    ],
  },
  {
    id: 'CHG-102', title: 'Read testosterone sent in nmol/L', author: 'agent', owner: 'Chi',
    spec: 'Some uploads carry testosterone in nmol/L. Convert to ng/dL (multiply by 28.84).',
    cases: [{ name: '20 nmol/L reports as 576.8 ng/dL', input: [r('T1', 'Testosterone', 20, 'nmol/L')], expect: ['T1 576.8 in range'] }],
    canaryExtras: [r('P-1', 'Testosterone', 18, 'nmol/l'), r('P-2', 'Testosterone', 9, 'nmol/l'), r('P-3', 'Testosterone', 25, 'nmol/L')],
    revisions: [
      { note: 'Agent draft', diff: ['+ units["Testosterone|nmol/L"] = 28.84'], apply: c => units(c, { 'Testosterone|nmol/L': 28.84 }) },
      {
        note: 'Agent revision after the rollback', diff: ['+ units["Testosterone|nmol/L"] = 28.84', '+ foldUnitCase = true'],
        apply: c => ({ ...units(c, { 'Testosterone|nmol/L': 28.84 }), foldUnitCase: true }),
        extraCases: [{ name: 'lower-case nmol/l from the canary is read too', input: [r('T2', 'Testosterone', 18, 'nmol/l')], expect: ['T2 519.12 in range'] }],
      },
    ],
  },
  {
    id: 'CHG-103', title: 'Stop duplicate results when a kit is re-uploaded', author: 'agent', owner: 'Dev',
    spec: 'A lab may re-send a corrected result for the same kit. Report one result per marker: the latest upload.',
    cases: [{ name: 'corrected ApoB replaces the first upload', input: [r('T1', 'ApoB', 140, 'mg/dL', 1), r('T1', 'ApoB', 84, 'mg/dL', 2)], expect: ['T1 84 in range'] }],
    canaryExtras: [r('P-1', 'ApoB', 130, 'mg/dL', 1), r('P-1', 'ApoB', 88, 'mg/dL', 2)],
    revisions: [
      { note: 'Agent draft', diff: ['- duplicates = "keep-all"', '+ duplicates = "keep-first"'], apply: c => ({ ...c, duplicates: 'keep-first' }) },
      { note: 'Agent revision after the failed check', diff: ['- duplicates = "keep-all"', '+ duplicates = "keep-latest"'], apply: c => ({ ...c, duplicates: 'keep-latest' }) },
    ],
  },
  {
    id: 'CHG-104', title: 'Tighten the ApoB upper limit to 90 mg/dL', author: 'engineer', owner: 'Ana',
    spec: 'Clinical asks for ApoB above 90 mg/dL to be flagged high.',
    cases: [{ name: 'ApoB 95 is flagged high', input: [r('T1', 'ApoB', 95, 'mg/dL')], expect: ['T1 95 high'] }],
    canaryExtras: [],
    revisions: [{ note: 'Written by hand', diff: ['- ranges.ApoB = [40, 100]', '+ ranges.ApoB = [40, 90]'], apply: c => ({ ...c, ranges: { ...c.ranges, ApoB: [40, 90] } }) }],
  },
];
