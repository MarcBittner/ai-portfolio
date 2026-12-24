import { useState } from "react";
import { partsToSheet, peopleToSheet, readSheets } from "./sheet";
import type { Project } from "./types";

export function Import({ project, onLoad }: { project: Project; onLoad: (parts: Project["parts"], people: Project["people"]) => void }) {
  const [parts, setParts] = useState(() => partsToSheet(project.parts));
  const [people, setPeople] = useState(() => peopleToSheet(project.people));
  const [errors, setErrors] = useState<string[]>([]);
  const load = () => {
    const read = readSheets(parts, people);
    setErrors(read.errors);
    if (!read.errors.length) onLoad(read.parts, read.people);
  };
  return (
    <section className="panel" aria-labelledby="import-title">
      <h2 id="import-title">Plan your own project</h2>
      <p>
        These are the sheets behind the page. Copy them into a spreadsheet, change the rows, and paste them back. A part with an empty “Open question” is known work. Nothing you paste leaves this browser. Test results and your own calls start fresh.
      </p>
      <div className="two">
        <div>
          <label htmlFor="s-parts">Parts sheet</label>
          <textarea id="s-parts" rows={9} wrap="off" spellCheck={false} value={parts} onChange={(e) => setParts(e.target.value)} />
        </div>
        <div>
          <label htmlFor="s-people">People sheet</label>
          <textarea id="s-people" rows={9} wrap="off" spellCheck={false} value={people} onChange={(e) => setPeople(e.target.value)} />
        </div>
      </div>
      {errors.length > 0 && (
        <div className="error" role="alert">
          <b>Nothing was loaded.</b>
          <ul>{errors.slice(0, 8).map((e) => <li key={e}>{e}</li>)}</ul>
          {errors.length > 8 && `And ${errors.length - 8} more.`}
        </div>
      )}
      <div className="row">
        <button className="main" onClick={load}>Load these sheets</button>
        <button onClick={() => { setParts(partsToSheet(project.parts)); setPeople(peopleToSheet(project.people)); setErrors([]); }}>Fill with the current project</button>
      </div>
    </section>
  );
}
