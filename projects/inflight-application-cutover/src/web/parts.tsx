import type { ReactNode } from "react";

const TONES = {
  info: "bg-info-soft text-info",
  good: "bg-good-soft text-good",
  warn: "bg-warn-soft text-warn",
  bad: "bg-bad-soft text-bad",
  plain: "bg-brand-soft text-ink",
};
export type Tone = keyof typeof TONES;

export const Tag = ({ tone, children }: { tone: Tone; children: ReactNode }) => <span className={`tag ${TONES[tone]}`}>{children}</span>;

export const Notice = ({ tone, children }: { tone: Tone; children: ReactNode }) => (
  <div role={tone === "bad" ? "alert" : "status"} className={`rounded-box px-3.5 py-2.5 text-sm ${TONES[tone]}`}>
    {children}
  </div>
);

export const FieldError = ({ id, children }: { id?: string; children?: ReactNode }) =>
  children ? (
    <p id={id} role="alert" className="mt-1 text-sm text-bad">
      {children}
    </p>
  ) : null;
