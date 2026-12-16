"""Assign to FE for given incidents."""
from __future__ import annotations

import re
from collections.abc import Callable
from urllib.parse import urlparse

from mars.portal import find_ticket, launch_browser, login, open_desk, open_ticket_page

LogFn = Callable[[str], None]


async def run_assign(
    portal_url: str,
    user: str,
    password: str,
    tickets: list[str],
    site_map: dict[str, dict],
    on_log: LogFn,
) -> dict:
    origin = urlparse(portal_url).scheme + "://" + urlparse(portal_url).netloc
    results: list[dict] = []
    pw = browser = page = None
    try:
        pw, browser, page = await launch_browser()
        on_log(f"Assign shuru. {len(tickets)} incident.")
        await login(page, origin, user, password, on_log)
        on_log("Login ho gaya.")
        await open_desk(page, origin, on_log)
        for ticket in tickets:
            on_log(f"{ticket} dhoondh rahe hain.")
            found = await find_ticket(page, ticket)
            if not found:
                results.append({"ticket": ticket, "ok": False, "summary": "Search me nahi mila"})
                continue
            title = (found.get("title") or "").upper()
            if title and not title.startswith("XTN") and "XTN" not in title:
                results.append({"ticket": ticket, "ok": True, "skipped": True, "summary": "XTN nahi, skip"})
                on_log(f"{ticket} XTN nahi. Skip.")
                continue
            ok_page = await open_ticket_page(page, origin, found["problemId"])
            if not ok_page:
                results.append({"ticket": ticket, "ok": False, "summary": "Ticket page nahi khula"})
                continue
            body = await page.locator("body").inner_text()
            site_m = re.search(r"\bXTN[A-Z0-9]+\b", (title + " " + body).upper())
            site = site_m.group(0) if site_m else ""
            if not site or site not in site_map:
                results.append(
                    {
                        "ticket": ticket,
                        "ok": True,
                        "skipped": True,
                        "summary": f"{site or 'site'} sheet me nahi",
                    }
                )
                on_log(f"{ticket}: site sheet me nahi.")
                continue
            row = site_map[site]
            comment = f"CKT ID : {row['ckt']}\nPlease check issue and resolve asap"
            on_log(f"{ticket} {site} → {row['tm']} / {row['ckt']}")
            wrote = await page.evaluate(
                """(text) => {
                const editor = window.CKEDITOR && window.CKEDITOR.instances && window.CKEDITOR.instances.stateComment;
                const area = document.querySelector('#stateComment');
                if (!editor && !area) return false;
                try { editor && editor.setData(text.replace(/\n/g,'<br>')); } catch (e) {}
                if (area) area.value = text;
                return true;
                }""",
                comment,
            )
            confirmed = False
            for frame in page.frames:
                try:
                    btn = frame.get_by_role("button", name="Confirm")
                    if await btn.count():
                        await btn.first.click(timeout=3000)
                        confirmed = True
                        break
                except Exception:
                    continue
            if confirmed and wrote:
                results.append({"ticket": ticket, "ok": True, "summary": f"Assign try OK. {site} {row['tm']}"})
                on_log(f"{ticket}: Confirm dabaya.")
            else:
                results.append(
                    {
                        "ticket": ticket,
                        "ok": False,
                        "summary": "Assign form adha — dropdown/Confirm check karo",
                    }
                )
                on_log(f"{ticket}: form complete nahi hua.")
        done = sum(1 for r in results if r.get("ok") and not r.get("skipped"))
        return {
            "ok": done > 0,
            "summary": f"{done}/{len(tickets)} assign attempt.",
            "results": results,
        }
    except Exception as e:
        on_log(str(e))
        return {"ok": False, "summary": str(e), "results": results}
    finally:
        if browser:
            await browser.close()
        if pw:
            await pw.stop()
