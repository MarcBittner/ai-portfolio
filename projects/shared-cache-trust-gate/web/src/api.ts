async function answer(response: Response) {
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) {
    throw new Error(body?.detail ?? "The server did not answer as expected. Try again in a moment.");
  }
  return body;
}

export async function get(path: string) {
  return answer(await reach(path));
}

export async function post(path: string, body: unknown, signal?: AbortSignal) {
  const init = { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(body), signal };
  let response = await reach(path, init);
  for (let wait = 2000; response.status === 429 && wait <= 16000 && !signal?.aborted; wait *= 2) {
    await new Promise((done) => setTimeout(done, wait));
    response = await reach(path, init);
  }
  return answer(response);
}

async function reach(path: string, init?: RequestInit) {
  try {
    return await fetch(path, { ...init, signal: AbortSignal.any([AbortSignal.timeout(60_000), ...(init?.signal ? [init.signal] : [])]) });
  } catch (error) {
    if (init?.signal?.aborted) throw error;
    throw new Error("The server cannot be reached. Your files are still here. Try again in a moment.");
  }
}
