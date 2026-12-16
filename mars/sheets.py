"""Google Sheet (public CSV) ya uploaded Excel/CSV."""
from __future__ import annotations

import io
import re
from typing import Any
from urllib.parse import parse_qs, urlparse

import pandas as pd
import requests


def _sheet_csv_url(link: str) -> str:
    url = urlparse(link.strip())
    if url.scheme != "https" or "docs.google.com" not in url.netloc:
        raise ValueError("Sirf Google Sheet ka https link.")
    m = re.search(r"/spreadsheets/d/([a-zA-Z0-9-_]+)", url.path)
    if not m:
        raise ValueError("Google Sheet link sahi nahi.")
    qs = parse_qs(url.query)
    gid = (qs.get("gid") or ["0"])[0]
    if "gid=" in (url.fragment or ""):
        gid = re.search(r"gid=(\d+)", url.fragment).group(1)  # type: ignore
    return f"https://docs.google.com/spreadsheets/d/{m.group(1)}/export?format=csv&gid={gid}"


def _read_table(sheet_url: str = "", upload: Any = None) -> pd.DataFrame:
    if upload is not None:
        name = (upload.name or "").lower()
        data = upload.read()
        buf = io.BytesIO(data)
        if name.endswith(".csv"):
            return pd.read_csv(buf)
        return pd.read_excel(buf)
    if sheet_url.strip():
        csv_url = _sheet_csv_url(sheet_url)
        r = requests.get(csv_url, timeout=60)
        r.raise_for_status()
        if r.text.strip().startswith("<"):
            raise ValueError("Sheet nahi khuli. Link 'Anyone with the link' hona chahiye.")
        return pd.read_csv(io.StringIO(r.text))
    raise ValueError("Sheet link ya file chahiye.")


def _col(df: pd.DataFrame, *patterns: str) -> str | None:
    lower = {str(c).strip().lower(): c for c in df.columns}
    for p in patterns:
        for k, orig in lower.items():
            if re.search(p, k):
                return orig
    return None


def load_close_rows(sheet_url: str = "", upload: Any = None) -> list[dict]:
    df = _read_table(sheet_url, upload)
    id_c = _col(df, r"incident")
    remark_c = _col(df, r"remark|enclosure|comment")
    site_c = _col(df, r"request title|site code|sitecode")
    status_c = _col(df, r"current\s*status|^status$")
    if not id_c or not remark_c:
        raise ValueError("Sheet me Incident ID aur Remark column nahi mila.")
    rows = []
    for _, rec in df.iterrows():
        ticket = str(rec.get(id_c, "")).replace("'", "").replace('"', "").strip().upper()
        if not re.match(r"^IN\d{6}-\d{4,}$", ticket):
            continue
        rows.append(
            {
                "ticket": ticket,
                "site": str(rec.get(site_c, "")).strip().upper() if site_c else "",
                "remark": str(rec.get(remark_c, "")).strip(),
                "status": str(rec.get(status_c, "")).strip() if status_c else "",
            }
        )
    if not rows:
        raise ValueError("Sheet me incident id nahi mila.")
    return rows


def load_site_sheet(sheet_url: str = "", upload: Any = None) -> dict[str, dict]:
    df = _read_table(sheet_url, upload)
    site_c = _col(df, r"site|sitecode|site code|title")
    ckt_c = _col(df, r"ckt|circuit")
    tm_c = _col(df, r"\btm\b|partner|hcin|ott")
    if not site_c or not ckt_c:
        raise ValueError("Site sheet me site code aur CKT column chahiye.")
    out: dict[str, dict] = {}
    for _, rec in df.iterrows():
        site = str(rec.get(site_c, "")).strip().upper()
        m = re.search(r"\bXTN[A-Z0-9]+\b", site)
        if m:
            site = m.group(0)
        if not site.startswith("XTN"):
            continue
        ckt = str(rec.get(ckt_c, "")).strip()
        tm_raw = str(rec.get(tm_c, "")).strip().upper() if tm_c else ""
        tm = "HCIN" if "HCIN" in tm_raw else "ONE OTT"
        out[site] = {"ckt": ckt, "tm": tm}
    if not out:
        raise ValueError("Site sheet me XTN site nahi mili.")
    return out
