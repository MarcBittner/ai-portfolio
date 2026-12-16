import { readFileSync } from 'fs';
import { join } from 'path';
import Ajv, { ValidateFunction } from 'ajv';

export interface ReportInput {
  reportId: string;
  patientId: string;
  patientName: string;
  orderId: string;
  labName: string;
  panel: string;
  externalId: string;
  interpretation: string;
  issued: string;
}

export function buildDiagnosticReport(i: ReportInput): Record<string, unknown> {
  return {
    resourceType: 'DiagnosticReport',
    id: i.reportId,
    identifier: [{ system: 'urn:example:synthetic-lab-result-id', value: i.externalId }],
    basedOn: [{ reference: `ServiceRequest/${i.orderId}` }],
    status: 'final',
    category: [
      { coding: [{ system: 'http://terminology.hl7.org/CodeSystem/v2-0074', code: 'GE', display: 'Genetics' }] },
    ],
    code: { text: i.panel },
    subject: { reference: `Patient/${i.patientId}`, display: i.patientName },
    effectiveDateTime: i.issued,
    issued: i.issued,
    performer: [{ display: i.labName }],
    conclusion: i.interpretation,
  };
}

let validator: ValidateFunction | undefined;

export const fhirValidatorReady = (): boolean => validator !== undefined;

export function fhirValidator(): ValidateFunction {
  if (validator) return validator;
  const schema = JSON.parse(readFileSync(join(__dirname, 'fhir', 'fhir.schema.json'), 'utf8'));
  delete schema.$schema;
  delete schema.id;
  const ajv = new Ajv({ strict: false, validateFormats: false, unicodeRegExp: false, allErrors: true });
  ajv.addSchema(schema, 'fhir');
  const v = ajv.getSchema('fhir#/definitions/DiagnosticReport');
  if (!v) throw new Error('DiagnosticReport definition not found in fhir.schema.json');
  validator = v;
  return v;
}
