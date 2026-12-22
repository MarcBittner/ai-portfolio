import { BUTTON_STYLES, CRM_FIELDS } from './data.js';

export function contrast(fg, bg) {
  const lum = (hex) => {
    const [r, g, b] = [1, 3, 5].map((i) => {
      const v = parseInt(hex.slice(i, i + 2), 16) / 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const [hi, lo] = [lum(fg), lum(bg)].sort((a, b) => b - a);
  return (hi + 0.05) / (lo + 0.05);
}

const descriptionOk = (s) => s.length >= 70 && s.length <= 160;
const CRM_GUESS = { role: 'title', job: 'title', mail: 'email', company: 'company', last: 'last_name', first: 'first_name', country: 'country' };

export function draftDescription(page) {
  const hero = page.components.find((c) => c.type === 'hero');
  const base = `${page.title}. ${hero?.text ?? ''}`.trim();
  const long = descriptionOk(base) ? base : `${base} Read the details and sign up on this page today.`;
  return long.length <= 160 ? long : `${long.slice(0, 156).replace(/\s+\S*$/, '')}...`;
}

export function acceptable(kind, value) {
  if (kind === 'description') return descriptionOk(value);
  if (kind === 'alt') return value.length >= 8 && value.length <= 125 && !/^(image|picture|photo)\b/i.test(value);
  return false;
}

// Each result carries its own fix so the screen can show before and after for review.
export function runChecks(page) {
  const out = [];
  const add = (id, area, label, ok, detail, fix) => out.push({ id, area, label, ok, detail, fix: ok ? undefined : fix });

  add('title', 'SEO', 'Page title is 30 to 60 characters', page.title.length >= 30 && page.title.length <= 60, `${page.title.length} characters`,
    { target: 'title', before: page.title, after: `${page.title} | Developer platform`.slice(0, 60) });
  add('description', 'SEO', 'Meta description is 70 to 160 characters', descriptionOk(page.description), `${page.description.length} characters`,
    { target: 'description', before: page.description, after: draftDescription(page), ai: 'description' });

  const levels = page.components.flatMap((c) => (c.type === 'hero' ? [1] : c.type === 'text' ? [c.level] : c.type === 'cta' ? [] : [2]));
  const h1 = levels.filter((l) => l === 1).length;
  const skipped = levels.some((l, i) => l - (levels[i - 1] ?? 0) > 1);
  add('headings', 'Accessibility', 'One H1 and no skipped heading levels', h1 === 1 && !skipped, `${h1} H1, order ${levels.join(', ')}`);

  for (const c of page.components) {
    if (c.type === 'hero') {
      add('alt', 'Accessibility', 'Hero image has alt text', acceptable('alt', c.alt), c.alt ? `"${c.alt}"` : 'empty',
        { target: `${c.id}.alt`, before: c.alt, after: `${c.image} for ${c.heading}`, ai: 'alt' });
    }
    if (c.type === 'cta') {
      const s = BUTTON_STYLES[c.style];
      const ratio = contrast(s.fg, s.bg);
      add('contrast', 'Accessibility', 'Button text contrast is at least 4.5 to 1', ratio >= 4.5, `${ratio.toFixed(2)} to 1`,
        { target: `${c.id}.style`, before: c.style, after: 'primary' });
      add('link', 'Content', 'Button links somewhere', Boolean(c.href) && c.href !== '#', c.href || 'empty',
        { target: `${c.id}.href`, before: c.href, after: '#signup' });
      add('cta-event', 'Analytics', 'Button click is tagged', Boolean(c.event), c.event || 'no event name',
        { target: `${c.id}.event`, before: c.event, after: 'cta_click' });
    }
    if (c.type === 'form') {
      for (const f of c.fields) {
        const guess = Object.entries(CRM_GUESS).find(([k]) => `${f.name} ${f.label}`.toLowerCase().includes(k))?.[1] ?? '';
        add(`crm-${f.name}`, 'Salesforce', `Form field "${f.label}" reaches the CRM`, CRM_FIELDS.includes(f.crm), f.crm ? `maps to ${f.crm}` : 'not mapped, value would be dropped',
          guess ? { target: `${c.id}.${f.name}.crm`, before: f.crm, after: guess } : undefined);
      }
      add('email', 'Salesforce', 'Form collects an email address', c.fields.some((f) => f.crm === 'email'), 'a lead needs an email');
      add('form-event', 'Analytics', 'Form submission is tagged', Boolean(c.event), c.event || 'no event name',
        { target: `${c.id}.event`, before: c.event, after: 'generate_lead' });
    }
  }
  return out;
}

export function setTarget(page, target, value) {
  const [a, b, c] = target.split('.');
  if (!b) {
    if (a !== 'title' && a !== 'description') return false;
    page[a] = value;
    return true;
  }
  const comp = page.components.find((x) => x.id === a);
  if (!comp) return false;
  if (c === 'crm') {
    const field = comp.fields?.find((f) => f.name === b);
    if (!field || (value !== '' && !CRM_FIELDS.includes(value))) return false;
    field.crm = value;
    return true;
  }
  if (!(b in comp) || b === 'type' || b === 'id' || b === 'fields') return false;
  if (b === 'style' && !Object.hasOwn(BUTTON_STYLES, value)) return false;
  if (b === 'level') {
    if (![2, 3].includes(Number(value))) return false;
    comp.level = Number(value);
    return true;
  }
  comp[b] = value;
  return true;
}
