export const STEPS = [
  { id: "about", title: "About you", fields: [
    { name: "full_name", label: "Full legal name", type: "text", autoComplete: "name" },
    { name: "date_of_birth", label: "Date of birth", type: "date", autoComplete: "bday" },
    { name: "email", label: "Email address", type: "email", autoComplete: "email" },
  ] },
  { id: "residence", title: "Residence and travel", fields: [
    { name: "basis", label: "How do you qualify?", type: "radio", options: [["general", "Permanent resident for 5 years"], ["spouse", "Married to a U.S. citizen (3 years)"]] },
    { name: "resident_since", label: "Permanent resident since", type: "date", hint: "The date printed on your resident card." },
    { name: "long_trip", label: "Any trip outside the United States longer than 6 months?", type: "radio", options: [["no", "No"], ["yes", "Yes"]] },
    { name: "trip_explanation", label: "About the trip", type: "textarea", when: (a) => a.long_trip === "yes", hint: "Dates, and why you were away." },
  ] },
  { id: "documents", title: "Documents", fields: [
    { name: "documents", label: "Documents you are including", type: "checks", hint: "This demo records a tick. No file is uploaded." },
  ] },
];

export const fieldLabel = (name) => STEPS.flatMap((s) => s.fields).find((f) => f.name === name)?.label ?? name;

export const stepOf = (name) => Math.max(0, STEPS.findIndex((s) => s.fields.some((f) => f.name === name)));

export function ErrorSummary({ errors, innerRef }) {
  if (!errors.length) return null;
  return (
    <div className="errors" role="alert" tabIndex={-1} ref={innerRef}>
      <h3>{errors.length === 1 ? "1 answer needs attention" : `${errors.length} answers need attention`}</h3>
      <ul>
        {errors.map((e) => (
          <li key={e.field}>
            <a href={`#f-${e.field}`} onClick={(ev) => { ev.preventDefault(); const el = document.getElementById(`f-${e.field}`); (el?.matches("input,textarea") ? el : el?.querySelector("input"))?.focus(); }}>
              {e.message}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function Field({ field, value, error, onChange, documents = [] }) {
  const id = `f-${field.name}`;
  const described = [field.hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ") || undefined;
  const notes = (
    <>
      {field.hint && <p className="hint" id={`${id}-hint`}>{field.hint}</p>}
      {error && <p className="error" id={`${id}-error`}>{error}</p>}
    </>
  );
  if (field.type === "radio" || field.type === "checks") {
    const checks = field.type === "checks";
    const options = checks ? documents.map((d) => [d.key, d.label]) : field.options;
    const chosen = checks ? value ?? [] : value;
    return (
      <fieldset id={id} className={error ? "field bad" : "field"} aria-describedby={described}>
        <legend>{field.label}</legend>
        {notes}
        {options.map(([key, label]) => (
          <label className="choice" key={key}>
            <input type={checks ? "checkbox" : "radio"} name={field.name} value={key}
              checked={checks ? chosen.includes(key) : chosen === key}
              onChange={(e) => onChange(field.name, checks ? (e.target.checked ? [...chosen, key] : chosen.filter((k) => k !== key)) : key)} />
            <span>{label}</span>
          </label>
        ))}
      </fieldset>
    );
  }
  const Tag = field.type === "textarea" ? "textarea" : "input";
  return (
    <div className={error ? "field bad" : "field"}>
      <label htmlFor={id}>{field.label}</label>
      {notes}
      <Tag id={id} name={field.name} type={Tag === "input" ? field.type : undefined} autoComplete={field.autoComplete}
        value={value ?? ""} aria-invalid={error ? "true" : undefined} aria-describedby={described}
        onChange={(e) => onChange(field.name, e.target.value)} />
    </div>
  );
}
