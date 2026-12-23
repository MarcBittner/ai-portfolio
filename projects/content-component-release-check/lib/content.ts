// Shapes follow Contentful's Content Delivery API: sys.id, sys.contentType, fields.
export type Surface = "Marketing site" | "Account portal" | "Checkout";

export type ContentTypeId = "hero" | "planCard" | "notice";

export type Entry = {
  sys: { id: string; contentType: { sys: { id: ContentTypeId } } };
  fields: Record<string, string | undefined>;
};

export type PlacedEntry = Entry & { title: string; surfaces: Surface[] };

export type FieldDef = { id: string; required: boolean; options?: string[] };

export const contentModel: Record<ContentTypeId, { name: string; component: string; fields: FieldDef[] }> = {
  hero: {
    name: "Hero",
    component: "Hero",
    fields: [
      { id: "heading", required: true },
      { id: "body", required: false },
      { id: "imageAlt", required: false },
      { id: "ctaLabel", required: true },
    ],
  },
  planCard: {
    name: "Plan card",
    component: "PlanCard",
    fields: [
      { id: "planName", required: true },
      { id: "price", required: true },
      { id: "summary", required: false },
      { id: "badge", required: false, options: ["", "Popular", "New"] },
    ],
  },
  notice: {
    name: "Notice",
    component: "Notice",
    fields: [
      { id: "message", required: true },
      { id: "tone", required: true, options: ["info", "warning", "promo"] },
    ],
  },
};

const entry = (
  id: string,
  type: ContentTypeId,
  title: string,
  surfaces: Surface[],
  fields: Entry["fields"],
): PlacedEntry => ({ sys: { id, contentType: { sys: { id: type } } }, title, surfaces, fields });

export const sampleEntries: PlacedEntry[] = [
  entry("hero-spring", "hero", "Spring home page hero", ["Marketing site"], {
    heading: "Plan your energy use",
    body: "See what each room costs before the bill arrives.",
    imageAlt: "A kitchen lit by warm lamps",
    ctaLabel: "Compare plans",
  }),
  entry("hero-portal", "hero", "Portal welcome hero", ["Account portal"], {
    heading: "Welcome back",
    body: "Your usage is down 8% on last month.",
    ctaLabel: "View usage",
  }),
  entry("plan-basic", "planCard", "Basic plan", ["Marketing site", "Checkout"], {
    planName: "Basic",
    price: "$9 a month",
    summary: "Monthly usage report.",
  }),
  entry("plan-home", "planCard", "Home plan", ["Marketing site", "Account portal", "Checkout"], {
    planName: "Home",
    price: "$19 a month",
    summary: "Room by room tracking and alerts.",
    badge: "Popular",
  }),
  entry("notice-renewal", "notice", "Renewal reminder", ["Account portal", "Checkout"], {
    message: "Your plan renews on the 1st.",
    tone: "info",
  }),
  entry("notice-offer", "notice", "Two months free banner", ["Marketing site", "Checkout"], {
    message: "Two months free on yearly billing.",
    tone: "promo",
  }),
];
