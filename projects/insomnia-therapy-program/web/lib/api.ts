export type Patient = {
  id: string;
  name: string;
  week: number;
  weeks: number;
  checkedInThisWeek: boolean;
  lesson: { week: number; title: string; body: string; done: boolean };
  sleepWindow: {
    bedtime: string;
    wakeTime: string;
    minutes: number;
    efficiency: number | null;
    nights: number;
    nextChange: number;
    reason: string;
  };
  nights: { date: string; minutesInBed: number; minutesAsleep: number }[];
  scores: { week: number; score: number; severity: string }[];
};

export type Saved = { patient: Patient; duplicate: boolean };

export type Outcomes = {
  outcomes: {
    id: string;
    name: string;
    sponsor: string;
    week: number;
    baseline: number | null;
    latest: number | null;
    status: string;
    nightsLogged: number;
    flags: string[];
  }[];
  partnerReport: {
    sponsor: string;
    enrolled: number;
    measured: number;
    suppressed: boolean;
    meanChange: number | null;
    responderPercent: number | null;
    remissionPercent: number | null;
  }[];
};

export type Health = {
  accessHealth: {
    targetPercent: number;
    successPercent: number | null;
    operations: { name: string; calls: number; rejected: number; errors: number; p95Ms: number }[];
  };
};

const PATIENT = `id name week weeks checkedInThisWeek
  lesson { week title body done }
  sleepWindow { bedtime wakeTime minutes efficiency nights nextChange reason }
  nights { date minutesInBed minutesAsleep }
  scores { week score severity }`;

export const Q = {
  Patients: `query Patients { patients { id name week } }`,
  Session: `query Session($id: ID!) { patient(id: $id) { ${PATIENT} } }`,
  LogNight: `mutation LogNight($id: ID!, $bed: Int!, $asleep: Int!, $key: String!) {
    logNight(patientId: $id, minutesInBed: $bed, minutesAsleep: $asleep, key: $key) { duplicate patient { ${PATIENT} } } }`,
  CheckIn: `mutation CheckIn($id: ID!, $week: Int!, $sleep: [Int!]!, $mood: [Int!]!, $key: String!) {
    submitCheckIn(patientId: $id, week: $week, sleep: $sleep, mood: $mood, key: $key) { duplicate patient { ${PATIENT} } } }`,
  CompleteLesson: `mutation CompleteLesson($id: ID!, $week: Int!) {
    completeLesson(patientId: $id, week: $week) { duplicate patient { ${PATIENT} } } }`,
  Outcomes: `query Outcomes {
    outcomes { id name sponsor week baseline latest status nightsLogged flags }
    partnerReport { sponsor enrolled measured suppressed meanChange responderPercent remissionPercent } }`,
  AccessHealth: `query AccessHealth { accessHealth { targetPercent successPercent operations { name calls rejected errors p95Ms } } }`,
  Reset: `mutation Reset { resetSampleData }`,
};

export async function gql<T>(name: keyof typeof Q, variables: Record<string, unknown> = {}): Promise<T> {
  const response = await fetch("/graphql", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ query: Q[name], variables, operationName: name }),
  }).catch(() => null);
  if (!response?.ok) throw new Error("The service did not answer. Your entry is still here, so try again.");
  const body = await response.json();
  if (body.errors?.length) throw new Error(body.errors[0].message);
  return body.data as T;
}

export const newKey = () => `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
