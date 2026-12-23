export type Kind = "hero" | "featureGrid" | "quote" | "callToAction";
export type Source = "sanity" | "contentful";

export interface Prop {
  name: string;
  label: string;
  type: "text" | "long text" | "image URL";
  required: boolean;
  max?: number;
}

export interface Spec {
  kind: Kind;
  component: string;
  guideline: string;
  props: Prop[];
}

const text = (name: string, label: string, max: number, required = true): Prop => ({ name, label, type: "text", required, max });

export const library: Spec[] = [
  {
    kind: "hero",
    component: "Hero",
    guideline: "One per page, first. It carries the page heading. Describe the image for people who cannot see it.",
    props: [
      text("heading", "Heading", 70),
      { name: "body", label: "Intro text", type: "long text", required: true, max: 160 },
      { name: "imageSrc", label: "Image", type: "image URL", required: true },
      text("imageAlt", "Image alt text", 125),
    ],
  },
  {
    kind: "featureGrid",
    component: "FeatureGrid",
    guideline: "Three to six short points. Cards wrap to one column on a phone.",
    props: [
      text("heading", "Heading", 60),
      { name: "items", label: "Features, one per line as Title: detail", type: "long text", required: true },
    ],
  },
  {
    kind: "quote",
    component: "Quote",
    guideline: "A real customer sentence with a name and role. Never edit the words to fit.",
    props: [
      { name: "quote", label: "Quote", type: "long text", required: true, max: 220 },
      text("author", "Name and role", 60),
    ],
  },
  {
    kind: "callToAction",
    component: "CallToAction",
    guideline: "The button says what happens next, such as Start a free trial. Never Click here.",
    props: [
      text("heading", "Heading", 60),
      text("buttonLabel", "Button label", 28),
      text("href", "Button link", 80),
    ],
  },
];

export const specFor = (kind: Kind): Spec => library.find((s) => s.kind === kind)!;

export interface Section {
  id: string;
  kind: Kind;
  props: Record<string, string>;
}

export interface PageContent {
  slug: string;
  title: string;
  description: string;
  sections: Section[];
}
