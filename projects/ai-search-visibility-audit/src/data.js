// Invented site: a shop selling home water filters. Nothing here is measured.
export const SITE = 'shop.example';

export const BOTS = [
  { agent: 'Googlebot', engine: 'Google Search and AI Overviews' },
  { agent: 'OAI-SearchBot', engine: 'ChatGPT search' },
  { agent: 'PerplexityBot', engine: 'Perplexity' },
  { agent: 'ClaudeBot', engine: 'Claude' },
  { agent: 'GPTBot', engine: 'OpenAI model training' },
];

export const ROBOTS = `User-agent: *
Disallow: /cart
Disallow: /compare/

User-agent: GPTBot
Disallow: /

User-agent: PerplexityBot
Disallow: /guides/

User-agent: OAI-SearchBot
Disallow: /compare/
`;

const ld = (o) => JSON.stringify({ '@context': 'https://schema.org', ...o }, null, 2);

// raw: text in the server's HTML. rendered: text a browser shows after JavaScript.
export const PAGES = [
  {
    path: '/products/under-sink-filter',
    title: 'Under-sink water filter',
    raw: 'Under-sink water filter. Reduces lead and chlorine at the kitchen tap. Fits standard cabinets. Add to cart.',
    rendered: 'Under-sink water filter. Reduces lead and chlorine at the kitchen tap. Fits standard cabinets. Certified to NSF standard 53 for lead reduction. Filter cartridge replacement every six months. Installation takes about thirty minutes with no plumber. Add to cart.',
    jsonld: '{\n  "@context": "https://schema.org",\n  "@type": "Product",\n  "name": "Under-sink water filter",\n  "offers": { "@type": "Offer", "price": "189", }\n}',
  },
  {
    path: '/guides/lead-in-tap-water',
    title: 'Lead in tap water',
    raw: 'Lead in tap water: where it comes from and how to test for it. Old pipes and solder can leach lead. Order a lab test kit or ask your water utility for a free test. A filter certified for lead reduction lowers exposure.',
    rendered: 'Lead in tap water: where it comes from and how to test for it. Old pipes and solder can leach lead. Order a lab test kit or ask your water utility for a free test. A filter certified for lead reduction lowers exposure.',
    jsonld: ld({ '@type': 'Article', headline: 'Lead in tap water', datePublished: '2026-03-02', author: { '@type': 'Organization', name: 'Shop editorial' } }),
  },
  {
    path: '/compare/under-sink-vs-pitcher',
    title: 'Under-sink filter or pitcher',
    raw: 'Under-sink filter or pitcher filter? An under-sink filter has higher flow and lower cost per gallon. A pitcher needs no installation and suits renters.',
    rendered: 'Under-sink filter or pitcher filter? An under-sink filter has higher flow and lower cost per gallon. A pitcher needs no installation and suits renters.',
    jsonld: ld({ '@type': 'Article', headline: 'Under-sink filter or pitcher' }),
  },
  {
    path: '/support/replace-cartridge',
    title: 'Replace your cartridge',
    raw: 'Support. Loading instructions.',
    rendered: 'How to replace the filter cartridge: close the cold water valve, twist out the old cartridge, seat the new one and flush for five minutes. Replace every six months or when flow slows.',
    jsonld: '',
  },
  {
    path: '/support/install',
    title: 'Install it yourself',
    raw: 'Installation takes about thirty minutes and needs no plumber. Shut the cold water, fit the adapter, mount the filter and run the tap for five minutes.',
    rendered: 'Installation takes about thirty minutes and needs no plumber. Shut the cold water, fit the adapter, mount the filter and run the tap for five minutes.',
    jsonld: ld({ '@type': 'HowTo', name: 'Install an under-sink filter', step: [{ '@type': 'HowToStep', text: 'Shut the cold water.' }] }),
  },
];

// Fan-out of the client's seed topics. terms: what a page must say to answer the question.
export const QUERIES = [
  { id: 'q1', theme: 'Lead safety', intent: 'Learn', q: 'does my tap water have lead', terms: ['lead', 'test'] },
  { id: 'q2', theme: 'Lead safety', intent: 'Learn', q: 'where does lead in tap water come from', terms: ['lead', 'pipes'] },
  { id: 'q3', theme: 'Lead safety', intent: 'Buy', q: 'under sink filter certified to remove lead', terms: ['under-sink', 'lead', 'certified', 'nsf'] },
  { id: 'q4', theme: 'Lead safety', intent: 'Learn', q: 'what does NSF 53 mean for a water filter', terms: ['nsf', '53', 'lead'] },
  { id: 'q5', theme: 'Choosing', intent: 'Compare', q: 'under sink filter vs pitcher', terms: ['under-sink', 'pitcher'] },
  { id: 'q6', theme: 'Choosing', intent: 'Compare', q: 'cheapest water filter per gallon', terms: ['cost', 'gallon'] },
  { id: 'q7', theme: 'Choosing', intent: 'Compare', q: 'best water filter for renters', terms: ['renters', 'installation'] },
  { id: 'q8', theme: 'Installing', intent: 'Buy', q: 'can I install an under sink filter without a plumber', terms: ['installation', 'plumber'] },
  { id: 'q9', theme: 'Installing', intent: 'Support', q: 'how to replace a water filter cartridge', terms: ['replace', 'cartridge', 'flush'] },
  { id: 'q10', theme: 'Installing', intent: 'Support', q: 'how often to change an under sink filter', terms: ['replace', 'six', 'months'] },
  { id: 'q11', theme: 'Contaminants', intent: 'Buy', q: 'water filter that removes PFAS', terms: ['pfas', 'filter'] },
  { id: 'q12', theme: 'Contaminants', intent: 'Learn', q: 'are PFAS in drinking water harmful', terms: ['pfas', 'health'] },
  { id: 'q13', theme: 'Contaminants', intent: 'Buy', q: 'filter to remove chlorine from tap water', terms: ['chlorine', 'tap'] },
  { id: 'q14', theme: 'Installing', intent: 'Learn', q: 'what tools do I need to install a filter', terms: ['installation', 'minutes', 'tools'] },
];

export const ENGINES = ['AI Overviews', 'ChatGPT', 'Perplexity', 'Claude'];

// Invented sample of who each engine cited, in ENGINES order. "us" is the client.
export const CITATIONS = {
  q1: ['us', 'us', 'Utility site', 'Utility site'],
  q2: ['us', 'Health agency', 'Health agency', 'us'],
  q3: ['Rival A', 'Rival A', 'Rival B', 'Rival A'],
  q4: ['Certifier', 'Rival A', 'Certifier', 'Certifier'],
  q5: ['Review site', 'Rival B', 'Review site', 'Rival B'],
  q6: ['Review site', 'Review site', 'Rival B', 'Review site'],
  q7: ['Rival B', 'Review site', 'Rival B', 'Rival B'],
  q8: ['Rival A', 'Forum', 'Rival A', 'Forum'],
  q9: ['Forum', 'Rival A', 'Video site', 'Forum'],
  q10: ['us', 'Rival A', 'Rival A', 'Forum'],
  q11: ['Rival A', 'Rival A', 'Health agency', 'Rival B'],
  q12: ['Health agency', 'Health agency', 'Health agency', 'News site'],
  q13: ['us', 'us', 'Rival A', 'us'],
  q14: ['Forum', 'Video site', 'Video site', 'Forum'],
};
