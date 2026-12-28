/** Players in minus players out: a bar to the right for a gain, to the left for a loss, the number written. */
export function Net({ rows }: { rows: { label: string; in: number; out: number; net: number }[] }) {
  const m = Math.max(1, ...rows.map((r) => Math.abs(r.net)));
  return (
    <ul className="flex flex-col gap-2">
      {rows.map((r) => (
        <li key={r.label} className="grid grid-cols-[minmax(0,38%)_1fr_42px] items-center gap-3 text-[14.5px] md:grid-cols-[160px_1fr_42px_110px]">
          <span className="truncate font-medium">{r.label}</span>
          <span className="relative block h-[14px]">
            <span className="absolute inset-y-[-3px] left-1/2 w-px bg-[#8b978f]" />
            <span className={`absolute inset-y-0 ${r.net >= 0 ? "left-1/2 rounded-r-[4px] bg-accent" : "right-1/2 rounded-l-[4px] bg-[#9aa59f]"}`} style={{ width: `${(50 * Math.abs(r.net)) / m}%` }} />
          </span>
          <span className="num text-right font-semibold">{r.net > 0 ? `+${r.net}` : r.net}</span>
          <span className="muted hidden md:block">{r.in} in, {r.out} out</span>
        </li>
      ))}
    </ul>
  );
}
