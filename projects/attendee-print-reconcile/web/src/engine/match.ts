import { firstNames, norm, normCompany, spelled } from "./text";

export interface Identity {
  first: string;
  last: string;
  title: string;
  company: string;
  email: string;
}
export type Verdict = { is: "same" | "ask" | "different"; why: string };

const eq = (a: string, b: string) => a !== "" && a === b;

/** An exact name, or a known short form, plus a second matching fact joins two rows. Anything near is a question. */
export function samePerson(a: Identity, b: Identity): Verdict {
  const last = spelled(norm(a.last), norm(b.last)), first = firstNames(norm(a.first), norm(b.first));
  const email = eq(a.email.toLowerCase(), b.email.toLowerCase());
  const ca = normCompany(a.company), cb = normCompany(b.company);
  if (last === "equal" && first === "equal") {
    if (email) return { is: "same", why: "same name and email" };
    if (eq(ca, cb)) {
      if (eq(norm(a.title), norm(b.title))) return { is: "same", why: "same name, company and title" };
      return { is: "ask", why: "Same name and company, but the job title and the email differ." };
    }
    if (!ca || !cb) return { is: "ask", why: "Same name, but one of the rows has no company to compare." };
    return { is: "different", why: "same name, another company" };
  }
  const near = (last !== "no" && first !== "no");
  if (near && (email || eq(ca, cb))) return { is: "ask", why: `The names are one slip apart, at the same ${email ? "email" : "company"}.` };
  if (email && first === "equal") return { is: "ask", why: "Same email and first name, but another last name. A new surname, or two people who share a mailbox." };
  return { is: "different", why: "" };
}
