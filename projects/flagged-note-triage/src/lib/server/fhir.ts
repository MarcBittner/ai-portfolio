import { createHash } from 'node:crypto';
import type { Note } from '../types';

export function documentReference(note: Note) {
  const text = note.sentences.map((s) => `${s.section}: ${s.text}`).join('\n');
  return {
    resourceType: 'DocumentReference',
    status: 'current',
    docStatus: 'final',
    identifier: [{ system: 'urn:example:visit-note', value: `${note.id}-${createHash('sha256').update(text).digest('hex').slice(0, 12)}` }],
    type: { coding: [{ system: 'http://loinc.org', code: '11506-3', display: 'Progress note' }] },
    subject: { display: note.patient },
    author: [{ display: note.physician }],
    description: note.visit,
    content: [{ attachment: { contentType: 'text/plain', data: Buffer.from(text).toString('base64') } }]
  };
}

/** Stand-in EHR with FHIR conditional create: the same identifier never makes a second document. */
export class SandboxEhr {
  private docs = new Map<string, string>();

  create(doc: ReturnType<typeof documentReference>): { id: string; created: boolean } {
    const key = doc.identifier[0].value;
    const found = this.docs.get(key);
    if (found) return { id: found, created: false };
    const id = `DocumentReference/${this.docs.size + 1001}`;
    this.docs.set(key, id);
    return { id, created: true };
  }
}
