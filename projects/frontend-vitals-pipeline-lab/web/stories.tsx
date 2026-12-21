import type { ReactNode } from "react";
import { Button, TextField } from "./ds";

export interface Story {
  id: string;
  title: string;
  note: string;
  render: (broken: boolean) => ReactNode;
  source: { good: string; broken: string };
}

export const STORIES: Story[] = [
  {
    id: "button-icon",
    title: "Button: icon-only",
    note: "The prop type requires either visible text or a label, so the accessible name cannot be forgotten. The broken variant is a raw button without one.",
    render: (broken) =>
      broken ? (
        <button type="button" className="btn danger">
          <svg width="12" height="12" aria-hidden="true">
            <path d="M1 1L11 11M11 1L1 11" stroke="#fff" strokeWidth="2" />
          </svg>
        </button>
      ) : (
        <Button variant="danger" label="Delete row" />
      ),
    source: {
      good: '<Button variant="danger" label="Delete row" />',
      broken: '<button className="btn danger"><span>✕</span></button>',
    },
  },
  {
    id: "textfield",
    title: "TextField: label, hint, error",
    note: "Label, hint and error are wired with generated ids, and the error announces itself. The broken variant has a visible word next to it that is not tied to the input.",
    render: (broken) =>
      broken ? (
        <div>
          <span>Email</span> <input />
        </div>
      ) : (
        <TextField
          label="Email"
          hint="We only use it for the receipt."
          error="Enter a valid address."
          defaultValue="ada@"
        />
      ),
    source: {
      good: '<TextField label="Email" hint="…" error="Enter a valid address." />',
      broken: "<span>Email</span> <input />",
    },
  },
  {
    id: "contrast",
    title: "Button: colour contrast",
    note: "Design tokens keep text at AA contrast. The broken variant uses white on amber (about 1.6:1; AA needs 4.5:1). This check needs a real browser layout, so it only runs live.",
    render: (broken) =>
      broken ? (
        <button type="button" className="btn bad-contrast">
          Save quote
        </button>
      ) : (
        <Button>Save quote</Button>
      ),
    source: {
      good: "<Button>Save quote</Button>",
      broken: '<button className="btn bad-contrast">Save quote</button>',
    },
  },
];
