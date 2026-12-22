"""Streamlit screens. Each visitor gets a private copy of the invented estate."""

from datetime import timedelta

import pandas as pd
import streamlit as st

from workshopcc import access, provision, spend, store

st.set_page_config(page_title="Workshop seat command center", layout="wide")

if "db" not in st.session_state:
    st.session_state.db = store.connect()
db = st.session_state.db


def reset() -> None:
    st.session_state.clear()


st.title("Workshop seat command center")
st.write(
    "For the team that runs the cloud and data platforms behind demos and workshops: "
    "stand up seats in bulk, close access gaps and keep spend inside budget. "
    f"Invented data, as of {store.AS_OF:%d %B %Y}. Nothing connects to a real account."
)

rows = spend.forecast(db)
gaps = access.findings(db)
total = sum(r["forecast"] for r in rows)
budget = sum(r["budget"] for r in rows)
a, b, c = st.columns(3)
a.metric(f"Month-end forecast (budget ${budget:,.0f})".replace("$", "\\$"), f"${total:,.0f}")
b.metric("Platforms over budget", sum(1 for r in rows if r["over_by"]))
c.metric("Open access gaps", len(gaps))
st.button("Reset sample data", on_click=reset)

seats_tab, access_tab, spend_tab = st.tabs(["Workshop seats", "Access review", "Spend and forecast"])

with seats_tab:
    left, right = st.columns(2)
    code = left.text_input("Workshop code", "LAB_JAN_EMEA").strip().upper()
    region = right.selectbox("Snowflake region", list(provision.REGIONS), index=0)
    eu = right.checkbox("Attendees are in the EU", value=True)
    start = left.date_input("Start date", store.AS_OF + timedelta(days=4), min_value=store.AS_OF)
    days = left.number_input("Days", 1, 30, 1)
    defaults = {"Analyst": 60, "Data engineer": 50, "Admin": 2}
    seats = {
        p: int(col.number_input(f"{p} seats", 0, 500, defaults[p]))
        for col, p in zip(st.columns(3), provision.PERSONAS, strict=True)
    }
    ws = provision.Workshop(code, region, seats, start, int(days), eu)
    if st.button("Check and build scripts", type="primary"):
        st.session_state.plan = ws
    plan = st.session_state.get("plan")
    if plan:
        booked = db.execute("SELECT 1 FROM workshops WHERE name = ?", (plan.code,)).fetchone()
        checks = [] if booked else provision.preflight(db, plan)
        for ok, text in checks:
            (st.success if ok else st.error)(text.replace("$", "\\$"))
        if checks and not all(ok for ok, _ in checks):
            st.warning("Blocked. No script is produced until every check passes.")
        else:
            if booked:
                st.info(f"{plan.code} is booked. Its cost is now in the Snowflake forecast.")
            elif st.button("Book this workshop"):
                provision.book(db, plan)
                st.rerun()
            setup, teardown = provision.setup_sql(plan), provision.teardown_sql(plan)
            st.subheader(f"Setup script for {plan.total} seats")
            st.download_button("Download setup.sql", setup, f"{plan.code}_setup.sql")
            st.code(setup, language="sql", height=260)
            st.subheader("Teardown script")
            st.download_button("Download teardown.sql", teardown, f"{plan.code}_teardown.sql")
            st.code(teardown, language="sql", height=180)

with access_tab:
    if not gaps:
        st.success("No open access gaps.")
    else:
        st.write(f"{len(gaps)} gaps across {len({g['platform'] for g in gaps})} platforms.")
        frame = pd.DataFrame(gaps)[["severity", "finding", "user", "platform"]]
        st.dataframe(frame, hide_index=True, width="stretch")
        kinds = list(dict.fromkeys(g["finding"] for g in gaps))
        chosen = st.selectbox("Fix a group", kinds)
        group = [g for g in gaps if g["finding"] == chosen]
        st.code("\n".join(g["command"] for g in group), language="bash", wrap_lines=True)
        if st.button("Mark these fixed"):
            access.mark_fixed(db, group)
            st.rerun()

with spend_tab:
    st.dataframe(
        pd.DataFrame(rows).rename(columns={"platform": "Platform"}),
        hide_index=True,
        width="stretch",
        column_config={
            k: st.column_config.NumberColumn(label, format="$%d")
            for k, label in [
                ("spent", "Spent"), ("forecast", "Forecast"),
                ("budget", "Budget"), ("over_by", "Over by"),
            ]
        },
    )
    st.subheader("Cost investigation")
    st.write(f"Change in cost per day since {store.SPIKE_FROM:%d %B}, biggest rise first.")
    top = pd.DataFrame(spend.forensics(db)).head(4)
    top.columns = ["Platform", "Resource", "Used for", "USD a day now", "USD a day before"]
    st.dataframe(top, hide_index=True, width="stretch")
    with st.expander("The query"):
        st.code(spend.FORENSICS_SQL.strip(), language="sql")
    st.subheader("Root-cause write-up")
    st.markdown(spend.root_cause(db).replace("$", "\\$"))
    st.code(spend.FIX_SQL, language="sql", wrap_lines=True)
    if spend.is_fixed(db):
        st.success("Fix applied. The forecast above uses the normal daily cost again.")
    elif st.button("Apply the fix"):
        spend.apply_fix(db)
        st.rerun()
