import { BOTS, PAGES, QUERIES, ENGINES, CITATIONS, ROBOTS, SITE } from './data.js';
import { parseRobots, access } from './robots.js';
import { checkJsonLd } from './jsonld.js';

// The bots that feed live answers. GPTBot gathers training data, so blocking it is the client's choice.
const ANSWER_BOTS = BOTS.filter((b) => b.agent !== 'GPTBot');

const words = (text) => String(text).toLowerCase().match(/[a-z0-9]+(?:-[a-z0-9]+)*/g) || [];
const covered = (terms, text) => {
  const have = new Set(words(text));
  return terms.filter((t) => have.has(t));
};

export const ACTIONS = {
  unblock: { label: 'Unblock', order: 0, why: 'The page answers it, but robots.txt shuts out an answer engine.' },
  render: { label: 'Fix rendering', order: 1, why: 'The answer appears only after JavaScript runs. Google runs it; most AI crawlers do not.' },
  create: { label: 'Create page', order: 2, why: 'No page covers it.' },
  optimize: { label: 'Optimize', order: 3, why: 'The closest page covers only part of it.' },
  earn: { label: 'Earn citation', order: 4, why: 'Readable and on topic, but others are cited more.' },
  keep: { label: 'Keep', order: 5, why: 'Readable, on topic and already cited.' },
};

function bestPage(terms) {
  const scored = PAGES.map((page) => ({
    page,
    full: covered(terms, `${page.title} ${page.rendered}`),
    raw: covered(terms, `${page.title} ${page.raw}`),
  })).sort((a, b) => b.full.length - a.full.length || b.raw.length - a.raw.length);
  return scored[0].full.length * 2 > terms.length ? scored[0] : null;
}

export function audit({ robots = ROBOTS, serverRender = false } = {}) {
  const groups = parseRobots(robots);
  const rows = QUERIES.map((query) => {
    const cited = CITATIONS[query.id];
    const share = cited.filter((c) => c === 'us').length;
    const hit = bestPage(query.terms);
    const row = { ...query, cited, share, path: null, missing: query.terms, blocked: [], answerable: false };
    if (!hit) return { ...row, action: 'create' };
    const seen = serverRender ? hit.full : hit.raw;
    row.path = hit.page.path;
    row.missing = query.terms.filter((t) => !hit.full.includes(t));
    row.blocked = ANSWER_BOTS.filter((b) => !access(groups, b.agent, hit.page.path).allowed).map((b) => b.agent);
    row.answerable = !row.missing.length && !row.blocked.length && seen.length === query.terms.length;
    let action = 'keep';
    if (row.blocked.length) action = 'unblock';
    else if (seen.length < hit.full.length) action = 'render';
    else if (row.missing.length) action = 'optimize';
    else if (share * 2 < ENGINES.length) action = 'earn';
    return { ...row, action };
  }).sort((a, b) => ACTIONS[a.action].order - ACTIONS[b.action].order || a.share - b.share);

  const pages = PAGES.map((page) => ({
    path: page.path,
    title: page.title,
    access: Object.fromEntries(BOTS.map((b) => [b.agent, access(groups, b.agent, page.path)])),
    rawWords: words(serverRender ? page.rendered : page.raw).length,
    renderedWords: words(page.rendered).length,
    jsonld: page.jsonld,
    check: checkJsonLd(page.jsonld),
  }));

  const slots = QUERIES.length * ENGINES.length;
  const rivals = {};
  for (const name of Object.values(CITATIONS).flat()) rivals[name] = (rivals[name] || 0) + 1;

  return {
    site: SITE,
    robots,
    serverRender,
    engines: ENGINES,
    bots: BOTS,
    actions: ACTIONS,
    rows,
    pages,
    summary: {
      questions: rows.length,
      answerable: rows.filter((r) => r.answerable).length,
      technical: rows.filter((r) => r.action === 'unblock' || r.action === 'render').length,
      cited: rivals.us || 0,
      slots,
      shareOfCitations: Object.entries(rivals)
        .map(([name, n]) => ({ name: name === 'us' ? SITE : name, you: name === 'us', pct: Math.round((100 * n) / slots) }))
        .sort((a, b) => b.pct - a.pct),
    },
  };
}

export function brief(id, options) {
  const result = audit(options);
  const row = result.rows.find((r) => r.id === id);
  if (!row) return null;
  const related = result.rows.filter((r) => r.theme === row.theme && r.id !== row.id && (row.path ? r.path === row.path : !r.path));
  const page = result.pages.find((p) => p.path === row.path);
  const slug = row.q.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const target = row.path || `/guides/${slug}`;
  const type = row.intent === 'Support' ? 'HowTo' : row.intent === 'Buy' && row.path?.startsWith('/products/') ? 'Product' : 'Article';
  const shape = {
    Product: { name: page?.title, offers: { '@type': 'Offer', price: '[price]', priceCurrency: 'USD' } },
    HowTo: { name: row.q, step: [{ '@type': 'HowToStep', text: '[first step]' }] },
    Article: { headline: row.q, datePublished: '[date]', author: { '@type': 'Organization', name: '[publisher]' } },
  }[type];

  const technical = [];
  for (const bot of row.blocked) technical.push(`Let ${bot} read ${row.path} (robots.txt says "${page.access[bot].rule}").`);
  if (page && page.rawWords < page.renderedWords) technical.push(`Send the text in the server HTML: ${page.rawWords} of ${page.renderedWords} words arrive without JavaScript.`);
  if (page && !page.check.ok) technical.push(...page.check.problems);

  const writer = [`Answer "${row.q}" in the first two sentences under a heading that asks it.`];
  if (row.missing.length) writer.push(`Cover these, which the page does not say yet: ${row.missing.join(', ')}. State only what the client can prove.`);
  if (related.length) writer.push(`Answer these on the same page: ${related.map((r) => `"${r.q}"`).join(', ')}.`);
  const others = [...new Set(row.cited.filter((c) => c !== 'us'))];
  if (others.length) writer.push(`Read the sources the engines cite for this today: ${others.join(', ')}.`);

  return [
    `CONTENT AND TECHNICAL BRIEF`,
    `Question: ${row.q}`,
    `Intent: ${row.intent} | Theme: ${row.theme} | Cited today: ${row.share} of ${row.cited.length} engines`,
    `Page: ${target}${row.path ? '' : ' (new)'}`,
    `Action: ${result.actions[row.action].label}`,
    '',
    'For developers',
    ...(technical.length ? technical : ['No blocker found.']).map((t) => `- ${t}`),
    '',
    'For the copywriter',
    ...writer.map((t) => `- ${t}`),
    '',
    'JSON-LD to add (replace the [brackets])',
    JSON.stringify({ '@context': 'https://schema.org', '@type': type, ...shape }, null, 2),
    '',
    'How we will know',
    '- Re-ask this question in each engine four weeks after release and record who is cited.',
  ].join('\n');
}
