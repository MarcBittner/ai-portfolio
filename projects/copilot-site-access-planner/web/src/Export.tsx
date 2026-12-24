import { useState } from "react";
import { save } from "./Handover";
import { SAMPLE } from "./engine/sample";
import { EEEU, HEADERS, LIMITS, parseTenant, type Section, type Tenant } from "./engine/tenant";

const HELP: Record<Section, string> = {
  people: "kind is member or guest",
  groups: "one row per member; a member can be another group",
  sites: "kind is site or onedrive; team is the group the site is for; owner says if an active owner exists; holds_sensitive says if new files there will usually be sensitive",
  files: "sensitive says what is in it, empty if nothing; audience is a narrower group than the team, if any; list is the library name",
  access: `scope is / for the site or a path with its own permissions; via is the SharePoint group; principal is a person, a group, "${EEEU}", "Everyone", "Organization link" or "Anyone link"; redeemed lists who used the link, split by ;. If a shared file has no rows of its own, it gets a copy of the rows above it`,
  activity: "who used which file, and how many days ago",
};

export function Export({ text, setText, loadOwn, loadNewer }: { text: string; setText: (s: string) => void; loadOwn: (t: Tenant) => void; loadNewer: (t: Tenant) => void }) {
  const [errors, setErrors] = useState<string[]>([]);
  const use = (then: (t: Tenant) => void) => {
    const r = parseTenant(text);
    setErrors(r.errors);
    if (r.tenant) then(r.tenant);
  };
  const read = async (files: FileList | null) => {
    if (!files?.length) return;
    const list = Array.from(files);
    if (list.reduce((n, f) => n + f.size, 0) > LIMITS.chars) { setErrors(["The files are over 1 MB together. Export fewer sites at a time."]); return; }
    const parts = await Promise.all(list.map(async (f) => {
      const body = await f.text(), name = f.name.toLowerCase().replace(/\.csv$/, "");
      return name in HEADERS ? `[${name}]\n${body.replace(/^\uFEFF/, "")}` : body;
    }));
    setText(parts.join("\n"));
    setErrors([]);
  };
  return (
    <section>
      <h2>Your own export</h2>
      <p>Paste or edit below, or choose files: one text file with all sections, or six CSV files named people, groups, sites, files, access and activity. The sample is filled in, so you can change a line and see what happens. A reload brings the sample back.</p>
      <div className="row">
        <label className="file">Choose files<input type="file" multiple accept=".csv,.txt" onChange={(e) => { void read(e.target.files); e.target.value = ""; }} /></label>
        <button onClick={() => save("site-access-sample.txt", SAMPLE)}>Download the sample file</button>
      </div>
      <textarea aria-label="Export text" spellCheck={false} value={text} onChange={(e) => setText(e.target.value)} />
      <div className="row">
        <button className="main" onClick={() => use(loadOwn)}>Plan with this export</button>
        <button onClick={() => use(loadNewer)}>Use as the newer export</button>
      </div>
      {errors.length > 0 && <div className="errors" role="alert"><b>Not loaded. {errors.length === 1 ? "One problem" : `${errors.length} problems`}:</b>
        <ul>{errors.slice(0, 15).map((e, i) => <li key={i}>{e}</li>)}{errors.length > 15 && <li>And {errors.length - 15} more.</li>}</ul></div>}
      <h3>Columns</h3>
      <div className="scroll"><table className="cards"><thead><tr><th>Section</th><th>Header</th><th>Notes</th></tr></thead><tbody>
        {(Object.keys(HEADERS) as Section[]).map((s) => <tr key={s}><td>[{s}]</td><td data-label="Header"><code>{HEADERS[s]}</code></td><td data-label="Notes">{HELP[s]}</td></tr>)}
      </tbody></table></div>
    </section>
  );
}
