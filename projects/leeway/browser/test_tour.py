"""The guided tour in a real browser against a running server: BASE_URL=http://127.0.0.1:8080 pytest browser"""
import os
import re

import pytest
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get("BASE_URL", "http://127.0.0.1:8080")


@pytest.fixture(params=[(1360, 900), (390, 844)], ids=["desktop", "phone"])
def page(request):
    with sync_playwright() as p:
        browser = p.chromium.launch()
        ctx = browser.new_context(viewport={"width": request.param[0], "height": request.param[1]})
        ctx.route(re.compile("cloudflareinsights|beacon"), lambda r: r.abort())
        pg = ctx.new_page()
        pg.set_default_timeout(20000)
        errors: list[str] = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        yield pg
        browser.close()
        assert not errors


def no_sideways_scroll(page):
    assert page.evaluate("document.documentElement.scrollWidth") <= page.viewport_size["width"]


def test_tour_end_to_end(page):
    page.goto(BASE)
    expect(page.get_by_role("heading", name="How much of this work may an AI decide alone?")).to_be_visible()
    no_sideways_scroll(page)
    page.get_by_role("button", name="3-minute tour").click()
    tour = page.get_by_role("complementary", name="Guided tour")
    next_step = tour.get_by_role("button", name="Next")
    next_step.click()
    expect(page.get_by_role("heading", name="Pharmacy / Weight Control")).to_be_visible()
    next_step.click()
    next_step.click()
    page.get_by_role("button", name="Test “approve every case”").click()
    expect(page.get_by_text("blocked by the gate")).to_be_visible()
    no_sideways_scroll(page)
    next_step.click()
    page.get_by_role("button", name="Use an example answer").click()
    page.get_by_role("button", name="Propose a condition and replay it").click()
    expect(page.locator(".proposal, .panel .error").first).to_be_visible(timeout=60000)
    no_sideways_scroll(page)
    next_step.click()
    page.get_by_role("button", name="Call check_case from this page").click()
    expect(page.locator("pre")).to_contain_text(re.compile("approve|route_to_person"))
    tour.get_by_role("button", name="Finish").click()
    expect(tour).to_have_count(0)
    no_sideways_scroll(page)


def test_every_view_fits_and_own_file_works(page):
    for view in ("map/dmhc", "take/dmhc", "checks/dmhc", "own/dmhc"):
        page.goto(f"{BASE}/#/{view}")
        expect(page.locator("main h1")).to_be_visible()
        page.wait_for_load_state("networkidle")
        no_sideways_scroll(page)
    page.get_by_role("button", name="Try a generated warranty export").click()
    expect(page.get_by_text("Generated data.")).to_be_visible()
    expect(page.get_by_role("cell", name="Battery pack")).to_be_visible()
    no_sideways_scroll(page)
