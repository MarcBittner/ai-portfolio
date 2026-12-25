# Claims

- "Story pages are built ahead of time." | app/[edition]/[slug]/page.tsx:13 | npm run build listed the story pages as prerendered
- "Publishing a correction marks that story's page in each edition to be rebuilt on its next visit." | app/api/corrections/route.ts:12 | local: POST correction, then the EMEA page showed the new dateModified
- "A copy points search engines home." | lib/seo.ts:16 | live EMEA story showed the US address in mainEntityOfPage; npm test
- "A story syndicated to another edition names its home edition as canonical and lists the editions that carry it as language alternates, so search engines are asked to index one copy." | lib/seo.ts:16 | npm test
- "One record feeds the correction outputs." | lib/corrections.ts:21 | local: after a correction, /api/articles showed it and /feeds/us did not
- "The correction is picked, not typed." | lib/corrections.ts:25 | local: POST with a text note was rejected
- "There is no sign-in, so anyone can publish one." | app/api/corrections/route.ts:5 | local POST with no credentials published
- "The player loads only now." | components/LazyExplainer.tsx:6 | live: the script chunk was requested after the button press

## Not run

- Pressing Asia RSS feed, news sitemap and REST API on the live page: links counted, not opened.

## Pictures

Pending.
