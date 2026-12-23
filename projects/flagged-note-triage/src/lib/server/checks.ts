import type { Finding, Mode, Sentence, Turn } from '../types';

const DRUGS = ['metformin', 'lisinopril', 'atorvastatin', 'metoprolol', 'sertraline', 'levothyroxine'];
const PARTS = ['knee', 'shoulder', 'hip', 'ankle', 'wrist', 'ear', 'eye'];
const SYMPTOMS = ['chest pain', 'chest tightness', 'shortness of breath', 'dizziness', 'nausea', 'headache', 'fever'];
const EXAMS: { finding: RegExp; performed: RegExp; name: string }[] = [
  { finding: /lungs? (are )?clear|auscultation/i, performed: /listen to your (lungs|chest)|deep breath/i, name: 'lung exam' },
  { finding: /regular rate|no murmur/i, performed: /listen to your heart/i, name: 'heart exam' },
  { finding: /abdomen (is )?(soft|non-tender)/i, performed: /press on your (belly|stomach|abdomen)/i, name: 'abdominal exam' }
];
const ORDERS = ['ophthalmology', 'cardiology', 'physical therapy', 'echocardiogram', 'x-ray', 'a1c', 'lipid panel'];
const ORDERING = /\b(refer|referral|order|ordering|send you|schedule)\b/i;
const NEGATED = /\b(no|not|never|haven't|hasn't|don't|denies|without)\b[^.?!,;]{0,40}$/i;

const doses = (s: string) => [...s.matchAll(/(\d+(?:\.\d+)?)\s?(mg|mcg)\b/gi)].map((m) => `${m[1]} ${m[2].toLowerCase()}`);
const word = (w: string) => new RegExp(`\\b${w}\\b`, 'i');

function reported(symptom: string, turns: Turn[]): number {
  return turns.findIndex((t) => {
    if (t.who !== 'Patient') return false;
    const at = t.text.toLowerCase().indexOf(symptom);
    return at >= 0 && !NEGATED.test(t.text.slice(0, at));
  });
}

function doseCheck(s: Sentence, i: number, turns: Turn[]): Finding | null {
  for (const drug of DRUGS) {
    if (!word(drug).test(s.text)) continue;
    const said = doses(s.text).at(-1);
    let turn = -1;
    turns.forEach((t, n) => {
      if (t.who === 'Physician' && word(drug).test(t.text) && doses(t.text).length) turn = n;
    });
    if (!said || turn < 0) continue;
    const ordered = doses(turns[turn].text).at(-1)!;
    if (ordered !== said) return { mode: 'dose', sentence: i, turn, why: `The note says ${drug} ${said}. The physician ordered ${ordered}.` };
  }
  return null;
}

function sideCheck(s: Sentence, i: number, turns: Turn[]): Finding | null {
  for (const part of PARTS) {
    const m = s.text.match(new RegExp(`\\b(left|right) ${part}\\b`, 'i'));
    if (!m) continue;
    const side = m[1].toLowerCase();
    const other = side === 'left' ? 'right' : 'left';
    const has = (sd: string) => turns.findIndex((t) => word(`${sd} ${part}`).test(t.text));
    if (has(side) < 0 && has(other) >= 0) {
      return { mode: 'side', sentence: i, turn: has(other), why: `The note says ${side} ${part}. The visit only mentions the ${other} ${part}.` };
    }
  }
  return null;
}

function negationCheck(s: Sentence, i: number, turns: Turn[]): Finding | null {
  if (!/^(denies|no )/i.test(s.text)) return null;
  for (const symptom of SYMPTOMS) {
    if (!s.text.toLowerCase().includes(symptom)) continue;
    const turn = reported(symptom, turns);
    if (turn >= 0) return { mode: 'negation', sentence: i, turn, why: `The note records no ${symptom}. The patient reported it.` };
  }
  return null;
}

function examCheck(s: Sentence, i: number, turns: Turn[]): Finding | null {
  if (s.section !== 'Exam') return null;
  for (const exam of EXAMS) {
    if (exam.finding.test(s.text) && !turns.some((t) => t.who === 'Physician' && exam.performed.test(t.text))) {
      return { mode: 'exam', sentence: i, turn: null, why: `The note reports a ${exam.name}. Nothing in the visit shows one was done.` };
    }
  }
  return null;
}

function followupCheck(sentences: Sentence[], turns: Turn[]): Finding[] {
  const plan = sentences.filter((s) => s.section === 'Plan').map((s) => s.text.toLowerCase()).join(' ');
  const out: Finding[] = [];
  turns.forEach((t, turn) => {
    if (t.who !== 'Physician' || !ORDERING.test(t.text)) return;
    for (const order of ORDERS) {
      if (word(order).test(t.text) && !plan.includes(order)) {
        out.push({ mode: 'followup', sentence: -1, turn, why: `The physician ordered ${order}. The Plan does not mention it.` });
      }
    }
  });
  return out;
}

const PER_SENTENCE: Partial<Record<Mode, (s: Sentence, i: number, t: Turn[]) => Finding | null>> = {
  dose: doseCheck,
  side: sideCheck,
  negation: negationCheck,
  exam: examCheck
};

export const ALL_MODES: Mode[] = ['dose', 'side', 'negation', 'exam', 'followup'];

export function check(sentences: Sentence[], turns: Turn[], modes: Iterable<Mode> = ALL_MODES): Finding[] {
  const out: Finding[] = [];
  for (const mode of modes) {
    if (mode === 'followup') out.push(...followupCheck(sentences, turns));
    else sentences.forEach((s, i) => {
      const f = PER_SENTENCE[mode]!(s, i, turns);
      if (f) out.push(f);
    });
  }
  return out;
}
