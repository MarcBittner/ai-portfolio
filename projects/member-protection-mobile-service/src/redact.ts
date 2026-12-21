import { createHash } from "node:crypto";

export function maskEmail(v: string): string {
  const [user = "", domain = ""] = v.split("@");
  const [host = "", ...tld] = domain.split(".");
  return `${user.slice(0, 1)}***@${host.slice(0, 1)}***.${tld.join(".")}`;
}

export function maskPhone(v: string): string {
  const d = v.replace(/\D/g, "");
  return `***-***-${d.slice(-2).padStart(2, "*")}`;
}

export function maskAddress(v: string): string {
  const parts = v.split(",").map((s) => s.trim());
  return parts.length > 1 ? `*** ${parts.slice(1).join(", ")}` : "***";
}

export function fingerprint(v: string): string {
  return createHash("sha256").update(v.trim().toLowerCase()).digest("hex").slice(0, 16);
}

const EMAIL = /[\w.+-]+@[\w-]+(\.[\w-]+)+/g;
const PHONE = /\+?\d[\d\s().-]{8,}\d/g;

export function scrub(text: string): string {
  return text.replace(EMAIL, (m) => maskEmail(m)).replace(PHONE, (m) => maskPhone(m));
}
