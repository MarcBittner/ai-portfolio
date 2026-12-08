// Logs carry ids, intents and decisions. Member words and identity data are masked before they are stored.
export function redact(text: string): string {
  return text
    .replace(/\b\d{3}[-.\s]?\d{2}[-.\s]?\d{4}\b/g, "[ssn]")
    .replace(/\b(?:\d[ -]?){13,16}\b/g, "[card]")
    .replace(/\b\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b/g, "[phone]")
    .replace(/\b[\w.+-]+@[\w-]+\.\w+\b/g, "[email]")
    .replace(/\b\d{5}\b/g, "[zip]")
    .replace(/\$\s?\d[\d,]*(\.\d\d)?/g, "[amount]");
}
