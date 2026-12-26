import type { Deal, Step } from "./engine";

const s = (id: string, label: string, channel: Step["channel"], by: Step["by"], job: Step["job"], o: Partial<Step> = {}): Step =>
  ({ id, label, channel, by, job, direction: "out", consent: true, disclosed: true, person: true, fallback: true, ...o });

export const CAPACITY = 12;
export const sampleDeals = (): Deal[] => [
  { id: "collections", name: "Regional bank, card collections", region: "US Northeast", market: "US", value: 1_900_000, now: 15, helped: 35, hours: 16, decision: 3, start: 12, sponsor: true, risk: false, dated: true, flow: [
    s("a", "AI calls about the missed payment", "voice", "ai", "talk", { consent: false }),
    s("b", "AI takes the card number", "voice", "ai", "card", { direction: "in" }),
    s("c", "Receipt", "sms", "system", "notify")] },
  { id: "approval", name: "Payments firm, payment approval", region: "Benelux", market: "EU", value: 1_200_000, now: 20, helped: 40, hours: 12, decision: 6, start: 10, sponsor: true, risk: true, dated: false, flow: [
    s("a", "AI warns about an unusual payment", "whatsapp", "ai", "talk", { disclosed: false }),
    s("b", "Customer approves with a code", "sms", "system", "approve_payment")] },
  { id: "hardship", name: "Auto lender, payment plans", region: "US South", market: "US", value: 750_000, now: 20, helped: 40, hours: 10, decision: 4, start: 10, sponsor: true, risk: true, dated: true, flow: [
    s("a", "Reminder with a link to chat", "sms", "system", "notify"),
    s("b", "AI agrees a new payment plan", "sms", "ai", "change_terms", { direction: "in", person: false }),
    s("c", "Plan in writing", "email", "system", "notify")] },
  { id: "disputes", name: "Digital bank, dispute chat", region: "UK", market: "UK", value: 620_000, now: 25, helped: 45, hours: 8, decision: 3, start: 8, sponsor: true, risk: true, dated: true, flow: [
    s("a", "AI collects the facts of the dispute", "whatsapp", "ai", "talk", { direction: "in" }),
    s("b", "Identity check", "app", "system", "login"),
    s("c", "Case number", "email", "system", "notify")] },
  { id: "claims", name: "Insurer, claim updates", region: "DACH", market: "EU", value: 480_000, now: 30, helped: 45, hours: 6, decision: 4, start: 8, sponsor: true, risk: true, dated: true, flow: [
    s("a", "AI tells the customer where the claim stands", "rcs", "ai", "talk"),
    s("b", "Person takes over on request", "voice", "person", "talk")] },
  { id: "offers", name: "Savings bank, rate offers", region: "UK", market: "UK", value: 400_000, now: 20, helped: 40, hours: 8, decision: 5, start: 4, sponsor: true, risk: false, dated: true, flow: [
    s("a", "Rate offer", "sms", "system", "marketing", { consent: false }),
    s("b", "AI answers questions", "whatsapp", "ai", "talk", { direction: "in" })] },
  { id: "servicer", name: "Mortgage servicer, reminders", region: "US West", market: "US", value: 350_000, now: 30, helped: 50, hours: 6, decision: 1, start: 6, sponsor: true, risk: true, dated: true, flow: [
    s("a", "Payment reminder", "sms", "system", "notify"),
    s("b", "Link to pay", "sms", "system", "pay_page")] },
  { id: "login", name: "Broker app, sign-in codes", region: "APAC", market: "Other", value: 300_000, now: 50, helped: 60, hours: 12, decision: 3, start: 6, sponsor: true, risk: false, dated: false, flow: [
    s("a", "Sign-in code", "sms", "system", "login")] },
  { id: "onboarding", name: "Credit union group, loan onboarding", region: "US Southwest", market: "US", value: 260_000, now: 20, helped: 45, hours: 6, decision: 2, start: 8, sponsor: true, risk: true, dated: true, flow: [
    s("a", "AI asks for the missing papers", "sms", "ai", "talk", { direction: "in" }),
    s("b", "Upload link", "email", "system", "notify")] },
  { id: "wealth", name: "Wealth manager, review meetings", region: "UK", market: "UK", value: 140_000, now: 40, helped: 50, hours: 4, decision: 6, start: 8, sponsor: true, risk: true, dated: true, flow: [
    s("a", "Invitation to the yearly review", "email", "system", "notify"),
    s("b", "AI finds a time", "email", "ai", "talk", { direction: "in" })] },
];
