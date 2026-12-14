"""Optional online smoke test for the rendered guide and current SDR box demos."""

import os
import sys
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


LOCAL = Path(__file__).resolve().parents[1] / "_site/SDR-revival/index.html"
PROJECT = "https://fantuznet.github.io/SDR-revival/"
CHAPTERS = {
    "signals": "#scene tr",
    "adsb": "#planes tr",
    "tdoa": "#fix span",
    "dashboard": "#devices .card",
    "inventions": "#cards .card",
}


def check(browser, url):
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    # Exercise Leaflet overlays and its offline fallback without requesting tiles.
    page.route("https://tile.openstreetmap.org/**", lambda route: route.abort())
    expect.set_options(timeout=25_000)
    page.goto(url + "#demo-signals", wait_until="domcontentloaded")
    for name, selector in CHAPTERS.items():
        chapter = page.locator(f'[data-demo="{name}"]')
        if name != "signals":
            chapter.press("Enter")
        expect(chapter).to_have_attribute("aria-current", "step")
        path = "dashboard/" if name == "dashboard" else name + ".html"
        expect(page.locator("#standalone")).to_have_attribute("href", PROJECT + path)
        frame = page.frame_locator("#stage iframe")
        expect(frame.locator(selector).first).to_be_visible()
        expect(page.locator("#loading")).to_be_hidden()
        if name in ("signals", "adsb", "tdoa"):
            pause = frame.locator("[data-act=play]")
            pause.click()
            expect(pause).to_have_text("Play")
            frame.locator(".player input").fill("700")
        if name == "tdoa":
            frame.locator("#show-plan").check()
            expect(frame.locator(".leaflet-image-layer")).to_have_count(1)
        if name == "dashboard":
            expect(frame.locator("#live")).to_have_text("replay")
            frame.locator("#replay-pause").click()
            expect(frame.locator("#replay-pause")).to_have_text("Play")
        if name == "inventions":
            expect(frame.locator("#map-legend span").first).to_be_visible()
            expect(frame.locator("#cards")).not_to_contain_text("demo failed")
        for width in (375, 1366):
            page.set_viewport_size({"width": width, "height": 850})
            for root in (page, frame):
                fits = root.locator("html").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
                if not fits:
                    raise AssertionError(f"{name} overflows at {width}px")
        print(f"Passed {name}")
    page.locator("#try").press("Enter")
    expect(page.locator("#waterfall h2")).to_be_in_viewport()
    page.locator('[data-tune="650"]').press("Enter")
    expect(page.locator("#frequency")).to_have_text("650 kHz")
    if errors:
        raise AssertionError(errors)
    print("Passed tuner")


if __name__ == "__main__":
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ.get("CHROMIUM_PATH"))
        try:
            check(browser, sys.argv[1] if len(sys.argv) > 1 else LOCAL.as_uri())
        finally:
            browser.close()
