"""MARS Streamlit Desk — alag project, purane Node bot ko nahi chhedta."""
from __future__ import annotations

import asyncio
from typing import Any

import pandas as pd
import streamlit as st

from mars.assign_flow import run_assign
from mars.close_flow import preview_close_jobs, run_close_jobs
from mars.sheets import load_site_sheet, load_close_rows

st.set_page_config(page_title="MARS Streamlit Desk", layout="wide")
st.title("MARS Streamlit Desk")
st.caption("Purana mars-closer-bot alag hai. Yeh naya Streamlit UI hai.")


def _defaults() -> None:
    for key, val in {
        "portal_url": "https://tac.hughessupport.com",
        "user": "",
        "pass": "",
        "log_lines": [],
        "last_results": [],
    }.items():
        if key not in st.session_state:
            st.session_state[key] = val


def log(msg: str) -> None:
    st.session_state.log_lines = (st.session_state.log_lines + [msg])[-80:]


def run_async(coro):
    return asyncio.run(coro)


_defaults()

with st.sidebar:
    st.header("Login")
    st.session_state.portal_url = st.text_input("Portal URL", st.session_state.portal_url)
    st.session_state.user = st.text_input("User id", st.session_state.user)
    st.session_state.pass_ = st.text_input("Password", st.session_state.get("pass_", ""), type="password")
    st.divider()
    mode = st.radio("Mode", ["Close", "Assign to FE"], horizontal=True)

col_a, col_b = st.columns([1.2, 1])

if mode == "Close":
    with col_a:
        st.subheader("Close")
        source = st.radio("List kahan se", ["Manual tickets", "Google Sheet / Excel"], horizontal=True)
        related = st.text_input("Related To", "Third Party")
        classification = st.text_input("Classification", "Fibre Cut")
        comment = st.text_area("Comment", "Link was down due to fiber cut and same was restored.")
        tickets_text = ""
        sheet_url = ""
        upload = None
        if source == "Manual tickets":
            tickets_text = st.text_area("Incident ids (ek line pe ek)", height=120)
        else:
            sheet_url = st.text_input("Google Sheet link (Anyone with the link)")
            upload = st.file_uploader("Ya Excel / CSV upload", type=["xlsx", "xls", "csv"])
            st.info("Sheet me Incident ID + Remark column chahiye. Status Resolved wale close honge.")
        sure = st.checkbox("Main confirm karta hoon — close start karo")
        start = st.button("Close start", type="primary", disabled=not sure)

    if start:
        st.session_state.log_lines = []
        st.session_state.last_results = []
        portal = st.session_state.portal_url.strip()
        user = st.session_state.user.strip()
        password = st.session_state.pass_
        if not portal or not user or not password:
            st.error("Portal, user, password likho.")
        else:
            try:
                if source == "Manual tickets":
                    tickets = [
                        t.strip().upper()
                        for t in tickets_text.replace(",", " ").split()
                        if t.strip()
                    ]
                    jobs = [
                        {
                            "ticket": t,
                            "related": related.strip(),
                            "classification": classification.strip(),
                            "comment": comment.strip(),
                            "site": "",
                        }
                        for t in tickets
                    ]
                else:
                    rows = load_close_rows(sheet_url=sheet_url, upload=upload)
                    jobs = preview_close_jobs(rows)
                    st.write(f"Close list: **{len(jobs)}** ticket")
                if not jobs:
                    st.warning("Koi ticket nahi.")
                else:
                    with st.spinner("Browser chal raha hai… page band mat karo."):
                        result = run_async(
                            run_close_jobs(
                                portal_url=portal,
                                user=user,
                                password=password,
                                jobs=jobs,
                                on_log=log,
                            )
                        )
                    st.session_state.last_results = result.get("results") or []
                    if result.get("ok"):
                        st.success(result.get("summary", "Done"))
                    else:
                        st.error(result.get("summary", "Fail"))
            except Exception as e:
                st.error(str(e))

else:
    with col_a:
        st.subheader("Assign to FE")
        tickets_text = st.text_area("Incident ids (Assign to MNS)", height=120)
        sheet_url = st.text_input("Site sheet (Google Sheet — site code, CKT, TM)")
        upload = st.file_uploader("Ya site Excel / CSV", type=["xlsx", "xls", "csv"], key="assign_up")
        sure = st.checkbox("Main confirm karta hoon — assign start karo")
        start = st.button("Assign start", type="primary", disabled=not sure)

    if start:
        st.session_state.log_lines = []
        st.session_state.last_results = []
        portal = st.session_state.portal_url.strip()
        user = st.session_state.user.strip()
        password = st.session_state.pass_
        tickets = [
            t.strip().upper()
            for t in tickets_text.replace(",", " ").split()
            if t.strip()
        ]
        if not portal or not user or not password:
            st.error("Portal, user, password likho.")
        elif not tickets:
            st.error("Incident id likho.")
        else:
            try:
                site_map = load_site_sheet(sheet_url=sheet_url, upload=upload)
                st.write(f"Sheet sites: **{len(site_map)}**")
                with st.spinner("Browser chal raha hai… page band mat karo."):
                    result = run_async(
                        run_assign(
                            portal_url=portal,
                            user=user,
                            password=password,
                            tickets=tickets,
                            site_map=site_map,
                            on_log=log,
                        )
                    )
                st.session_state.last_results = result.get("results") or []
                if result.get("ok"):
                    st.success(result.get("summary", "Done"))
                else:
                    st.error(result.get("summary", "Fail"))
            except Exception as e:
                st.error(str(e))

with col_b:
    st.subheader("Live log")
    if st.session_state.log_lines:
        st.code("\n".join(st.session_state.log_lines), language="text")
    else:
        st.write("Abhi kuch nahi.")
    if st.session_state.last_results:
        st.subheader("Results")
        st.dataframe(pd.DataFrame(st.session_state.last_results), use_container_width=True)
