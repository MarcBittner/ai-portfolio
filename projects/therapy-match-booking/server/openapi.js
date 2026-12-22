const op = (summary, ...codes) => ({ summary, responses: Object.fromEntries(codes.map((c) => [c, { description: String(c) }])) });

export const openapi = {
  openapi: '3.0.3',
  info: { title: 'Therapy match and booking API', version: '1.0.0' },
  paths: {
    '/api/options': { get: op('States, concerns, languages and sample members', 200) },
    '/api/eligibility': { post: op('Check coverage with the insurer. Returns verified, not_covered or pending', 201, 400, 422) },
    '/api/matches': { post: op('Therapists licensed in the member state, ranked with reasons', 200, 400, 404) },
    '/api/bookings': { post: op('Book a time. Requires an Idempotency-Key header', 201, 200, 400, 404, 409, 422) },
    '/api/bookings/{id}/verify': { post: op('Retry a pending coverage check', 200, 404) },
    '/api/care-team': { get: op('Bookings and recent insurer calls', 200) },
    '/api/reset': { post: op('Clear demo data', 200) },
  },
};
