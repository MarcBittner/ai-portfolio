import sys
from playwright.sync_api import sync_playwright
url=sys.argv[1].rstrip("/"); out=sys.argv[2]
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_page(viewport={"width":1100,"height":1500}); errs=[]
    pg.on("pageerror",lambda e:errs.append(str(e)))
    pg.goto(url); pg.wait_for_selector("#tryit .tryit-b")
    def run(i,name):
        pg.locator("#tryit .tryit-b").nth(i).click()
        pg.wait_for_function("()=>[...document.querySelectorAll('#tryit .tryit-b')].every(x=>!x.disabled)",timeout=60000)
        pg.wait_for_timeout(300); pg.screenshot(path=f"{out}/{name}.png",full_page=True)
        print(name,"|",pg.inner_text("#answer")[:300].replace("\n"," "),"|",pg.inner_text("#checks")[:400].replace("\n"," "))
    run(0,"1-clean")
    pg.locator("#answer [data-b]").first.click(); pg.wait_for_selector("#ap"); pg.screenshot(path=f"{out}/2-brief.png",full_page=True)
    print("brief|",pg.inner_text("#brief")[:400].replace("\n"," "))
    pg.click("#ap"); pg.wait_for_selector("#sim"); pg.screenshot(path=f"{out}/3-sim.png",full_page=True); print("sim|",pg.inner_text("#sim"))
    pg.click('[data-t="ask"]'); run(1,"4-ambiguous")
    pg.select_option("#ov-m","revenue"); pg.select_option("#ov-d","region"); pg.click("#ov-go"); pg.wait_for_selector("#narr"); pg.screenshot(path=f"{out}/5-override.png",full_page=True); print("override|",pg.inner_text("#narr"))
    run(2,"6-refuse"); run(3,"7-faulty")
    pg.click('[data-t="eval"]'); pg.wait_for_selector("#eval table"); pg.screenshot(path=f"{out}/8-eval.png",full_page=True); print("eval|",pg.inner_text("#eval")[:300].replace("\n"," "))
    pg.click('[data-t="audit"]'); pg.wait_for_selector("#audit table"); pg.screenshot(path=f"{out}/9-audit.png",full_page=True); print("audit|",pg.inner_text("#audit")[:500].replace("\n"," "))
    if "--model" in sys.argv:
        pg.click('[data-t="ask"]'); pg.check("#usemodel"); pg.select_option("#inject",""); pg.fill("#q","Revenue by region"); pg.click("#go")
        pg.wait_for_function("()=>!document.querySelector('#go').disabled",timeout=300000); pg.wait_for_timeout(300)
        pg.screenshot(path=f"{out}/10-model.png",full_page=True)
        print("model|",pg.inner_text("#prov"),"|",pg.inner_text("#answer")[:200].replace("\n"," "),"|",pg.inner_text("#checks")[:500].replace("\n"," "))
    print("pageerrors",errs); b.close()
