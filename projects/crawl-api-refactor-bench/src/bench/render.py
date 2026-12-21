"""Pages whose data is built by JavaScript need a browser. With SELENIUM_URL set (a remote WebDriver) this opens the
page there. Without it the page's embedded JSON stands in for the rendered DOM, and the API says so."""
import os


def rendering_mode() -> str:
    return "selenium" if os.environ.get("SELENIUM_URL") else "snapshot"


def render(html: str) -> str:
    if rendering_mode() == "snapshot":
        return html
    from selenium import webdriver  # imported lazily: not installed in the demo image

    opts = webdriver.ChromeOptions()
    opts.add_argument("--headless=new")
    driver = webdriver.Remote(command_executor=os.environ["SELENIUM_URL"], options=opts)
    try:
        driver.get("data:text/html;charset=utf-8," + html)
        return driver.page_source
    finally:
        driver.quit()
