const FIRST = ["Ada", "Ben", "Cleo", "Dev", "Elif", "Finn", "Gia", "Hugo", "Ines", "Jude", "Kemi", "Leo", "Maya", "Noor", "Omar", "Pia", "Quinn", "Rosa", "Sol", "Tess"];
const LAST = ["Arden", "Bloom", "Castor", "Dale", "Ember", "Frost", "Grove", "Hale", "Ivers", "Juno", "Kestrel", "Lark", "Moss"];

/** The nth invented person. 20 first and 13 last names share no factor, so the first 260 names are all different. */
export function person(n: number): { name: string; email: string; phone: string } {
  const name = `${FIRST[n % FIRST.length]} ${LAST[n % LAST.length]}`;
  return { name, email: `${name.toLowerCase().replace(" ", ".")}${n}@example.com`, phone: `+1 555 0${100 + (n % 100)}` };
}
