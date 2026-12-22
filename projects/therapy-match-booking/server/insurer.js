import { Router } from 'express';

// Stands in for an outside insurer API, with its own field names, so the adapter has something real to translate.
const MEMBERS = {
  'MBR-1001': { elig_cd: 'A', plan_nm: 'Harbor Health PPO', copay_cents: 2500, visits_rem: 12 },
  'MBR-2002': { elig_cd: 'A', plan_nm: 'Employer assistance program', copay_cents: 0, visits_rem: 6 },
  'MBR-3003': { elig_cd: 'I', plan_nm: 'Lapsed marketplace plan', copay_cents: null, visits_rem: 0 },
};

export function insurer() {
  const router = Router();
  router.get('/partner/v1/eligibility/:member', (req, res) => {
    if (req.get('x-simulate') === 'outage') return res.status(503).json({ fault: 'UPSTREAM_UNAVAILABLE' });
    const row = MEMBERS[req.params.member];
    if (!row) return res.status(404).json({ fault: 'MBR_NOT_FOUND' });
    res.json(row);
  });
  return router;
}
