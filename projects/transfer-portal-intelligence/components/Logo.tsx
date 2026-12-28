/** The mark: three marks on one line of a roster sheet, the last one signed for. */
export function Logo({ size = 30, tone = "dark" }: { size?: number; tone?: "dark" | "light" }) {
  const base = tone === "dark" ? "#f5c02e" : "#0b2a20", ink = tone === "dark" ? "#0b2a20" : "#f5c02e";
  return (
    <svg width={size} height={size} viewBox="0 0 40 40" aria-hidden="true">
      <path d="M6 3h22l9 9v19a6 6 0 0 1-6 6H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3z" fill={base} />
      <path d="M11 11.5h14M11 11.5v18M11 20h9.5" stroke={ink} strokeWidth="4.6" strokeLinecap="square" fill="none" />
      <circle cx="28.4" cy="27.6" r="4.1" fill={ink} />
    </svg>
  );
}
export function Wordmark({ tone = "dark" }: { tone?: "dark" | "light" }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <Logo tone={tone} />
      <span className={`font-display text-[21px] font-extrabold tracking-[-0.02em] ${tone === "dark" ? "text-white" : "text-deep"}`} style={{ fontStretch: "108%" }}>Firsthand</span>
    </span>
  );
}
