// Only a file named in a signed release list starts. The same code runs in the page and in the tests.
export const hex = (buffer) => [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
export const fromBase64 = (text) => Uint8Array.from(atob(text.trim()), (c) => c.charCodeAt(0));

// Ed25519 by the browser's own crypto. Returns null where the browser does not have it.
export async function browserCheck(publicKey, signature, listBytes) {
  let key;
  try {
    key = await crypto.subtle.importKey("raw", publicKey, { name: "Ed25519" }, false, ["verify"]);
  } catch (error) {
    if (error.name === "NotSupportedError") return null;
    throw error;
  }
  return crypto.subtle.verify({ name: "Ed25519" }, key, signature, listBytes);
}

// Returns the fingerprint of the file, the signed one, and why the file may not start (or null).
export async function checkFile({ file, bytes, listText, signature, publicKey, check = browserCheck }) {
  const fingerprint = hex(await crypto.subtle.digest("SHA-256", bytes));
  const listBytes = new TextEncoder().encode(listText);
  if (!(await check(publicKey, signature, listBytes))) {
    return { fingerprint, signed: null, refused: "list" };
  }
  const entry = JSON.parse(listText).builds.find((b) => b.file === file);
  const signed = entry ? entry.sha256 : null;
  return { fingerprint, signed, refused: signed === fingerprint ? null : "file" };
}
