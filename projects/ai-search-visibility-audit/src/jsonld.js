const REQUIRED = {
  Product: ['name', 'offers'],
  Offer: ['price', 'priceCurrency'],
  Article: ['headline', 'datePublished', 'author'],
  FAQPage: ['mainEntity'],
  HowTo: ['name', 'step'],
  Organization: ['name'],
};

export function checkJsonLd(text) {
  if (!String(text).trim()) return { ok: false, type: null, problems: ['No structured data on this page.'] };
  let doc;
  try {
    doc = JSON.parse(text);
  } catch (e) {
    return { ok: false, type: null, problems: [`Not valid JSON, so the whole block is ignored: ${e.message}`] };
  }
  if (!doc || typeof doc !== 'object' || Array.isArray(doc)) return { ok: false, type: null, problems: ['Expected one JSON object.'] };
  const problems = [];
  if (!/^https?:\/\/schema\.org\/?$/.test(doc['@context'] || '')) problems.push('@context must be https://schema.org.');
  if (!doc['@type']) problems.push('@type is missing.');
  walk(doc, problems, 0);
  return { ok: !problems.length, type: typeof doc['@type'] === 'string' ? doc['@type'] : null, problems };
}

function walk(node, problems, depth) {
  if (depth > 6 || !node || typeof node !== 'object') return;
  if (Array.isArray(node)) return node.forEach((n) => walk(n, problems, depth + 1));
  const type = node['@type'];
  if (typeof type === 'string' && Object.hasOwn(REQUIRED, type)) {
    for (const field of REQUIRED[type]) {
      if (node[field] === undefined || node[field] === '') problems.push(`${type} needs "${field}".`);
    }
  }
  Object.values(node).forEach((n) => walk(n, problems, depth + 1));
}
