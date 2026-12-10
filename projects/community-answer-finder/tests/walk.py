"""Browser walk of the guided path: python tests/walk.py <base url> <screenshot dir>."""

import sys

from playwright.sync_api import expect, sync_playwright

base, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    page = p.chromium.launch().new_page(viewport={"width": 1100, "height": 900})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base)
    slow = {"timeout": 90000}

    def shot(name):
        page.screenshot(path=f"{out}/{name}.png", full_page=True)

    page.get_by_role("button", name="Paraphrase").click()
    expect(page.locator("#answer")).to_contain_text("Answered", **slow)
    expect(page.locator("#out")).to_contain_text("Webhooks arriving twice")
    shot("1-paraphrase")
    page.get_by_role("button", name="No answer yet").click()
    expect(page.locator("#answer")).to_contain_text("No accepted answer yet", **slow)
    page.get_by_role("button", name="Injection").click()
    expect(page.locator("#answer")).to_contain_text("Refused", **slow)
    page.uncheck("#model")
    page.get_by_role("button", name="Private channel").click()
    expect(page.locator("#answer")).to_be_visible(**slow)
    expect(page.locator("#out")).not_to_contain_text("Pricing change preview")
    page.select_option("#viewer", "advisor")
    page.click("#go")
    expect(page.locator("#out")).to_contain_text("Pricing change preview", **slow)
    shot("2-private-as-advisor")
    page.click("[data-tab=live]")
    page.click("#send")
    expect(page.locator("#eout")).to_contain_text("indexed", **slow)
    page.click("#again")
    expect(page.locator("#eout")).to_contain_text("Already processed", **slow)
    shot("3-slack-event")
    page.click("[data-tab=plan]")
    page.click("#build")
    expect(page.locator("#pout")).to_contain_text("Office hours: CRM sync", **slow)
    page.click("[data-polish='0']")
    expect(page.locator("#pout [data-polish='0']")).to_have_text("Rewrite with a model", **slow)
    page.click("[data-approve='0']")
    expect(page.locator("#s0")).to_contain_text("posted (simulated)", **slow)
    page.click("[data-approve='0']")
    expect(page.locator("#s0")).to_contain_text("not sent twice", **slow)
    shot("4-plan")
    page.click("[data-tab=eval]")
    page.click("#runeval")
    expect(page.locator("#vout")).to_contain_text("Gate passed", **slow)
    shot("5-eval")
    assert not errors, errors
    print("WALK PASS")
