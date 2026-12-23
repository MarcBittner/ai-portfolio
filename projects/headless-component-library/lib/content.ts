import type { Kind } from "./model";

export interface Block {
  id: string;
  kind: Kind;
  values: Record<string, string>;
}

export interface Draft {
  slug: string;
  title: string;
  description: string;
  blocks: Block[];
}

// Invented marketing site for an invented invoicing product.
export const drafts: Draft[] = [
  {
    slug: "/",
    title: "Invoicing software for finance teams",
    description: "Send invoices, chase late payments and close the month from one place. Built for finance teams of five to fifty.",
    blocks: [
      {
        id: "home-hero",
        kind: "hero",
        values: {
          heading: "Get paid without chasing anyone",
          body: "Invoices go out on time, reminders send themselves and your books stay current.",
          imageSrc: "/dashboard.svg",
          imageAlt: "",
        },
      },
      {
        id: "home-features",
        kind: "featureGrid",
        values: {
          heading: "What your team stops doing by hand",
          items: "Reminders: Polite follow-ups go out on the day you choose.\nMatching: Bank lines are matched to open invoices.\nReporting: Month-end totals are ready before you ask.",
        },
      },
      {
        id: "home-quote",
        kind: "quote",
        values: { quote: "We closed March two days early and nobody stayed late.", author: "Sample customer, finance lead" },
      },
      {
        id: "home-cta",
        kind: "callToAction",
        values: { heading: "See it with your own invoices", buttonLabel: "Click here", href: "/signup" },
      },
    ],
  },
  {
    slug: "/pricing",
    title: "Pricing for invoicing software",
    description: "One price per finance seat, with reminders and bank matching included. Cancel at the end of any month.",
    blocks: [
      {
        id: "price-hero",
        kind: "hero",
        values: {
          heading: "One price per seat",
          body: "Everything is included. No setup fee and no contract.",
          imageSrc: "/dashboard.svg",
          imageAlt: "Invoice list showing paid and overdue totals",
        },
      },
      {
        id: "price-features",
        kind: "featureGrid",
        values: {
          heading: "Included in every seat",
          items: "Reminders: Unlimited scheduled follow-ups.\nBank matching: Daily import from your bank.\nSupport: Replies within one working day.",
        },
      },
      {
        id: "price-cta",
        kind: "callToAction",
        values: { heading: "Try it for 14 days", buttonLabel: "Start a free trial", href: "/signup" },
      },
    ],
  },
];
