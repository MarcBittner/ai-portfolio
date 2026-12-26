import { useEffect, useId, useState } from "react";

interface Props { label: string; value: number; unit: string; hide?: boolean; save: (n: number) => Promise<boolean> }

export function NumberField({ label, value, unit, hide, save }: Props) {
  const id = useId();
  const [text, setText] = useState(String(value));
  const [wrong, setWrong] = useState("");
  useEffect(() => { setText(String(value)); setWrong(""); }, [value]);
  const commit = async () => {
    const plain = text.replace(/[$,%\s]/g, "");
    if (!/^\d+(\.\d+)?$/.test(plain)) {
      setWrong(`"${text.slice(0, 20)}" is not a number of zero or more. It stays at ${value}.`);
      setText(String(value));
      return;
    }
    setWrong("");
    if (Number(plain) === value) setText(String(value));
    else if (!(await save(Number(plain)))) setText(String(value));
  };
  return (
    <div className="field">
      <label htmlFor={id} className={hide ? "sr" : ""}>{label}</label>
      <span className="input">
        <input id={id} inputMode="decimal" value={text} maxLength={14} onChange={(e) => setText(e.target.value)}
          onBlur={() => void commit()} onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />
        <span>{unit}</span>
      </span>
      {wrong && <small className="wrong" role="alert">{wrong}</small>}
    </div>
  );
}
