export function eligibilityClient({ baseUrl, log, timeoutMs = 1000, attempts = 3, backoffMs = 150 }) {
  return async function check(memberId, { simulate } = {}) {
    for (let attempt = 1; attempt <= attempts; attempt++) {
      const started = Date.now();
      let status = 'timeout';
      try {
        const res = await fetch(`${baseUrl}/partner/v1/eligibility/${encodeURIComponent(memberId)}`, {
          headers: simulate ? { 'x-simulate': simulate } : {},
          signal: AbortSignal.timeout(timeoutMs),
        });
        status = res.status;
        if (res.ok) return normalize(await res.json());
        if (res.status === 404) return { status: 'unknown_member' };
      } catch (err) {
        status = err.name === 'TimeoutError' ? 'timeout' : 'network error';
      } finally {
        log({ memberId, attempt, result: status, ms: Date.now() - started });
      }
      if (attempt < attempts) await new Promise((r) => setTimeout(r, backoffMs * attempt));
    }
    return { status: 'pending' };
  };
}

export function normalize(row) {
  if (row.elig_cd !== 'A' || row.visits_rem < 1) return { status: 'not_covered', planName: row.plan_nm };
  return { status: 'verified', planName: row.plan_nm, copay: row.copay_cents / 100, sessionsLeft: row.visits_rem };
}
