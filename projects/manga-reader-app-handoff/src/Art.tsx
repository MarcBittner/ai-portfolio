const INK = "#1d1b22";

export function Art({ scene }: { scene: string }) {
  return (
    <svg viewBox="0 0 320 150" aria-hidden="true" focusable="false">
      <rect width="320" height="150" fill={scene === "lantern" ? "#c9d6f2" : "#f4efe4"} />
      <g stroke={INK} strokeWidth="3" fill="#fff" strokeLinejoin="round">
        {scene === "town" && (
          <>
            <path d="M40 40q20-30 55-12q35-22 58 4q34-4 30 24H45q-28-2-5-16z" fill="#cfcbd6" />
            <path d="M0 150V105l40-28 40 28v-14l45-30 45 30v18l50-35 50 35v-10l50-25v74z" />
            <path d="M32 120h16v18H32zM118 108h16v18h-16zM212 112h16v18h-16z" fill={INK} />
          </>
        )}
        {scene === "courier" && (
          <>
            <path d="M120 150q4-62 40-62t40 62z" fill="#d8583f" />
            <circle cx="160" cy="62" r="34" />
            <path d="M126 62q0-44 34-40t36 42q-24-4-34-22q-10 18-36 20z" fill={INK} />
            <path d="M146 70h6M170 70h6M152 82q8 6 16 0" fill="none" />
            <path d="M236 70v-18M222 80q14-16 28 0v34q-14 14-28 0z" fill="#f7c65b" />
          </>
        )}
        {scene === "stairs" && <path d="M0 150v-18h40v-18h40V96h40V78h40V60h40V42h40V24h40V6h40v144z" />}
        {scene === "cat" && (
          <>
            <path d="M118 74l-4-40 30 22h32l30-22-4 40q22 22 14 46q-8 26-56 26t-56-26q-8-24 14-46z" fill={INK} />
            <circle cx="140" cy="86" r="9" fill="#f7c65b" />
            <circle cx="180" cy="86" r="9" fill="#f7c65b" />
          </>
        )}
        {scene === "door" && (
          <>
            <path d="M115 150V50q45-48 90 0v100z" fill="#3f6fb5" />
            <path d="M160 16v134" fill="none" />
            <circle cx="146" cy="96" r="5" />
          </>
        )}
        {scene === "lantern" && (
          <>
            <path d="M160 8v26" fill="none" />
            <path d="M130 34h60v12q26 34 0 70v12h-60v-12q-26-36 0-70z" fill="#6f9cf0" />
            <path d="M124 68h72M124 96h72M92 70l-30-8M228 70l30-8M96 112l-24 14M224 112l24 14" fill="none" />
          </>
        )}
      </g>
    </svg>
  );
}
