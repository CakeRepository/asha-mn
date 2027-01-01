"""Read document links from CivicWeb's public meeting tabs."""

import re
from playwright.sync_api import sync_playwright
from urllib.parse import urljoin


def rendered(page, url):
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_selector('iframe[src*="/document/"]', state="attached", timeout=12000)
    frame = page.locator('iframe[src*="/document/"]').first
    agenda = frame.get_attribute("src")
    if not page.locator('button[id$="_AgendaDocument"]').is_visible():
        raise ValueError("No visible Agenda tab")
    docs = {"Agenda": urljoin(url, agenda)}
    btn = page.locator('button[id$="_MinutesDocument"]')
    if btn.is_visible():
        btn.click()
        page.wait_for_function(
            """old => [...document.querySelectorAll('iframe[src*="/document/"]')].some(el=>el.getAttribute('src')!==old)""",
            arg=agenda,
            timeout=9000,
        )
        docs["Minutes"] = urljoin(
            url,
            next(
                x
                for x in page.locator('iframe[src*="/document/"]').evaluate_all(
                    '(els)=>els.map(x=>x.getAttribute("src"))'
                )
                if x != agenda
            ),
        )
    if not all(
        re.fullmatch(r"https://burnsville\.civicweb\.net/document/\d+", v)
        for v in docs.values()
    ):
        raise ValueError("Invalid document URL")
    return docs


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for i in [6008, 6011, 6010]:
            print(
                rendered(
                    page,
                    "https://burnsville.civicweb.net/Portal/MeetingInformation.aspx?Id="
                    + str(i),
                ),
                flush=True,
            )
        browser.close()


def documents(meetings, sync, record, health, today, refresh):
    from datetime import datetime, timezone
    from time import sleep

    seen = {h["url"]: h for h in health.values() if h["label"] == "Document tabs"}

    def due(m):
        h = seen.get(m["link"])
        return (
            refresh
            or not h
            or h.get("failed")
            or (datetime.now(timezone.utc) - datetime.fromisoformat(h["success"])).days
            >= (1 if m["date"] >= str(today.replace(day=1)) else 30)
        )

    todo = list(filter(due, meetings))
    if not todo:
        return
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page()
        for meeting in todo:
            url = meeting["link"]

            def capture():
                docs.clear()
                docs.update(rendered(page, url))
                return page.content().encode()

            def parse(raw, u):
                for kind, href in docs.items():
                    yield record(
                        kind,
                        "City Council " + kind.lower(),
                        meeting["date"],
                        "City Council",
                        kind + " tab",
                        meeting["text"] + " · " + kind,
                        href,
                        group=meeting["id"],
                    )

            docs = {}
            parse.capture = capture
            sync("Burnsville", "Document tabs", url, parse, "Rendered HTML")
            sleep(1.2)
        browser.close()
