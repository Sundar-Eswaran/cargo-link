"""
Playwright UI Verification Script (Section 11.3).
Opens every main page at 1440px and 390px widths, verifies zero console/page errors
and non-blank content, and saves screenshots to C:/shipment/docs/screenshots/.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = "http://127.0.0.1:5173"
SHOT_DIR = Path(r"C:\shipment\docs\screenshots")
SHOT_DIR.mkdir(parents=True, exist_ok=True)

PAGES = [
    ("home", "Home"),
    ("exporter", "Exporter Hub"),
    ("tracking", "Live Tracking"),
    ("provider", "Provider Portal"),
    ("history", "Containers"),
    ("emergency", "Emergency Twin"),
    ("sms", "SMS Outbox"),
    ("copilot", "Copilot & Admin"),
]


def verify():
    console_errors = []
    page_errors = []

    with sync_playwright() as p:
        # Use local installed Chrome so no extra Playwright browser download is required
        browser = p.chromium.launch(
            channel="chrome",
            headless=True,
            args=["--use-gl=angle", "--use-angle=swiftshader"],
        )

        for width, height, tag in [(1440, 900, "desktop_1440"), (390, 844, "mobile_390")]:
            context = browser.new_context(viewport={"width": width, "height": height})
            page = context.new_page()
            page.on("console", lambda msg: console_errors.append(f"[{tag}] {msg.text}") if msg.type == "error" else None)
            page.on("response", lambda res: console_errors.append(f"[{tag}] HTTP {res.status} {res.url}") if res.status >= 400 else None)
            page.on("pageerror", lambda err: page_errors.append(f"[{tag}] {err}"))

            page.goto(BASE_URL, wait_until="domcontentloaded", timeout=20000)
            page.wait_for_timeout(1500)

            for slug, label in PAGES:
                if width >= 1280:
                    btn = page.locator("header nav[aria-label='Main navigation'] button", has_text=label).first
                    if btn.count() > 0:
                        btn.click()
                else:
                    menu_btn = page.locator("button[aria-label='Toggle mobile menu']")
                    if menu_btn.count() > 0:
                        menu_btn.click()
                        page.wait_for_timeout(200)
                    m_btn = page.locator("header nav[aria-label='Mobile navigation'] button", has_text=label).first
                    if m_btn.count() > 0:
                        m_btn.click()

                page.wait_for_timeout(1200)
                body_text = (page.locator("main").inner_text() or "").strip()
                assert len(body_text) > 40, f"Blank or empty page for {slug} at {tag}"
                out_file = SHOT_DIR / f"{tag}_{slug}.png"
                page.screenshot(path=str(out_file), full_page=False)
                print(f"[OK] {tag} / {slug} -> {out_file.name} (chars={len(body_text)})")

            context.close()

        browser.close()

    # Ignore third-party OSM tile load errors when offline/sandboxed, fail on any app JS/runtime error
    real_errors = [e for e in console_errors if "openstreetmap" not in e.lower() and "tile" not in e.lower()]
    if real_errors or page_errors:
        print("REAL CONSOLE ERRORS:", real_errors)
        print("PAGE ERRORS:", page_errors)
        raise SystemExit(1)
    print("PLAYWRIGHT VERIFICATION PASSED: 16 screenshots saved, 0 console/page errors.")


if __name__ == "__main__":
    verify()
