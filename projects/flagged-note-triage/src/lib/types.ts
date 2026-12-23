export type Mode = 'dose' | 'side' | 'negation' | 'exam' | 'followup';
export type Section = 'Subjective' | 'Exam' | 'Assessment' | 'Plan';

export interface Turn {
  who: 'Physician' | 'Patient';
  text: string;
}
export interface Sentence {
  section: Section;
  text: string;
}
export interface Finding {
  mode: Mode;
  /** Index into the note, or -1 when the note leaves something out. */
  sentence: number;
  turn: number | null;
  why: string;
}
export interface Note {
  id: string;
  patient: string;
  visit: string;
  physician: string;
  flag: string;
  transcript: Turn[];
  sentences: Sentence[];
  diagnosed: boolean;
  rewrite: { source: string; checked: string } | null;
  ehrId: string | null;
}

export const MODE_NAME: Record<Mode, string> = {
  dose: 'Wrong medication dose',
  side: 'Wrong side of the body',
  negation: 'Symptom recorded as denied',
  exam: 'Exam finding never performed',
  followup: 'Follow-up order dropped'
};

export const MODE_RULE: Record<Mode, string> = {
  dose: 'Use the last dose the physician states for each medication.',
  side: 'Copy left or right exactly as spoken. Never infer it.',
  negation: 'Never write "denies" for a symptom the patient reported.',
  exam: 'Record an exam finding only when the physician performed that exam.',
  followup: 'Every referral or order spoken in the visit appears in the Plan.'
};
