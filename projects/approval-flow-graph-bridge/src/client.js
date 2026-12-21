export function makeGraphCall(transport, creds = { client_id: "flow-runtime", client_secret: "demo-secret" }) {
  const tokens = new Map();
  async function token(scope) {
    const hit = tokens.get(scope);
    if (hit && hit.exp > Date.now()) return hit.value;
    const r = await transport("POST", "/auth/token", {}, { ...creds, scope });
    if (r.status !== 200) throw new Error(`token request failed: ${JSON.stringify(r.body)}`);
    tokens.set(scope, { value: r.body.access_token, exp: Date.now() + 500_000 });
    return r.body.access_token;
  }
  return async (method, path, body, scope) => {
    const t = await token(scope);
    return transport(method, path, { authorization: `Bearer ${t}` }, body);
  };
}
