import sys, os, re, time
from playwright.sync_api import sync_playwright
U = sys.argv[1].rstrip('/'); O = sys.argv[2]; PAGES = sys.argv[3].split(',') if len(sys.argv) > 3 else ['search', 'feed', 'review', 'lists', 'teams', 'insights', 'pipeline']
IP = sys.argv[4] if len(sys.argv) > 4 else ''
os.makedirs(O, exist_ok=True)
errs = []; bad = []
def hook(pg):
    pg.on('pageerror', lambda e: errs.append('pageerror ' + str(e)))
    pg.on('console', lambda m: errs.append('console ' + m.text + ' ' + m.location.get('url', '')) if m.type == 'error' and 'beacon' not in m.location.get('url', '') else None)
    pg.on('response', lambda r: bad.append(f'{r.status} {r.url}') if r.status >= 400 and 'favicon' not in r.url else None)
def body(g): return g.inner_text('main')
with sync_playwright() as p:
    b = p.chromium.launch(args=[f'--host-resolver-rules=MAP {U.split("//")[1]} {IP}'] if IP else [])
    c = b.new_context(viewport={'width': 1280, 'height': 900}); c.route(re.compile('cloudflareinsights|beacon'), lambda r: r.abort()); g = c.new_page(); hook(g)
    t = time.time(); g.goto(U + '/', wait_until='domcontentloaded'); print('first screen ms', int((time.time() - t) * 1000))
    print('title', g.title()); print('footer', g.inner_text('footer')[:60].replace('\n', ' '))
    print('search count', re.search(r'([\d,]+) athletes match', body(g)).group(0)); g.screenshot(path=O + '/search.png')
    g.fill('input[name=ask]', 'junior corners from Texas still uncommitted'); g.click('button:has-text("Ask")'); g.wait_for_load_state('networkidle')
    print('NL url', g.url[:140]); print('NL card', g.locator('.card:has-text("You asked")').inner_text()[:400].replace('\n', ' | ')); print('NL count', re.search(r'([\d,]+) athletes match', body(g)).group(0)); g.screenshot(path=O + '/search-nl.png')
    g.goto(U + "/?sport=Football%27%3B+DROP+TABLE+athletes%3B--&zzz=1", wait_until='domcontentloaded'); print('inject notice', g.locator('.card:has-text("Not applied")').inner_text()[:300].replace('\n', ' | '))
    g.goto(U + '/?status=committed', wait_until='domcontentloaded'); first = g.locator('.athlete a').first; nm = first.inner_text(); first.click(); g.wait_for_load_state('networkidle')
    print('profile', nm, '|', g.locator('h1').inner_text(), '| fields', g.locator('table').nth(1).locator('tr').count(), '| conflicts', g.locator('.conf').count()); g.screenshot(path=O + '/profile.png')
    prof = g.url
    g.goto(U + '/feed', wait_until='domcontentloaded'); n0 = g.locator('.feedrow').count(); d0 = g.locator('.feedrow .d').first.inner_text(); print('feed rows', n0, 'top date', d0, 'clock', g.locator('.clock span').first.inner_text())
    g.screenshot(path=O + '/feed.png')
    s0 = re.search(r'([\d,]+) athletes', (g.goto(U + '/?status=portal') and body(g))).group(1); q0 = None
    g.goto(U + '/review', wait_until='domcontentloaded'); q0 = g.locator('h2').first.inner_text(); a0 = g.locator('table tr').nth(1).inner_text().replace('\n', ' '); print('review before', q0, '|', a0)
    for _ in range(6):
        g.click('button:has-text("Advance one day")'); g.wait_for_function('document.querySelector(".clock button:not([disabled])")'); g.wait_for_timeout(700)
    print('clock after', g.locator('.clock span').first.inner_text()); print('review after', g.locator('h2').first.inner_text())
    g.goto(U + '/feed', wait_until='domcontentloaded'); print('feed rows after', g.locator('.feedrow').count(), 'top date', g.locator('.feedrow .d').first.inner_text())
    s1 = re.search(r'([\d,]+) athletes', (g.goto(U + '/?status=portal') and body(g))).group(1); print('portal count day1->day7', s0, s1)
    g.goto(U + '/review', wait_until='domcontentloaded'); cards = g.locator('.card:has(.cands)'); print('queue cards', cards.count())
    k = cards.first; print('item', k.inner_text()[:300].replace('\n', ' | '))
    k.locator('button:has-text("Ask AI")').click(); g.wait_for_selector('.suggest', timeout=30000); print('suggestion', k.locator('.suggest').inner_text().replace('\n', ' | '))
    g.screenshot(path=O + '/review.png')
    k.locator('button:has-text("Approve")').first.click(); g.wait_for_timeout(1500); print('after approve', g.locator('h2').first.inner_text(), '|', g.locator('table tr').nth(2).inner_text().replace('\n', ' '))
    if 'lists' in PAGES:
        g.goto(U + '/?sport=Football&position=CB&cls=JR&status=portal', wait_until='domcontentloaded'); g.fill('input[placeholder="List name"]', 'JR portal CBs'); g.click('text=Save list'); g.wait_for_url('**/lists'); g.wait_for_load_state('networkidle')
        print('list created', g.locator('p:has-text("athletes now")').first.inner_text())
        for _ in range(8):
            g.click('button:has-text("Advance one day")'); g.wait_for_timeout(900)
        g.reload(); print('list after 8 days', g.locator('p:has-text("athletes now")').first.inner_text()); g.screenshot(path=O + '/lists.png')
        g.locator('select').first.select_option('evaluating'); g.locator('input[placeholder^="What do you"]').first.fill('Film this week'); g.locator('button:has-text("Save")').first.click(); g.wait_for_timeout(800)
        print('note saved', g.locator('.muted:has-text("Saved")').count())
    for extra, path in [('teams', '/teams'), ('insights', '/insights'), ('pipeline', '/pipeline')]:
        if extra in PAGES:
            g.goto(U + path, wait_until='domcontentloaded'); txt = body(g); print(extra, len(txt), 'undefined' in txt, 'NaN' in txt); g.screenshot(path=f'{O}/{extra}.png')
    g.click('button:has-text("Reset sample data")'); g.wait_for_timeout(1200); print('after reset', g.locator('.clock span').first.inner_text())
    mc = b.new_context(viewport={'width': 390, 'height': 800}); mc.route(re.compile('cloudflareinsights|beacon'), lambda r: r.abort()); m = mc.new_page(); hook(m)
    for path in ['/', '/feed', '/review', '/lists'] + [x for x in ['/teams', '/insights', '/pipeline'] if x[1:] in PAGES]:
        m.goto(U + path, wait_until='domcontentloaded'); print('390px', path, 'scrollWidth', m.evaluate('document.documentElement.scrollWidth'))
    m.screenshot(path=O + '/mobile.png')
    print('errors', errs); print('bad responses', bad); b.close()
