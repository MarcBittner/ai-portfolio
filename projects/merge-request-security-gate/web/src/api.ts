import type { Explanation, MergeRequest } from './types'

const FIELDS = `iid title author sourceBranch headSha state mergeable
  jobs { stage name status detail }
  findings { id scanner severity title path line code fixedCode dismissalReason onTarget blocking }
  rules { name passed detail }
  events { id actor message }`

export async function gql<T>(query: string, variables: Record<string, unknown> = {}): Promise<T> {
  const res = await fetch('/graphql', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ query, variables }),
  })
  if (!res.ok) throw new Error(`The server answered ${res.status}.`)
  const body = await res.json()
  if (body.errors?.length) throw new Error(body.errors[0].message)
  return body.data as T
}

export const loadAll = () =>
  gql<{ mergeRequests: MergeRequest[] }>(`{ mergeRequests { ${FIELDS} } }`).then((d) => d.mergeRequests)

interface Target { iid: number; headSha: string; role: string }

export function change(name: 'approve' | 'pushFix' | 'merge', t: Target) {
  return gql(`mutation($iid: Int!, $headSha: String!, $role: String!) {
    ${name}(iid: $iid, headSha: $headSha, role: $role) { mergeRequest { iid } } }`, { ...t })
}

export function dismiss(t: Target, findingId: string, reason: string) {
  return gql(`mutation($iid: Int!, $headSha: String!, $role: String!, $findingId: ID!, $reason: String!) {
    dismissFinding(iid: $iid, headSha: $headSha, role: $role, findingId: $findingId, reason: $reason) { mergeRequest { iid } } }`,
    { ...t, findingId, reason })
}

export const explain = (findingId: string) =>
  gql<{ explainFinding: { explanation: Explanation } }>(
    'mutation($findingId: ID!) { explainFinding(findingId: $findingId) { explanation { text source } } }',
    { findingId },
  ).then((d) => d.explainFinding.explanation)

export const reset = () => gql('mutation { resetSample { ok } }')
