import { XMLParser, XMLValidator } from 'fast-xml-parser';

const REPEATED = new Set([
  'filters', 'rules', 'conditions', 'assignmentItems', 'decisions', 'assignments', 'recordUpdates',
  'customErrors', 'customErrorMessages', 'inputAssignments', 'objectPermissions', 'userPermissions',
  'recordLookups', 'recordCreates', 'recordDeletes', 'loops', 'actionCalls', 'subflows', 'screens',
  'waits', 'collectionProcessors', 'transforms', 'apexPluginCalls', 'scheduledPaths', 'formulas',
]);

const parser = new XMLParser({
  parseTagValue: false,
  trimValues: true,
  ignoreAttributes: true,
  isArray: (name) => REPEATED.has(name),
});

export function parseXml(text: string, root: string): any {
  const valid = XMLValidator.validate(text);
  if (valid !== true) throw new Error(`not well-formed XML (line ${valid.err.line}: ${valid.err.msg})`);
  const doc = parser.parse(text);
  if (doc[root] === undefined) throw new Error(`expected a <${root}> document`);
  return doc[root] || {};
}

export const escapeXml = (s: string) =>
  s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
