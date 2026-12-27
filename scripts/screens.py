"""Exercise the report's public controls and capture the actual Chromium output."""

from pathlib import Path
import sys
from playwright.sync_api import sync_playwright


def capture(directory):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1360, "height": 960})
        faults = []
        page.on("pageerror", faults.append)
        page.goto((directory / "report.html").resolve().as_uri())
        if page.locator(".metric strong").first.inner_text() != "2":
            raise RuntimeError("unexpected baseline")
        page.screenshot(path=directory / "overview.png")
        page.locator(".issue").first.click()
        page.locator("dialog table").wait_for()
        page.locator("#close").click()
        page.locator("#deployment").select_option("v2")
        if page.locator(".metric strong").first.inner_text() != "4":
            raise RuntimeError("unexpected deployment")
        page.get_by_role("button", name="Routes").click()
        page.get_by_label("Filter by path").fill("/guide")
        page.locator("button.route").first.click()
        page.locator("dialog").wait_for()
        page.locator("#close").click()
        page.get_by_role("button", name="Changes").click()
        page.screenshot(path=directory / "changes.png")
        page.get_by_role("button", name="Exposure").click()
        if "Missing" not in page.locator("main table").inner_text():
            raise RuntimeError("missing-data semantics")
        page.screenshot(path=directory / "exposure.png")
        page.set_viewport_size({"width": 390, "height": 844})
        page.get_by_role("button", name="Overview").click()
        page.screenshot(path=directory / "mobile.png", full_page=True)
        if faults or page.evaluate("document.documentElement.scrollWidth") > 390:
            raise RuntimeError("dashboard error or overflow")
        page.set_viewport_size({"width": 1360, "height": 960})
        for site, count in (("owned-site", "1"), ("portfolio", "8")):
            page.goto((directory / f"{site}.html").resolve().as_uri())
            if page.locator(".metric strong").first.inner_text() != count:
                raise RuntimeError("owned capture mismatch")
            page.screenshot(path=directory / f"{site}.png")
            page.get_by_role("button", name="Request trace").click()
            page.locator("dialog table").wait_for()
        if faults:
            raise RuntimeError("owned report error")
        browser.close()


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] in ("-h", "--help"):
        print("Usage: screens.py DIRECTORY")
        raise SystemExit(0)
    if len(sys.argv) != 2 or sys.argv[1].startswith("-"):
        raise SystemExit("Usage: screens.py DIRECTORY")
    capture(Path(sys.argv[1]))
