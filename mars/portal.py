"""Shared Playwright login + desk helpers."""
from __future__ import annotations

import re
from collections.abc import Callable
from typing import Any

from playwright.async_api import Browser, Page, async_playwright

LogFn = Callable[[str], None]


async def launch_browser() -> tuple[Any, Browser, Page]:
    pw = await async_playwright().start()
    browser = await pw.chromium.launch(
        headless=True,
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    page = await browser.new_page(viewport={"width": 1440, "height": 900}, ignore_https_errors=True)
    page.set_default_timeout(60000)
    return pw, browser, page


async def login(page: Page, origin: str, user: str, password: str, log: LogFn) -> None:
    url = f"{origin}/MARS/LoginPage.do"
    last = "Login page nahi khula."
    for attempt in range(4):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await page.locator("#userName").wait_for(state="visible", timeout=30000)
            await page.locator("#userName").fill(user)
            await page.locator("#password").fill(password)
            await page.locator("#loginId").click()
            for _ in range(40):
                if "LoginPage" not in page.url:
                    return
                clicked = await page.evaluate(
                    """() => {
                    const yes = document.getElementById('yesBtn');
                    if (yes) { yes.click(); return 'yes'; }
                    const text = document.body?.innerText || '';
                    if (/invalid|incorrect|wrong password/i.test(text)) return 'bad';
                    return '';
                }"""
                )
                if clicked == "yes":
                    log("Pehle se session tha. Yes dabaya.")
                if clicked == "bad":
                    raise RuntimeError("User id ya password galat.")
                await page.wait_for_timeout(500)
            if "LoginPage" not in page.url:
                return
            last = "Login ke baad bhi LoginPage."
        except Exception as e:
            last = str(e)
            await page.wait_for_timeout(1500)
    raise RuntimeError(f"Login fail. {last}")


async def open_desk(page: Page, origin: str, log: LogFn) -> None:
    targets = [
        f"{origin}/ITSM/viewTicketList.do?isHomePageClick=yes",
        f"{origin}/MARS/reDirectionPage.do?module=main_menu_newui",
    ]
    last = "Service Desk nahi khula."
    for url in targets:
        for attempt in range(3):
            try:
                log(f"Desk khol rahe hain… ({attempt + 1})")
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
                await page.wait_for_timeout(1500)
                # best-effort: search box or list
                ok = await page.locator("#sdSearch").count()
                if ok:
                    log("Service Desk khul gaya.")
                    return
                body = await page.locator("body").inner_text()
                if re.search(r"IN\d{6}-\d{4,}", body):
                    log("Ticket list dikh rahi hai.")
                    return
                last = "Desk page load, controls nahi mile."
            except Exception as e:
                last = str(e)
                await page.wait_for_timeout(1200)
    raise RuntimeError(last)


async def find_ticket(page: Page, ticket: str) -> dict | None:
    """Search ticket via portal AJAX if jQuery present."""
    try:
        await page.wait_for_function("() => Boolean(window.$)", timeout=15000)
    except Exception:
        pass
    for _ in range(2):
        found = await page.evaluate(
            """async (id) => {
            return await new Promise((resolve) => {
              const jq = window.$;
              if (!jq) { resolve(null); return; }
              jq.ajax({
                url: new URL('searchTicket.do', location.href).toString(),
                type: 'POST',
                data: `searchTicketPageNo=1&searchText=${encodeURIComponent(id)}&searchLimit=8&projectId=3`,
                dataType: 'json',
                success: (rows) => {
                  const details = (Array.isArray(rows) ? rows : []).flatMap(r => r.projectDetails || []);
                  const hit = details.find(item => String(item.ticketRequestId || '').toUpperCase() === id.toUpperCase());
                  resolve(hit ? { problemId: String(hit.ticketProblemId), title: String(hit.ticketTitle || '') } : null);
                },
                error: () => resolve(null)
              });
            });
            }""",
            ticket,
        )
        if found:
            return found
        await page.wait_for_timeout(600)
    return None


async def open_ticket_page(page: Page, origin: str, problem_id: str) -> bool:
    url = (
        f"{origin}/ITSM/setSessionData.do?isFromOtherUrl=yes&showEditPage=yes"
        f"&problemId={problem_id}&isGrid=1"
    )
    await page.goto(url, wait_until="domcontentloaded", timeout=60000)
    for _ in range(20):
        for frame in page.frames:
            try:
                if await frame.locator("a.stateChange-lnk").count():
                    return True
            except Exception:
                continue
        await page.wait_for_timeout(500)
    return False
