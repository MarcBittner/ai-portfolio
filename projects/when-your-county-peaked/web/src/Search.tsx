import { useId, useState } from "react";
import type { Model } from "./atlas";
import { fullName, search } from "./text";

export function Search({ model, onChoose }: { model: Model; onChoose: (i: number) => void }) {
  const [typed, setTyped] = useState("");
  const [at, setAt] = useState(0);
  const [open, setOpen] = useState(false);
  const id = useId();
  const found = open ? search(model, typed) : [];
  const choose = (i: number) => {
    setTyped("");
    setOpen(false);
    onChoose(i);
  };
  return (
    <div className="search">
      <label htmlFor={id}>Find your county</label>
      <input
        id={id} type="text" value={typed} maxLength={60} autoComplete="off" spellCheck={false}
        placeholder="County name, such as Jewell" role="combobox" aria-expanded={found.length > 0}
        aria-controls={`${id}-list`} aria-autocomplete="list"
        aria-activedescendant={found.length ? `${id}-${at}` : undefined}
        onChange={(e) => { setTyped(e.target.value); setAt(0); setOpen(true); }}
        onBlur={() => setOpen(false)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") { e.preventDefault(); setOpen(true); setAt(Math.min(at + 1, found.length - 1)); }
          if (e.key === "ArrowUp") { e.preventDefault(); setAt(Math.max(at - 1, 0)); }
          if (e.key === "Escape") setOpen(false);
          if (e.key === "Enter" && found.length) choose(found[at]);
        }}
      />
      <ul id={`${id}-list`} role="listbox" aria-label="Matching counties" hidden={!found.length}>
        {found.map((i, k) => (
          <li key={i} id={`${id}-${k}`} role="option" aria-selected={k === at}
              onPointerDown={(e) => { e.preventDefault(); choose(i); }}>
            {fullName(model.counties[i])}
          </li>
        ))}
      </ul>
      <p className="none" role="status">
        {open && typed.trim() && !found.length ? "No county by that name. Puerto Rico is not in these files." : ""}
      </p>
    </div>
  );
}
