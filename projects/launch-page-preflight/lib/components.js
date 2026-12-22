import { BUTTON_STYLES } from './data.js';

export const esc = (s) =>
  String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

const render = {
  hero: (c) => `<header class="hero"><h1>${esc(c.heading)}</h1><p>${esc(c.text)}</p><div class="art" role="img" aria-label="${esc(c.alt)}">${esc(c.image)}</div></header>`,
  code: (c) => `<section><h2>${esc(c.heading)}</h2><pre><code>${esc(c.code)}</code></pre></section>`,
  text: (c) => `<section><h${c.level}>${esc(c.heading)}</h${c.level}><p>${esc(c.text)}</p></section>`,
  cta: (c) => {
    const s = BUTTON_STYLES[c.style];
    return `<p class="cta"><a href="${esc(c.href)}" data-event="${esc(c.event)}" style="color:${s.fg};background:${s.bg}">${esc(c.label)}</a></p>`;
  },
  form: (c) =>
    `<section id="signup"><h2>${esc(c.heading)}</h2><form data-event="${esc(c.event)}" onsubmit="return false">${c.fields
      .map((f) => `<label>${esc(f.label)}<input name="${esc(f.name)}"></label>`)
      .join('')}<button type="button">${esc(c.submit)}</button></form></section>`,
};

const CSS = `*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;color:#0f172a;background:#fff;overflow-wrap:anywhere}
main{max-width:720px;margin:0 auto;padding:20px}h1{font-size:clamp(1.6rem,6vw,2.4rem);line-height:1.15}
.art{background:#e0e7ff;border-radius:12px;padding:36px 12px;text-align:center;color:#312e81}
pre{background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;overflow-x:auto}
.cta a{display:inline-block;padding:12px 22px;border-radius:8px;font-weight:600;text-decoration:none}
form{display:grid;gap:10px;max-width:360px}label{display:grid;gap:2px}input{padding:8px;max-width:100%;border:1px solid #64748b;border-radius:6px}
button{padding:10px;border:0;border-radius:8px;background:#1d4ed8;color:#fff;font:inherit}`;

export function renderPage(page) {
  const meta = page.description ? `<meta name="description" content="${esc(page.description)}">` : '';
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${esc(page.title)}</title>${meta}<style>${CSS}</style></head><body><main>${page.components
    .map((c) => render[c.type](c))
    .join('')}</main></body></html>`;
}
