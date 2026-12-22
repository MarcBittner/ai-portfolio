export async function api(path, body, headers = {}) {
  const res = await fetch(path, body && {
    method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body),
  });
  const data = await res.json().catch(() => ({ error: 'The server did not answer. Try again.' }));
  if (!res.ok) throw new Error(data.error);
  return { ...data, httpStatus: res.status };
}

export const when = ({ date, hour }) => {
  const day = new Date(`${date}T12:00:00Z`).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' });
  return `${day}, ${hour % 12 || 12}:00 ${hour < 12 ? 'AM' : 'PM'} ET`;
};

export const coverageText = (c) => ({
  verified: `Verified: ${c.planName}, ${c.copay ? `$${c.copay} copay` : 'no copay'}, ${c.sessionsLeft} sessions left`,
  not_covered: `Not covered by ${c.planName}. You can still book and pay yourself.`,
  pending: 'Coverage pending. The insurer is not answering, so you can book now and we confirm cost before the session.',
})[c.status];
