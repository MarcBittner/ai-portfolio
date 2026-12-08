import json,sys,re
from playwright.sync_api import sync_playwright
U=json.load(open('scripts/live-urls.json'))
skip=set('agent-factory arbiter evalkit llm-gateway quorum slo-kit'.split())
out=sys.argv[1]; res={}
with sync_playwright() as p:
    b=p.chromium.launch()
    for n,u in U.items():
        pg=b.new_page(viewport={'width':1280,'height':900}); errs=[]
        pg.on('pageerror',lambda e:errs.append(str(e)[:120])); pg.on('console',lambda m:errs.append(m.text[:120]) if m.type=='error' else None)
        try:
            pg.goto(u,timeout=90000,wait_until='networkidle'); pg.wait_for_timeout(1500)
            t=pg.inner_text('body')
            btn=[x.strip() for x in pg.locator('button').all_inner_texts() if x.strip()][:8]
            pg.screenshot(path=f'{out}/{n}.png')
            res[n]={'title':pg.title(),'chars':len(t),'buttons':btn,'errs':errs[:3],'head':re.sub(r'\s+',' ',t)[:200]}
        except Exception as e: res[n]={'error':str(e)[:150]}
        pg.close()
json.dump(res,open(f'{out}/landing.json','w'),indent=1)
# rerun
