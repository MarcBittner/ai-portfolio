import { createHmac, timingSafeEqual } from 'crypto';

export interface Lab {
  code: string;
  name: string;
  panel: string;
  turnaroundDays: number;
  priceCents: number;
}

export const LABS: Lab[] = [
  { code: 'QF', name: 'Quillfeather Diagnostics (fictional)', panel: 'Hereditary cancer panel, 30 genes (invented)', turnaroundDays: 10, priceCents: 24900 },
  { code: 'BM', name: 'Brindlemoor Genetics (fictional)', panel: 'Cardiac genetics panel, 24 genes (invented)', turnaroundDays: 14, priceCents: 39900 },
  { code: 'TM', name: 'Tallowmere Clinical Lab (fictional)', panel: 'Pharmacogenomic panel, 12 genes (invented)', turnaroundDays: 7, priceCents: 17900 },
];

export const labByCode = (code: string): Lab | undefined => LABS.find((l) => l.code === code);

const signingKey = (code: string): string => `synthetic-demo-signing-key-${code.toLowerCase()}`;

export function signBody(labCode: string, body: string | Buffer): string {
  return 'sha256=' + createHmac('sha256', signingKey(labCode)).update(body).digest('hex');
}

export function verifySignature(labCode: string, body: string | Buffer, signature: string | undefined): boolean {
  if (!signature) return false;
  const want = Buffer.from(signBody(labCode, body));
  const got = Buffer.from(signature);
  return want.length === got.length && timingSafeEqual(want, got);
}

export const INTERPRETATIONS = [
  'No pathogenic variant identified (invented result)',
  'Variant of uncertain significance in one gene (invented result)',
  'Pathogenic variant identified, genetic counselling suggested (invented result)',
];

export interface LabResultPayload {
  externalId: string;
  labRef: string;
  patientHint: string;
  status: 'final';
  issued: string;
  panel: string;
  interpretation: string;
}

export function resultPayload(lab: Lab, labRef: string, patientHint: string, n: number, issued = new Date()): LabResultPayload {
  return {
    externalId: `RES-${labRef}`,
    labRef,
    patientHint,
    status: 'final',
    issued: issued.toISOString(),
    panel: lab.panel,
    interpretation: INTERPRETATIONS[n % INTERPRETATIONS.length],
  };
}
