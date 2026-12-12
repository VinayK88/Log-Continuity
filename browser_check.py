"""End-to-end smoke test for the generated local report. CI only."""

import json
from pathlib import Path
from shutil import which

from playwright.sync_api import sync_playwright

from studio import NOW, build, render, sample


def test_dashboard():
    target = Path("dashboard.html").resolve()
    target.write_text(render(build(sample(), NOW, True)), encoding="utf-8")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=which("google-chrome"))
        page = browser.new_page(viewport={"width": 1280, "height": 960})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(target.as_uri())
        assert not errors, errors
        page.set_default_timeout(5000)
        if page.locator("#next").is_enabled():
            page.locator("#next").click()
            page.locator("#back").click()
        page.locator("#rows button").first.click()
        assert page.locator("dialog").is_visible()
        page.locator("#close").click()
        page.locator("#status").select_option(index=2)
        with page.expect_download() as download:
            page.locator("#export").click()
        data = json.loads(download.value.path().read_text())
        assert len(data["records"]) > 0
        page.locator("#search").fill("zzzzzzzz")
        assert page.locator("#rows tr").count() == 0
        page.locator("#search").fill("")
        page.locator("#status").select_option(index=0)
        for opt in page.locator("#choices button").all():
            opt.click()
            assert page.locator("#rows tr").count() > 0
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= 390")
        assert not errors, errors
        page.goto(Path("evaluation.html").resolve().as_uri())
        assert page.locator("tbody tr").count() > 0
        page.locator("input").fill("no-match-987654")
        assert page.locator("tbody tr:visible").count() == 0
        page.locator("input").fill("")
        assert page.locator("tbody tr:visible").count() > 0
        assert not errors, errors
        browser.close()


if __name__ == "__main__":
    test_dashboard()
