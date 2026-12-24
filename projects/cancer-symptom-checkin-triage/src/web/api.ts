export async function gql<T>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
  const res = await fetch("/graphql", { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ query, variables }) });
  const body = await res.json().catch(() => null);
  if (!body) throw new Error("The server did not answer. Try again in a few seconds.");
  if (body.errors) throw new Error(body.errors[0].message);
  return Object.values(body.data)[0] as T;
}
