// Runs in the browser and in Node: the door scanner verifies passes with only the public key.
export type Pass = { id: string; night: string; guest: string; kind: string };

const ALG = { name: "ECDSA", namedCurve: "P-256" } as const;
const SIGN = { name: "ECDSA", hash: "SHA-256" } as const;

const toB64 = (b: ArrayBuffer | Uint8Array) =>
  btoa(String.fromCharCode(...new Uint8Array(b as ArrayBuffer))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const fromB64 = (s: string) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/")), (c) => c.charCodeAt(0));

export async function newKeyPair() {
  const pair = await crypto.subtle.generateKey(ALG, true, ["sign", "verify"]);
  return {
    privateKey: await crypto.subtle.exportKey("jwk", pair.privateKey),
    publicKey: await crypto.subtle.exportKey("jwk", pair.publicKey),
  };
}

export async function signPass(pass: Pass, privateKey: JsonWebKey): Promise<string> {
  const key = await crypto.subtle.importKey("jwk", privateKey, ALG, false, ["sign"]);
  const body = new TextEncoder().encode(JSON.stringify(pass));
  return `${toB64(body)}.${toB64(await crypto.subtle.sign(SIGN, key, body))}`;
}

export async function readPass(token: string, publicKey: JsonWebKey): Promise<Pass | null> {
  try {
    const [body, sig] = token.split(".");
    const key = await crypto.subtle.importKey("jwk", publicKey, ALG, false, ["verify"]);
    const bytes = fromB64(body);
    if (!(await crypto.subtle.verify(SIGN, key, fromB64(sig), bytes))) return null;
    return JSON.parse(new TextDecoder().decode(bytes)) as Pass;
  } catch {
    return null;
  }
}
