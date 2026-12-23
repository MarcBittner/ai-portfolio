import type { Note, Section, Turn } from '../types';

const P = (text: string): Turn => ({ who: 'Physician', text });
const Q = (text: string): Turn => ({ who: 'Patient', text });
const lines = (...rows: [Section, string][]) => rows.map(([section, text]) => ({ section, text }));
const blank = { diagnosed: false, rewrite: null, ehrId: null };

export function seed(): Note[] {
  return [
    {
      ...blank, id: 'n1', patient: 'Patient A', visit: 'Diabetes follow-up', physician: 'Dr. Rivera',
      flag: 'The metformin dose is wrong. I increased it in the room.',
      transcript: [
        P('Your sugars are still running high on metformin.'),
        Q('I take it every morning and every night. No nausea at all.'),
        P("Good. Then we'll go from metformin 500 mg to 1000 mg twice a day."),
        P("I'll also order an A1c in three months.")
      ],
      sentences: lines(
        ['Subjective', 'Reports taking metformin morning and night.'],
        ['Assessment', 'Type 2 diabetes, not at goal.'],
        ['Plan', 'Continue metformin 500 mg twice daily.'],
        ['Plan', 'Repeat A1c in three months.']
      )
    },
    {
      ...blank, id: 'n2', patient: 'Patient B', visit: 'Knee pain', physician: 'Dr. Okafor',
      flag: 'Wrong knee. This would have gone to imaging for the wrong leg.',
      transcript: [
        P('Tell me about the knee.'),
        Q('My right knee has been swelling since I twisted it on the stairs.'),
        P("There is some swelling in the right knee. I'll order an x-ray."),
        Q('Okay.')
      ],
      sentences: lines(
        ['Subjective', 'Swelling after twisting injury on stairs.'],
        ['Exam', 'Effusion noted in the left knee.'],
        ['Assessment', 'Knee sprain, rule out fracture.'],
        ['Plan', 'Obtain x-ray.']
      )
    },
    {
      ...blank, id: 'n3', patient: 'Patient C', visit: 'Blood pressure check', physician: 'Dr. Haddad',
      flag: 'The patient told me about chest tightness. The note says the opposite.',
      transcript: [
        P('How have you been since we started lisinopril 10 mg?'),
        Q('Mostly fine, but I get chest tightness when I climb stairs.'),
        P('Let me listen to your heart.'),
        P("I'm going to refer you to cardiology this week.")
      ],
      sentences: lines(
        ['Subjective', 'Denies chest tightness.'],
        ['Exam', 'Heart with regular rate and no murmur.'],
        ['Assessment', 'Hypertension.'],
        ['Plan', 'Continue lisinopril 10 mg daily.'],
        ['Plan', 'Refer to cardiology.']
      )
    },
    {
      ...blank, id: 'n4', patient: 'Patient D', visit: 'Video visit, cough', physician: 'Dr. Rivera',
      flag: 'This was a video visit. I never listened to the lungs.',
      transcript: [
        P('I can see and hear you. How long has the cough been going?'),
        Q('About five days. No fever.'),
        P('It sounds viral. Rest, fluids, and call if you get short of breath.')
      ],
      sentences: lines(
        ['Subjective', 'Cough for five days.'],
        ['Subjective', 'Denies fever.'],
        ['Exam', 'Lungs clear to auscultation bilaterally.'],
        ['Assessment', 'Viral upper respiratory infection.'],
        ['Plan', 'Supportive care; return if short of breath.']
      )
    },
    {
      ...blank, id: 'n5', patient: 'Patient E', visit: 'Annual physical', physician: 'Dr. Okafor',
      flag: 'My eye referral is missing. The front desk never got it.',
      transcript: [
        P('Any changes in vision?'),
        Q('Reading has been harder lately.'),
        P("Let's refer you to ophthalmology, and I'll order a lipid panel.")
      ],
      sentences: lines(
        ['Subjective', 'Reports more difficulty reading.'],
        ['Assessment', 'Health maintenance; vision change.'],
        ['Plan', 'Obtain fasting lipid panel.']
      )
    }
  ];
}
