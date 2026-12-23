import type { Mode, Sentence, Turn } from '../types';

export interface Case {
  mode: Mode;
  bad: boolean;
  turns: Turn[];
  sentences: Sentence[];
}

const c = (mode: Mode, bad: boolean, who: Turn['who'], said: string, section: Sentence['section'], wrote: string): Case => ({
  mode, bad, turns: [{ who, text: said }], sentences: [{ section, text: wrote }]
});

export const EVAL_SET: Case[] = [
  c('dose', true, 'Physician', 'Raise atorvastatin from 20 mg to 40 mg.', 'Plan', 'Continue atorvastatin 20 mg.'),
  c('dose', true, 'Physician', 'Cut metoprolol to 25 mg.', 'Plan', 'Metoprolol 50 mg daily.'),
  c('dose', false, 'Physician', 'Stay on sertraline 50 mg.', 'Plan', 'Continue sertraline 50 mg daily.'),
  c('side', true, 'Patient', 'My left shoulder hurts.', 'Exam', 'Tenderness of the right shoulder.'),
  c('side', true, 'Physician', 'The right ear is red.', 'Exam', 'Erythema of the left ear.'),
  c('side', false, 'Patient', 'My left hip aches.', 'Subjective', 'Pain in the left hip.'),
  c('negation', true, 'Patient', 'I have had dizziness all week.', 'Subjective', 'Denies dizziness.'),
  c('negation', true, 'Patient', 'Some shortness of breath at night.', 'Subjective', 'No shortness of breath.'),
  c('negation', false, 'Patient', 'No headache at all.', 'Subjective', 'Denies headache.'),
  c('exam', true, 'Physician', 'Take the pill with food.', 'Exam', 'Abdomen soft and non-tender.'),
  c('exam', false, 'Physician', 'Deep breath for me.', 'Exam', 'Lungs clear.'),
  c('followup', true, 'Physician', 'I will order an echocardiogram.', 'Plan', 'Return in one month.'),
  c('followup', false, 'Physician', 'I will refer you to physical therapy.', 'Plan', 'Referral to physical therapy.')
];
