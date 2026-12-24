import { XMLParser, XMLValidator } from 'fast-xml-parser';

export class MetadataError extends Error {}

const parser = new XMLParser({
  parseTagValue: false,
  ignoreAttributes: true,
  isArray: (name) =>
    ['sharingCriteriaRules', 'sharingOwnerRules', 'criteriaItems', 'objectPermissions', 'userPermissions'].includes(name)
});

function xml(path, text, rootName) {
  const valid = XMLValidator.validate(text);
  if (valid !== true) throw new MetadataError(`${path}: line ${valid.err.line}: ${valid.err.msg}`);
  const root = parser.parse(text)[rootName];
  if (root === undefined) throw new MetadataError(`${path}: expected a <${rootName}> document`);
  return root || {};
}

const nameOf = (path, suffix) => path.split('/').pop().slice(0, -suffix.length);

const TARGETS = {
  role: false,
  roleAndSubordinates: true,
  roleAndSubordinatesInternal: true
};

function target(path, node, roles) {
  const [kind, role] = Object.entries(node || {})[0] || [];
  if (!(kind in TARGETS)) throw new MetadataError(`${path}: share target <${kind}> is not modelled by this check`);
  if (!roles[role]) throw new MetadataError(`${path}: role ${role} does not exist`);
  return { role, subordinates: TARGETS[kind], internalOnly: kind === 'roleAndSubordinatesInternal' };
}

function sharingRule(path, node, type, roles) {
  if (node.booleanFilter) throw new MetadataError(`${path}: booleanFilter is not modelled by this check`);
  const rule = { name: node.fullName, label: node.label || node.fullName, type, to: target(path, node.sharedTo, roles) };
  if (type === 'owner') {
    rule.from = target(path, node.sharedFrom, roles);
  } else {
    rule.criteria = (node.criteriaItems || []).map(({ field, operation, value }) => {
      if (!['Status', 'Contains_PII__c'].includes(field)) {
        throw new MetadataError(`${path}: criteria field ${field} is not in the sample case data`);
      }
      if (!['equals', 'notEqual'].includes(operation)) {
        throw new MetadataError(`${path}: operation ${operation} is not modelled by this check`);
      }
      return { field, operation, value: String(value) };
    });
    if (!rule.criteria.length) throw new MetadataError(`${path}: rule ${rule.name} has no criteria`);
  }
  return rule;
}

export function apexSharing(source) {
  const code = source.replace(/\/\*[\s\S]*?\*\/|\/\/[^\n]*|'(?:\\.|[^'\\\n])*'/g, ' ');
  const declared = code.match(/\b(with|without|inherited)\s+sharing\s+(?:virtual\s+|abstract\s+)?class\b/i);
  return {
    sharing: declared ? declared[1].toLowerCase() : 'unstated',
    readsCase: /\bFROM\s+Case\b/i.test(code),
    source
  };
}

export function buildOrg(files) {
  const org = { sharing: null, roles: {}, permissionSets: {}, rules: [], apex: {} };
  const paths = Object.keys(files).sort();

  for (const path of paths.filter((p) => p.endsWith('.role-meta.xml'))) {
    const node = xml(path, files[path], 'Role');
    const id = nameOf(path, '.role-meta.xml');
    org.roles[id] = { label: node.name || id, parent: node.parentRole || null };
  }
  for (const [id, role] of Object.entries(org.roles)) {
    const seen = new Set([id]);
    for (let p = role.parent; p; p = org.roles[p].parent) {
      if (!org.roles[p]) throw new MetadataError(`role ${id}: parent ${p} does not exist`);
      if (seen.has(p)) throw new MetadataError(`role ${id}: the hierarchy loops`);
      seen.add(p);
    }
  }

  for (const path of paths) {
    const text = files[path];
    if (path.endsWith('.permissionset-meta.xml')) {
      const node = xml(path, text, 'PermissionSet');
      const id = nameOf(path, '.permissionset-meta.xml');
      const onCase = (node.objectPermissions || []).find((o) => o.object === 'Case') || {};
      org.permissionSets[id] = {
        label: node.label || id,
        read: onCase.allowRead === 'true',
        viewAll: onCase.viewAllRecords === 'true',
        modifyAll: onCase.modifyAllRecords === 'true',
        viewAllData: (node.userPermissions || []).some((u) => u.name === 'ViewAllData' && u.enabled === 'true')
      };
    } else if (path.endsWith('.object-meta.xml')) {
      const node = xml(path, text, 'CustomObject');
      const values = ['Private', 'Read', 'ReadWrite'];
      const { sharingModel: internal, externalSharingModel: external } = node;
      if (!values.includes(internal) || !values.includes(external)) {
        throw new MetadataError(`${path}: sharingModel and externalSharingModel must be Private, Read or ReadWrite`);
      }
      org.sharing = { internal, external };
    } else if (path.endsWith('.sharingRules-meta.xml')) {
      const node = xml(path, text, 'SharingRules');
      const other = Object.keys(node).find((k) => !['sharingCriteriaRules', 'sharingOwnerRules'].includes(k));
      if (other) throw new MetadataError(`${path}: <${other}> is not modelled by this check`);
      for (const r of node.sharingCriteriaRules || []) org.rules.push(sharingRule(path, r, 'criteria', org.roles));
      for (const r of node.sharingOwnerRules || []) org.rules.push(sharingRule(path, r, 'owner', org.roles));
    } else if (path.endsWith('.cls')) {
      org.apex[nameOf(path, '.cls')] = apexSharing(text);
    }
  }
  if (!org.sharing) throw new MetadataError('Case object metadata is missing');
  return org;
}
