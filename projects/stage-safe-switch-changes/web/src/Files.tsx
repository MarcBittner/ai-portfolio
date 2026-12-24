import { useState } from "react";
import { parseConfig } from "./core/ios";
import type { SiteRead } from "./core/site";
import type { SiteFiles } from "./core/types";
import type { State } from "./store";

interface Props {
  state: State;
  update: (patch: Partial<State> | ((s: State) => State)) => void;
  read: SiteRead;
  startOwn: () => void;
}

const TABLES = ["cabling", "devices", "services", "shoots"] as const;
type Table = (typeof TABLES)[number];
const LABEL: Record<Table, string> = { cabling: "Cabling", devices: "Devices", services: "Services", shoots: "Shoots today" };
const HELP: Record<Table, string> = {
  cabling: "Which switch port is cabled to which other switch port.",
  devices: "What is plugged in where, and the VLAN it needs.",
  services: "What has to keep working. Audio and video are treated as multicast.",
  shoots: "When the cameras roll, and which services each shoot needs.",
};
const MAX_BYTES = 2_000_000;

export function Files({ state, update, read, startOwn }: Props) {
  const names = Object.keys(state.files.configs);
  const [open, setOpen] = useState<string>(names.length ? `config:${names[0]}` : "cabling");
  const [message, setMessage] = useState("");
  const setFiles = (patch: Partial<SiteFiles>) => update((s) => ({ ...s, files: { ...s.files, ...patch } }));

  const config = open.startsWith("config:") ? open.slice(7) : null;
  const table = config === null ? (open as Table) : null;
  const text = config !== null ? state.files.configs[config] ?? "" : state.files[table!];
  const write = (value: string) =>
    config !== null ? setFiles({ configs: { ...state.files.configs, [config]: value } }) : setFiles({ [table!]: value });

  const upload = async (list: FileList | null) => {
    const configs = { ...state.files.configs };
    const said: string[] = [];
    let last = "";
    for (const file of Array.from(list ?? [])) {
      if (file.size > MAX_BYTES) {
        said.push(`${file.name} is larger than 2 MB.`);
        continue;
      }
      const body = await file.text();
      const { sw } = parseConfig(body);
      if (!sw.name || !Object.keys(sw.ports).length) {
        said.push(`${file.name} is not a running config: no hostname or no ports in it.`);
        continue;
      }
      said.push(`${sw.name} ${Object.hasOwn(configs, sw.name) ? "replaced" : "added"}, ${Object.keys(sw.ports).length} ports.`);
      configs[sw.name] = body;
      last = sw.name;
    }
    if (last) {
      setFiles({ configs });
      setOpen(`config:${last}`);
    }
    setMessage(said.join(" "));
  };
  const addEmpty = () => {
    let i = names.length + 1;
    while (names.includes(`new-sw${i}`)) i++;
    setFiles({ configs: { ...state.files.configs, [`new-sw${i}`]: `hostname new-sw${i}\n!\n` } });
    setOpen(`config:new-sw${i}`);
  };
  const remove = () => {
    const configs = { ...state.files.configs };
    delete configs[config!];
    setFiles({ configs });
    setOpen("cabling");
  };

  const { errors } = read;
  const skipped = config !== null ? read.unread[parseConfig(text).sw.name] ?? [] : [];
  return (
    <section className="panel files">
      <div className="head">
        <h2>Building files</h2>
        <div className="actions">
          <button onClick={startOwn}>Start with my own building</button>
        </div>
      </div>
      <p>The check reads the output of <code>show running-config</code> from each Catalyst switch, and four short lists. Everything here can be edited.</p>
      <div className="actions">
        <label className="file">Load running configs <input type="file" multiple accept=".txt,.cfg,.conf,.log,text/plain" onChange={(e) => { void upload(e.target.files); e.target.value = ""; }} /></label>
        <button onClick={addEmpty}>Paste a config</button>
        <span role="status">{message}</span>
      </div>
      {errors.length > 0 && (
        <ul className="errors">{errors.slice(0, 12).map((e, i) => <li key={i}><b>{e.file === "configs" ? "Switch configs" : e.file === "admin" ? "Your desk" : `${LABEL[e.file]}, line ${e.line}`}:</b> {e.text}</li>)}</ul>
      )}
      <div className="tickets">
        {names.map((n) => <button key={n} aria-pressed={open === `config:${n}`} onClick={() => setOpen(`config:${n}`)}>{n}</button>)}
        {TABLES.map((t) => <button key={t} aria-pressed={open === t} onClick={() => setOpen(t)}>{LABEL[t]}</button>)}
      </div>
      <p className="small">{table ? HELP[table] : "Paste the whole running config. The hostname line names the switch."}</p>
      <textarea aria-label={config ?? LABEL[table!]} spellCheck={false} rows={22} value={text} onChange={(e) => write(e.target.value)} />
      {config !== null && <div className="actions"><button className="quiet" onClick={remove}>Remove {config}</button></div>}
      {skipped.length > 0 && (
        <details open><summary>Lines of this config outside the check: {skipped.length}</summary>
          <ul className="skipped">{skipped.slice(0, 200).map((l) => <li key={l.n}>{l.n} <code>{l.text}</code></li>)}</ul>
        </details>
      )}
      <label className="goal">You type from
        <select value={state.files.admin} onChange={(e) => setFiles({ admin: e.target.value })}>
          <option value="">a console cable, nothing can cut me off</option>
          {[...new Set([...read.site.devices.map((d) => d.name), state.files.admin])].filter(Boolean).map((d) => <option key={d}>{d}</option>)}
        </select>
      </label>
    </section>
  );
}
