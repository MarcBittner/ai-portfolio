import { signUpBrand } from "../actions";

export const dynamic = "force-dynamic";

const FIELDS = [
  ["brand", "Brand name", "Harbor Taco Club", "text"],
  ["owner", "Your name", "Sam Ortiz", "text"],
  ["fee", "Initial franchise fee ($)", "30000", "number"],
  ["royalty", "Royalty (% of gross sales)", "5", "number"],
  ["low", "Lowest total investment ($)", "180000", "number"],
  ["high", "Highest total investment ($)", "320000", "number"],
] as const;

export default async function Onboarding({ searchParams }: { searchParams: Promise<{ refused?: string }> }) {
  const { refused } = await searchParams;
  return (
    <>
      <h1>New brand: one form to a first draft</h1>
      <p>Six answers create the brand, a counsel seat and four drafted disclosure items. Next step is one click per item: send it to counsel.</p>
      {refused && <p className="refused" role="alert">{refused}</p>}
      <form action={signUpBrand} className="card stack">
        {FIELDS.map(([name, label, value, type]) => (
          <label key={name}>{label}<input name={name} type={type} step="any" defaultValue={value} required /></label>
        ))}
        <button>Create brand and draft</button>
      </form>
    </>
  );
}
