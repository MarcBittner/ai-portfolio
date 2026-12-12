export interface Term {
  key: string;
  label: string;
  section: string;
  dtypes: readonly string[];
  query: string;
  pattern: RegExp;
  fmt: (v: string) => string;
  topic: RegExp | null;
  chain: boolean;
  aliases: readonly string[];
  evalType: string;
}

const LEASE = ["ground_lease", "lease_amendment"] as const;
const rx = (p: string) => new RegExp(p.replace(/ /g, "\\s+"), "i");

interface Spec {
  key: string;
  label: string;
  section: string;
  dtypes: readonly string[];
  query: string;
  pattern: string;
  suffix?: string;
  topic?: string;
  chain?: boolean;
  aliases?: readonly string[];
  evalType?: string;
}

const T = (s: Spec): Term => ({
  key: s.key,
  label: s.label,
  section: s.section,
  dtypes: s.dtypes,
  query: s.query,
  pattern: rx(s.pattern),
  fmt: (v) => `${v}${s.suffix ?? ""}`,
  topic: s.topic ? rx(s.topic) : null,
  chain: s.chain ?? false,
  aliases: s.aliases ?? [],
  evalType: s.evalType ?? "",
});

export const TERMS: Term[] = [
  T({ key: "ground_rent", label: "Ground rent per acre per year", section: "Site control", dtypes: LEASE,
    query: "ground rent per acre per year", pattern: String.raw`ground rent (?:of|is) (?<v>\$[\d,]+(?:\.\d+)?) per acre per year`,
    topic: "ground rent", chain: true, aliases: ["ground rent", "rent per acre", "lease rent"] }),
  T({ key: "lease_term", label: "Lease term", section: "Site control", dtypes: LEASE,
    query: "term of this lease years", pattern: String.raw`Term of this Lease shall be (?<v>\d+) years`, suffix: " years",
    topic: "Term of this Lease", chain: true, aliases: ["lease term", "term of the lease", "how long is the lease"] }),
  T({ key: "landowner_termination", label: "Landowner termination right (cure period)", section: "Site control", dtypes: LEASE,
    query: "landowner may terminate lease days notice", pattern: String.raw`terminate this Lease[^.]*?(?<v>\d+) days`, suffix: " days",
    topic: "terminate this Lease", chain: true, aliases: ["landowner terminate", "termination right", "terminate the lease"] }),
  T({ key: "premises_acres", label: "Premises size", section: "Site control", dtypes: ["ground_lease"],
    query: "premises acres", pattern: String.raw`approximately (?<v>\d+) acres`, suffix: " acres",
    aliases: ["how many acres", "premises size"] }),
  T({ key: "assignment_consent", label: "Assignment needs landowner consent", section: "Site control", dtypes: ["ground_lease"],
    query: "assignment consent landowner", pattern: String.raw`may not assign this Lease without Landowner's (?<v>prior written consent)`,
    aliases: ["assign the lease", "assignment"] }),
  T({ key: "purchase_option", label: "Tenant option to purchase the land", section: "Site control", dtypes: LEASE,
    query: "option to purchase premises", pattern: String.raw`(?<v>option to purchase|purchase option)`,
    aliases: ["option to purchase", "purchase the land", "purchase option"], evalType: "ground_lease" }),
  T({ key: "ic_capacity", label: "Interconnection capacity", section: "Interconnection", dtypes: ["interconnection"],
    query: "maximum capacity MW point of interconnection", pattern: String.raw`maximum capacity of (?<v>\d+(?:\.\d+)?) MW`, suffix: " MW",
    aliases: ["interconnection capacity", "capacity", "how many mw"] }),
  T({ key: "ic_security", label: "Network upgrade security", section: "Interconnection", dtypes: ["interconnection"],
    query: "security network upgrades letter of credit", pattern: String.raw`security of (?<v>\$[\d,]+)`,
    aliases: ["network upgrade security", "interconnection security", "interconnection deposit"] }),
  T({ key: "ic_cod_deadline", label: "Commercial operation deadline", section: "Interconnection", dtypes: ["interconnection"],
    query: "commercial operation on or before terminate",
    pattern: String.raw`Commercial Operation must be achieved on or before (?<v>[A-Z][a-z]+ \d{1,2}, \d{4})`,
    aliases: ["commercial operation deadline", "cod deadline"] }),
  T({ key: "ic_withdrawal_penalty", label: "Withdrawal penalty", section: "Interconnection", dtypes: ["interconnection"],
    query: "withdrawal penalty fee", pattern: String.raw`withdrawal (?:penalty|fee)[^.]*?(?<v>\$[\d,]+)`,
    aliases: ["withdrawal penalty", "withdrawal fee"] }),
  T({ key: "ppa_price", label: "Offtake price per MWh", section: "Offtake", dtypes: ["ppa"],
    query: "contract price per MWh delivered energy", pattern: String.raw`Contract Price of (?<v>\$[\d,]+(?:\.\d+)?) per MWh`, suffix: "/MWh",
    aliases: ["ppa price", "price per mwh", "contract price"] }),
  T({ key: "ppa_term", label: "Offtake delivery term", section: "Offtake", dtypes: ["ppa"],
    query: "delivery term years", pattern: String.raw`Delivery Term is (?<v>\d+) years`, suffix: " years",
    aliases: ["ppa term", "delivery term"] }),
  T({ key: "ppa_curtailment_cap", label: "Curtailment cap", section: "Offtake", dtypes: ["ppa"],
    query: "curtailment cap hours", pattern: String.raw`curtailment[^.]*?(?<v>\d+\s*(?:hours|percent|%))`,
    aliases: ["curtailment cap", "curtailment limit"] }),
  T({ key: "permit_commence", label: "Permit: construction must start within", section: "Permits", dtypes: ["permit"],
    query: "permit expire construction commences", pattern: String.raw`commences within (?<v>\d+) months`, suffix: " months",
    aliases: ["permit expir", "construction start deadline"] }),
  T({ key: "decommissioning_bond", label: "Decommissioning bond amount", section: "Permits", dtypes: ["permit", "ground_lease"],
    query: "decommissioning bond security amount", pattern: String.raw`decommissioning[^.]*?bond[^.]*?(?<v>\$[\d,]+)`,
    aliases: ["decommissioning bond", "decommissioning security"], evalType: "permit" }),
  T({ key: "lien_amount", label: "Deed of trust amount", section: "Title", dtypes: ["title"],
    query: "deed of trust securing lender", pattern: String.raw`Deed of Trust securing (?<v>\$[\d,]+)`,
    aliases: ["deed of trust", "mortgage", "lien"] }),
  T({ key: "easement_width", label: "Pipeline easement width", section: "Title", dtypes: ["title"],
    query: "pipeline easement feet width", pattern: String.raw`easement (?<v>\d+) feet`, suffix: " feet",
    aliases: ["easement width", "pipeline easement"] }),
];

export const BY_KEY: Record<string, Term> = Object.fromEntries(TERMS.map((t) => [t.key, t]));
