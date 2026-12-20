"""Optional end-to-end UI check. Run with Playwright and Chromium, using synthetic data."""

import argparse
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from personal_agent.models import Guide, Qwen
from personal_agent.store import Store
from personal_agent.web import Server


def exercise(page, model, folder):
    live = isinstance(model, Qwen)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.set_default_timeout(10000)

    def shot(name):
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(folder / (name + ".png")), animations="disabled")
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        assert page.evaluate("document.querySelector('main').scrollWidth <= document.querySelector('main').clientWidth")

    def send(text=None):
        if text:
            page.fill("#prompt", text)
        count = page.locator(".reply").count()
        page.click("#send")
        expect(page.locator(".reply")).to_have_count(count + 1, timeout=100000)
        return page.locator(".reply").last.inner_text()

    def memory():
        page.click("#context")
        page.get_by_role("switch").click()
        expect(page.get_by_role("switch")).to_be_checked()
        page.click("#closeDrawer")

    page.set_viewport_size({"width": 1440, "height": 900})
    expect(page.locator("#model")).to_have_text(model.name)
    assert "#" not in page.url
    shot("home")
    page.set_viewport_size({"width": 390, "height": 844})
    shot("mobile")
    page.click("#expand")
    page.click("#new")
    page.click("#project")
    page.get_by_label("Project", exact=True).fill("Orchard")
    page.get_by_role("button", name="Research", exact=True).click()
    page.get_by_role("button", name="Apply").click()
    page.click("#starterCalc")
    assert "75" in send()
    page.get_by_role("button", name="Helpful", exact=True).click()
    expect(page.locator(".selected")).to_have_count(1)
    page.locator(".trace summary").click()
    shot("mobile-chat")
    page.set_viewport_size({"width": 1366, "height": 840})
    page.click("#new")
    page.click("#starterPlan")
    send()
    steps = page.locator("#plan input")
    assert steps.count() >= 2
    first = steps.first
    first.check()
    expect(first).to_be_checked()
    assert "1 of" in send("What is the next incomplete step in my plan?" if live else "Next step")
    page.locator("#plan").get_by_role("button", name="Edit plan").click()
    edit = page.get_by_label("Steps, one per line")
    original = edit.input_value().splitlines()
    edit.fill("\n".join([original[0], "Check the outline", *original[2:]]))
    page.get_by_role("button", name="Save plan").click()
    expect(page.locator("#plan")).to_contain_text("Check the outline")
    expect(steps.first).to_be_checked()
    shot("plan")
    page.click("#new")
    memory()
    send("Remember that our project codename is Juniper." if live else "Remember codename = Juniper")
    page.get_by_role("button", name="Review & save").click()
    page.get_by_role("button", name="Save memory").click()
    expect(page.locator(".suggestion")).to_have_count(0)
    page.click("#new")
    expect(page.locator("#memory")).to_have_text("Memory off")
    memory()
    assert "Juniper" in send("What is our project codename?" if live else "Search codename")
    page.locator(".citations button").first.click()
    expect(page.locator(".sourceText")).to_contain_text("Juniper")
    page.click("#closeModal")
    page.click("#context")
    expect(page.locator("#settings")).to_contain_text("Juniper")
    shot("context")
    page.get_by_role("button", name="Forget memory").click()
    page.get_by_role("button", name="Forget", exact=True).click()
    expect(page.locator("#settings")).not_to_contain_text("Juniper")
    page.click("#closeDrawer")
    page.locator(".citations button").first.click()
    expect(page.locator("#notice")).to_contain_text("no longer available")
    if not live:
        assert "No matching" in send("Search codename")
        page.set_input_files("#file", {"name": "note.md", "mimeType": "text/markdown",
                                       "buffer": b"Pilot: 18/24 <img src=x onerror=alert(1)>"})
        page.get_by_role("button", name="Attach to chat").click()
        expect(page.locator("#files")).to_contain_text("note.md")
        assert "18/24" in send("Search Pilot")
        assert not page.locator(".reply img").count()
        page.locator(".citations button").last.click()
        expect(page.locator(".sourceText")).to_contain_text("18/24")
        assert not page.locator(".sourceText img").count()
        page.click("#closeModal")
        page.click("#context")
        page.get_by_role("button", name="Read note").click()
        expect(page.locator(".sourceText")).to_contain_text("18/24")
        page.click("#closeModal")
        page.get_by_role("button", name="Detach note").click()
        page.get_by_role("button", name="Remove", exact=True).click()
        expect(page.locator("#files")).to_be_empty()
        page.click("#closeDrawer")
        page.reload()
        expect(page.locator("#history .entry")).to_have_count(4)
        page.click("#search")
        page.get_by_label("Title or project").fill("Plan a project")
        expect(page.locator("#content .entry")).to_have_count(1)
        page.locator("#content .entry button").first.click()
        expect(page.locator("#plan input").first).to_be_checked()
        page.locator("#history .active").hover()
        page.locator("#history .active .icon").click()
        page.locator("#modal .danger").click()
        expect(page.locator("#history .entry")).to_have_count(3)
    assert not errors, errors
    print(model.name, "browser scenarios passed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qwen", action="store_true")
    parser.add_argument("--screenshots", type=Path)
    args = parser.parse_args()
    model = Qwen() if args.qwen else Guide()
    store = Store()
    with Server(store, model) as server, sync_playwright() as playwright:
        Thread(target=server.serve_forever, daemon=True).start()
        browser = playwright.chromium.launch()
        page = browser.new_page()
        try:
            page.goto(f"http://127.0.0.1:{server.server_port}/#{server.token}")
            exercise(page, model, args.screenshots)
        finally:
            browser.close()
            server.shutdown()
            store.close()


if __name__ == "__main__":
    main()
