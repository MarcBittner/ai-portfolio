import { useRef, useState } from "react";
import { audit, type Finding } from "./a11y";
import { Button, Dialog, TextField } from "./ds";
import { STORIES } from "./stories";

function StoryCard({ id }: { id: string }) {
  const story = STORIES.find((s) => s.id === id)!;
  const [broken, setBroken] = useState(false);
  const [findings, setFindings] = useState<Finding[] | null>(null);
  const stage = useRef<HTMLDivElement>(null);

  const run = async (b: boolean) => {
    setBroken(b);
    await new Promise((r) => requestAnimationFrame(() => r(null)));
    setFindings(
      await audit(stage.current!, { contrast: navigator.userAgent.indexOf("jsdom") < 0 }),
    );
  };

  return (
    <section aria-labelledby={`h-${id}`}>
      <h2 id={`h-${id}`}>{story.title}</h2>
      <p className="note">{story.note}</p>
      <div className="row">
        <Button variant="secondary" onClick={() => run(false)}>
          Audit component
        </Button>
        <Button variant="secondary" onClick={() => run(true)}>
          Audit broken variant
        </Button>
      </div>
      <div
        ref={stage}
        data-testid={`stage-${id}`}
        style={{ padding: 12, border: "1px dashed #b8c0cc" }}
      >
        {story.render(broken)}
      </div>
      <pre>{broken ? story.source.broken : story.source.good}</pre>
      {findings && (
        <div role="status">
          {findings.length === 0 ? (
            <span className="pass">axe-core: 0 violations</span>
          ) : (
            <ul>
              {findings.map((f) => (
                <li key={f.rule}>
                  <span className="fail">{f.rule}</span>: {f.help} ({f.nodes} node
                  {f.nodes > 1 ? "s" : ""})
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}

export function Catalogue() {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <p className="note">
        Each card renders a shared component, then runs axe-core on it in your browser. Press
        &quot;Audit broken variant&quot; to see what the same job looks like when written by hand.
      </p>
      {STORIES.map((s) => (
        <StoryCard key={s.id} id={s.id} />
      ))}
      <section aria-labelledby="h-dialog">
        <h2 id="h-dialog">Dialog: focus and keyboard</h2>
        <p className="note">
          Focus moves into the dialog, Tab wraps inside it, Escape closes it, and focus returns to
          the button that opened it.
        </p>
        <Button onClick={() => setOpen(true)}>Open dialog</Button>
        {open && (
          <Dialog title="Rename quote" onClose={() => setOpen(false)}>
            <TextField label="Quote name" defaultValue="Auto policy renewal" />
            <div className="row">
              <Button onClick={() => setOpen(false)}>Save</Button>
              <Button variant="secondary" onClick={() => setOpen(false)}>
                Cancel
              </Button>
            </div>
          </Dialog>
        )}
      </section>
    </div>
  );
}
