import { Browser, BrowserContext, Page, chromium } from 'playwright';
import { El, Variant } from './types';

let browser: Browser | null = null;

export async function getBrowser(): Promise<Browser> {
  if (browser && browser.isConnected()) return browser;
  browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROMIUM_PATH || undefined,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu'],
  });
  return browser;
}

export async function closeBrowser(): Promise<void> {
  if (browser) await browser.close();
  browser = null;
}

export function targetUrl(port: number, variant: Variant): string {
  return `http://127.0.0.1:${port}/target/?v=${variant}`;
}

export async function openPage(port: number, variant: Variant): Promise<{ page: Page; ctx: BrowserContext }> {
  const b = await getBrowser();
  const ctx = await b.newContext({ viewport: { width: 980, height: 560 } });
  await ctx.route('**/*', (route) => {
    const u = new URL(route.request().url());
    if (u.hostname === '127.0.0.1' && u.pathname.startsWith('/target')) return route.continue();
    return route.abort();
  });
  const page = await ctx.newPage();
  await page.goto(targetUrl(port, variant), { waitUntil: 'load', timeout: 10000 });
  return { page, ctx };
}

export async function snapshot(page: Page): Promise<El[]> {
  return page.evaluate(() => {
    const out: any[] = [];
    document.querySelectorAll('[data-e2e-ref]').forEach((e) => e.removeAttribute('data-e2e-ref'));
    const nodes = document.querySelectorAll('button, a[href], input:not([type=hidden])');
    nodes.forEach((n) => {
      const el = n as HTMLElement & { form?: HTMLFormElement; labels?: NodeListOf<HTMLLabelElement>; type?: string; value?: string; placeholder?: string };
      const r = el.getBoundingClientRect();
      const cs = getComputedStyle(el);
      const visible = r.width > 0 && r.height > 0 && cs.visibility !== 'hidden';
      const tag = el.tagName.toLowerCase();
      const isInput = tag === 'input';
      const name = (el.getAttribute('aria-label') || (el.labels && el.labels[0] ? el.labels[0].innerText : '') || (isInput ? el.placeholder : el.innerText) || '').replace(/\s+/g, ' ').trim();
      const card = el.closest('li, article, form, fieldset');
      const h = card ? card.querySelector('h1,h2,h3,h4') : null;
      const expanded = el.getAttribute('aria-expanded');
      const ref = out.length;
      if (!visible && expanded !== 'false') return;
      el.setAttribute('data-e2e-ref', String(ref));
      out.push({
        ref,
        role: isInput ? 'textbox' : tag === 'a' ? 'link' : 'button',
        name,
        context: h ? (h as HTMLElement).innerText.trim() : '',
        submit: tag === 'button' && el.type === 'submit' && !!el.form,
        testid: el.getAttribute('data-testid'),
        id: el.id || null,
        collapsed: expanded === 'false',
      });
    });
    return out;
  });
}

export const refCss = (ref: number) => `[data-e2e-ref="${ref}"]`;

export function stableCss(el: El): string | null {
  if (el.testid) return `[data-testid="${el.testid}"]`;
  if (el.id) return `#${el.id}`;
  return null;
}

export async function pageLines(page: Page): Promise<string[]> {
  const t = await page.evaluate(() => document.body.innerText);
  return t.split('\n').map((s) => s.replace(/\s+/g, ' ').trim()).filter(Boolean);
}

export async function shot(page: Page): Promise<Buffer> {
  return page.screenshot({ type: 'jpeg', quality: 55 });
}
