import { Mark, type By } from "../kit/fact";

/** A transfer is four facts, each with its own source and its own delay. */
export function StatusTrack({ steps }: { steps: { q: string; a: string; by: By; who?: string }[] }) {
  return (
    <ol className="grid gap-x-3 gap-y-3 border-t border-line px-4 py-4 sm:grid-cols-2 md:px-6 lg:grid-cols-4" aria-label="Where his transfer stands">
      {steps.map((s, i) => {
        const known = s.by !== "unknown";
        return (
          <li key={s.q} className={`border-t-4 pt-2 ${known ? "border-pine" : "border-line"}`}>
            <span className="text-[13.5px] text-muted">{i + 1}. {s.q}</span>
            <span className={`block font-display text-[16.5px] font-bold leading-snug ${known ? "text-ink" : "text-unknown"}`}>{s.a}</span>
            <span className="mt-0.5 flex items-start gap-1.5 text-[12.5px] leading-snug text-muted"><span className="mt-[1px]"><Mark by={s.by} size={12} /></span>{s.who ?? (known ? "School or public record" : "Unknown")}</span>
          </li>
        );
      })}
    </ol>
  );
}
