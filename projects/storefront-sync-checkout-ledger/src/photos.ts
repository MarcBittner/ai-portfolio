const COLOURS: Record<string, string> = {
  sand: "#c9a66b", olive: "#6f7a43", speckle: "#d9d2c3", blue: "#44709d", cedar: "#9a4f32",
  fig: "#6d4a6e", rust: "#b0552f", moss: "#5d7049",
};

export function photo(name: string): string | undefined {
  const [kind, colour] = name.split("-");
  const fill = COLOURS[colour];
  const shapes: Record<string, string> = {
    tote: `<path d="M42 45c0-34 36-34 36 0" fill="none" stroke="#5b4a36" stroke-width="5"/><path d="M28 42h64l6 62H22z" fill="${fill}"/>`,
    mug: `<path d="M84 55c24-2 24 34-2 32" fill="none" stroke="${fill}" stroke-width="9"/><rect x="30" y="42" width="56" height="60" rx="10" fill="${fill}"/><g fill="#7b6f5c"><circle cx="44" cy="60" r="2"/><circle cx="66" cy="78" r="2"/><circle cx="52" cy="90" r="2"/></g>`,
    candle: `<path d="M60 18c14 16 8 26 0 26s-14-10 0-26z" fill="#f2a93b"/><path d="M60 43v12" stroke="#333" stroke-width="3"/><rect x="34" y="52" width="52" height="54" rx="7" fill="${fill}"/><rect x="42" y="70" width="36" height="18" fill="#f4efe6"/>`,
    beanie: `<circle cx="60" cy="27" r="11" fill="${fill}"/><path d="M24 90c0-74 72-74 72 0z" fill="${fill}"/><rect x="22" y="84" width="76" height="20" rx="8" fill="${fill}" stroke="#fff" stroke-width="2"/>`,
  };
  if (!fill || !shapes[kind]) return undefined;
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><rect width="120" height="120" fill="#f1ede6"/>${shapes[kind]}</svg>`;
}
