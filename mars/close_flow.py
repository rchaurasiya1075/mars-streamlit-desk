"""Close tickets from job list."""
from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlparse

from mars.portal import find_ticket, launch_browser, login, open_desk, open_ticket_page
from mars.rules import match_remark

LogFn = Callable[[str], None]


def preview_close_jobs(rows: list[dict]) -> list[dict]:
    jobs = []
    seen = set()
    for row in rows:
        ticket = row["ticket"]
        if ticket in seen:
            continue
        seen.add(ticket)
        status = (row.get("status") or "").strip()
        if status and status.lower() != "resolved":
            continue
        rule = match_remark(row.get("remark") or "")
        if not rule:
            continue
        jobs.append(
            {
                "ticket": ticket,
                "site": row.get("site") or "",
                "related": rule["related"],
                "classification": rule["classification"],
                "comment": rule["comment"],
            }
        )
    return jobs


async def run_close_jobs(
    portal_url: str,
    user: str,
    password: str,
    jobs: list[dict],
    on_log: LogFn,
) -> dict:
    origin = urlparse(portal_url).scheme + "://" + urlparse(portal_url).netloc
    results: list[dict] = []
    pw = browser = page = None
    try:
        pw, browser, page = await launch_browser()
        on_log(f"List me {len(jobs)} ticket.")
        on_log("Login shuru.")
        await login(page, origin, user, password, on_log)
        on_log("Login ho gaya.")
        await open_desk(page, origin, on_log)
        for job in jobs:
            ticket = job["ticket"]
            on_log(f"{ticket} dhoondh rahe hain.")
            found = await find_ticket(page, ticket)
            if not found:
                results.append({"ticket": ticket, "ok": False, "summary": "Search me nahi mila"})
                on_log(f"{ticket} nahi mila.")
                continue
            ok_page = await open_ticket_page(page, origin, found["problemId"])
            if not ok_page:
                results.append({"ticket": ticket, "ok": False, "summary": "Ticket page nahi khula"})
                on_log(f"{ticket}: page nahi khula.")
                continue
            # Best-effort close UI — portal DOM varies; mark for manual verify if Confirm path fails
            try:
                related = job["related"]
                classification = job["classification"]
                comment = job["comment"]
                on_log(f"{ticket}: Close try — {related} / {classification}")
                # Click state change if present
                for frame in page.frames:
                    try:
                        link = frame.locator("a.stateChange-lnk").first
                        if await link.count():
                            await link.click(timeout=3000)
                            break
                    except Exception:
                        continue
                await page.wait_for_timeout(800)
                # Write comment via CKEDITOR or textarea if present
                wrote = await page.evaluate(
                    """(text) => {
                    const html = text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/\n/g,'<br>');
                    const editor = window.CKEDITOR && window.CKEDITOR.instances && window.CKEDITOR.instances.stateComment;
                    const area = document.querySelector('#stateComment');
                    if (!editor && !area) return false;
                    try { editor && editor.setData(html); } catch (e) {}
                    if (area) area.value = text;
                    return true;
                    }""",
                    comment,
                )
                if not wrote:
                    on_log(f"{ticket}: comment box nahi mila — form manually check karo.")
                # Try Confirm
                confirmed = False
                for frame in page.frames:
                    try:
                        btn = frame.get_by_role("button", name="Confirm")
                        if await btn.count():
                            await btn.first.click(timeout=3000)
                            confirmed = True
                            break
                        link = frame.locator("a", has_text="Confirm")
                        if await link.count():
                            await link.first.click(timeout=3000)
                            confirmed = True
                            break
                    except Exception:
                        continue
                if confirmed:
                    results.append(
                        {
                            "ticket": ticket,
                            "ok": True,
                            "summary": f"Confirm dabaya. {related} / {classification}",
                        }
                    )
                    on_log(f"{ticket}: Confirm dabaya.")
                else:
                    results.append(
                        {
                            "ticket": ticket,
                            "ok": False,
                            "summary": "Confirm nahi mila — dropdown manually verify",
                        }
                    )
                    on_log(f"{ticket}: Confirm nahi mila.")
            except Exception as e:
                results.append({"ticket": ticket, "ok": False, "summary": str(e)})
                on_log(f"{ticket} ruk gaya: {e}")
        closed = sum(1 for r in results if r.get("ok"))
        return {
            "ok": closed > 0,
            "summary": f"{closed}/{len(jobs)} close attempt ok.",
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
