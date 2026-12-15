const stored = sessionStorage.getItem('ng-sid');
export const sid: string = stored ?? `w-${crypto.randomUUID()}`;
if (!stored) sessionStorage.setItem('ng-sid', sid);

export async function gql<T = any>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
  const r = await fetch('/graphql', {
    method: 'POST',
    headers: { 'content-type': 'application/json', 'x-demo-session': sid },
    body: JSON.stringify({ query, variables }),
  });
  const j = await r.json();
  if (j.errors?.length) throw new Error(j.errors[0].message);
  return j.data as T;
}
