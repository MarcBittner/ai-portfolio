export const routeFor = (path: string): string =>
  '/' +
  path
    .replace(/^\/sitecore\/content\/Site\/Home\/?/, '')
    .toLowerCase()
    .replace(/[^a-z0-9/]+/g, '-');

export const contentfulId = (guid: string): string => guid.replace(/[{}-]/g, '').toLowerCase();

export const fieldId = (name: string): string =>
  name
    .split(/\s+/)
    .map((w, i) => (i ? w[0].toUpperCase() + w.slice(1).toLowerCase() : w.toLowerCase()))
    .join('');
