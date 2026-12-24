import { CopyButton } from "./ui";

export function MinutesPage({ text }: { text: string }) {
  return (
    <section>
      <h1>Minutes</h1>
      <p className="muted">Every decision, its reason and the next step, as text for the leadership team. Your own calls are marked.</p>
      <CopyButton text={text} label="Copy the minutes" />
      <pre className="minutes">{text}</pre>
    </section>
  );
}
