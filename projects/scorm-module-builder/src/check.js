const HEX = /^#[0-9a-f]{6}$/i;

function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrast(a, b) {
  const [light, dark] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (light + 0.05) / (dark + 0.05);
}

const GENERIC = /^(image|picture|photo|graphic|icon|alt text)?$/i;

export function checkAccessibility(module) {
  const rule = (id, criterion, label, failures) => ({ id, criterion, label, failures, passed: failures.length === 0 });
  const slides = (test) => module.slides.flatMap((s, i) => (test(s) ? [`slide ${i + 1} (${s.title || "untitled"})`] : []));
  const colours = [["text", module.text], ["accent", module.accent]].flatMap(([name, value]) => {
    if (!HEX.test(value) || !HEX.test(module.background)) return [`${name}: use six-digit hex colours`];
    const ratio = contrast(value, module.background);
    return ratio >= 4.5 ? [] : [`${name} on background is ${ratio.toFixed(2)}:1, needs 4.5:1`];
  });
  return [
    rule("title", "WCAG 2.4.2", "Module and every slide have a title", [
      ...(module.title ? [] : ["module has no title"]),
      ...slides((s) => !s.title),
    ]),
    rule("alt", "WCAG 1.1.1", "Every graphic has a text alternative", slides((s) => s.image && GENERIC.test(s.alt))),
    rule("captions", "WCAG 1.2.2", "Every slide has narration to caption", slides((s) => !s.narration.trim())),
    rule("contrast", "WCAG 1.4.3", "Template colours meet contrast", colours),
    rule("options", "WCAG 3.3.2", "Every answer choice has its own label", module.questions.flatMap((q, i) =>
      new Set(q.options.map((o) => o.toLowerCase())).size < q.options.length ? [`question ${i + 1} repeats a choice`] : [])),
    rule("sensory", "WCAG 1.3.3", "Instructions do not depend on colour or position", [
      ...module.slides.flatMap((s, i) =>
        /\b(click the (green|red|blue)|the (green|red|blue) button|on the (left|right))\b/i.test([...s.points, s.narration].join(" "))
          ? [`slide ${i + 1} points to something by colour or position`] : []),
    ]),
  ];
}
