// Sessions wait here until the server has them. The id travels with each one, so sending twice adds nothing.
export async function flush(queue, send) {
  const waiting = [];
  const sent = [];
  const refused = [];
  for (const item of queue) {
    try {
      const res = await send(item);
      if (res.ok) sent.push({ item, body: await res.json() });
      else if (res.status >= 400 && res.status < 500 && res.status !== 429) refused.push({ item, status: res.status });
      else waiting.push(item);
    } catch {
      waiting.push(item);
    }
  }
  return { waiting, sent, refused };
}
