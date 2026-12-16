"""Close remark → Related / Classification / Comment rules."""
from __future__ import annotations

import re
from typing import Callable


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").lower()).strip()


Rule = tuple[str, str, str, Callable[[str], bool]]

CLOSE_RULES: list[Rule] = [
    (
        "Cannot Duplicate",
        "No changes done",
        "Site not delivered as per MARS portal. Ticket closed. Please contact Project/Feasibility team for further assistance.",
        lambda t: "not been delivered" in t or "not delivered" in t or "site is not been delivered" in t,
    ),
    (
        "Force Majeure",
        "Others",
        "Broadband/Air Fiber services has been rolled back by ISP.Location has become Technically not feasible",
        lambda t: any(k in t for k in ("not feasible", "non feasible", "non-feasible", "not been provided", "had not been provided")),
    ),
    (
        "Third Party",
        "Fibre Cut",
        "Link was down due to fiber cut and same was restored.",
        lambda t: bool(re.search(r"fib(?:re|er)\s*-?\s*cut|fib(?:re|er)-cut|fib(?:re|er)\s+issue", t))
        or ("rat bite" in t and "fib" in t),
    ),
    (
        "Third Party",
        "Others",
        "Suspected temporary broadband disconnection due to Payment updation issue.",
        lambda t: "payment" in t,
    ),
    (
        "Third Party",
        "Maintenance activity by ISP",
        "Maintenance activity by ISP",
        lambda t: "planned outage" in t or "maintenance activity" in t,
    ),
    (
        "Third Party",
        "Power outage at ISP Node",
        "Link was down due to ISP infra issue.Post resolution link restored.",
        lambda t: "exchange power" in t or "power outage at isp" in t or ("isp node" in t and "power" in t),
    ),
    (
        "Third Party",
        "Backend /Upstream issue/Node isolation at ISP end",
        "ISP cleared backend sessions post which BB connectivity restored",
        lambda t: "backend session" in t or ("cleared" in t and "session" in t and "backend" in t),
    ),
    (
        "Third Party",
        "Backend /Upstream issue/Node isolation at ISP end",
        "Link was down due to ISP infra issue.Post resolution link restored.",
        lambda t: any(
            k in t
            for k in (
                "backend",
                "network outage",
                "outages",
                "olt issue",
                "main server",
                "mail line fail",
                "main line fail",
                "area down",
                "node isolation",
                "upstream",
            )
        ),
    ),
    (
        "House keeping",
        "Power outage at site",
        "Link was down due to power outage at site.",
        lambda t: "optical" not in t
        and (
            "customer end power" in t
            or "customer power" in t
            or "power outage at site" in t
            or bool(re.search(r"due to [^.]{0,40}power issue", t))
        ),
    ),
    (
        "Cannot Duplicate",
        "No changes done",
        "Observed Broadband working fine and sessions shared by ISP.No changes done by ISP, later confirmed by customer & observed to be working fine",
        lambda t: "different link" not in t
        and "airtel is down" not in t
        and any(k in t for k in ("no issue found", "no issue was found", "no changes", "came up automatically", "link came up automatically")),
    ),
]


def match_remark(remark: str) -> dict[str, str] | None:
    t = _norm(remark)
    if not t:
        return None
    for related, classification, comment, test in CLOSE_RULES:
        if test(t):
            return {"related": related, "classification": classification, "comment": comment}
    return None
