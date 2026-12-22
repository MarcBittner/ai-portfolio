export const STATES = { NY: 'New York', TX: 'Texas', CA: 'California' };

export const CONCERNS = ['Anxiety', 'Depression', 'Stress and burnout', 'Relationships', 'Grief', 'Sleep'];

export const TIMES = ['any', 'morning', 'afternoon', 'evening'];

export const LANGUAGES = ['English', 'Spanish', 'Mandarin'];

export const SAMPLE_MEMBERS = [
  { label: 'Maya, New York', memberId: 'MBR-1001', state: 'NY' },
  { label: 'Jordan, Texas', memberId: 'MBR-2002', state: 'TX' },
  { label: 'Sam, California', memberId: 'MBR-3003', state: 'CA' },
];

const p = (id, name, licence, states, focus, languages, hours, days) =>
  ({ id, name, licence, states, focus, languages, hours, days });

export const PROVIDERS = [
  p('t1', 'Dana Whitfield', 'LCSW', ['NY'], ['Anxiety', 'Stress and burnout', 'Sleep'], ['English'], [9, 18], [1, 3]),
  p('t2', 'Luis Ortega', 'LMHC', ['NY', 'TX'], ['Anxiety', 'Depression', 'Relationships'], ['English', 'Spanish'], [13, 19], [2, 4]),
  p('t3', 'Priya Raman', 'PsyD', ['CA', 'NY'], ['Depression', 'Grief'], ['English'], [10, 15], [3, 5]),
  p('t4', 'Wei Zhang', 'LMFT', ['CA'], ['Relationships', 'Stress and burnout'], ['English', 'Mandarin'], [11, 17], [1, 2]),
  p('t5', 'Renee Baptiste', 'LPC', ['TX'], ['Grief', 'Depression', 'Sleep'], ['English'], [8, 12], [2, 6]),
  p('t6', 'Marcus Hale', 'LCSW', ['TX', 'CA'], ['Anxiety', 'Stress and burnout'], ['English', 'Spanish'], [16, 20], [1, 4]),
];
