import type { FigmaNode } from "./figma.js";

export const SAMPLES: Record<string, { title: string; note: string; tree: FigmaNode }> = {
  booking: {
    title: "Booking card (clean)",
    note: "Every instance maps and every colour is a token.",
    tree: {
      id: "1:1", type: "FRAME", name: "Booking", fill: "#ffffff",
      children: [
        { id: "1:2", type: "INSTANCE", name: "Card", componentName: "Card", properties: { padding: "medium" }, children: [
          { id: "1:3", type: "INSTANCE", name: "Tag", componentName: "Tag/Brand", properties: { theme: "brand" }, children: [{ id: "1:4", type: "TEXT", name: "t", characters: "Top Pro" }] },
          { id: "1:5", type: "INSTANCE", name: "Field", componentName: "TextField", properties: { label: "Zip code" } },
          { id: "1:6", type: "INSTANCE", name: "CTA", componentName: "Button", properties: { theme: "primary", size: "large" }, children: [{ id: "1:7", type: "TEXT", name: "t", characters: "Book now" }] },
        ] },
      ],
    },
  },
  checkout: {
    title: "Checkout (drifted)",
    note: "A deprecated button, a misspelled variant, an off-palette blue and a component the system does not have.",
    tree: {
      id: "2:1", type: "FRAME", name: "Checkout", fill: "#f4f5f7",
      children: [
        { id: "2:2", type: "RECTANGLE", name: "Header bar", fill: "#0a9fd8" },
        { id: "2:3", type: "INSTANCE", name: "Pay", componentName: "PrimaryButton", properties: { big: true }, children: [{ id: "2:4", type: "TEXT", name: "t", characters: "Pay $240" }] },
        { id: "2:5", type: "INSTANCE", name: "Cancel", componentName: "Button", properties: { theme: "Secondary", size: "small" }, children: [{ id: "2:6", type: "TEXT", name: "t", characters: "Cancel" }] },
        { id: "2:7", type: "INSTANCE", name: "Promo", componentName: "Stepper", properties: { steps: "3" } },
      ],
    },
  },
};
