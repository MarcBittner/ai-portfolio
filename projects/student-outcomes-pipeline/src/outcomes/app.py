import streamlit as st

from outcomes import access, pipeline, sources

st.set_page_config(page_title="Student data pipeline", layout="wide")

TITLES = {
    "mart_completion": "Course completion",
    "mart_attendance": "Attendance and completion",
    "mart_college": "College enrollment after the program",
    "mart_employment": "Employment records",
}


@st.cache_resource
def manifest() -> dict:
    return pipeline.read_manifest()


def run_pipeline(incident: str) -> None:
    result = pipeline.run(incident, manifest())
    st.session_state.run = result
    st.session_state.published = pipeline.publish(result, st.session_state.get("published", {}))


if "run" not in st.session_state:
    run_pipeline("none")
    run_pipeline("attendance")
    st.session_state.log = []

st.html("<style>.block-container{padding-top:2.5rem}</style>")
st.header("Can this morning's student numbers be trusted?")
st.caption("Student records from four sources, modeled with dbt, checked before anyone sees them. All data is invented.")

health_tab, outcomes_tab, access_tab = st.tabs(["Pipeline health", "Student outcomes", "Data access"])

with health_tab:
    incident = st.selectbox("Incident to try", list(sources.INCIDENTS), format_func=sources.INCIDENTS.get)
    if st.button("Run pipeline", type="primary"):
        run_pipeline(incident)
    run = st.session_state.run
    if run.held:
        st.error("Held at the last good numbers: " + ", ".join(TITLES[m] for m in run.held) + ".")
    else:
        st.success("All four dashboards published.")
    st.subheader("Sources")
    st.dataframe(run.health, hide_index=True, width="stretch")
    st.subheader("dbt tests")
    st.caption("A model that fails to build is listed here too.")
    failed = run.checks[run.checks.result != "passed"]
    st.write(f"{len(run.checks) - len(failed)} passed, {len(failed)} failed or skipped.")
    st.dataframe(run.checks.sort_values("result", key=lambda s: s == "passed"), hide_index=True, width="stretch")

with outcomes_tab:
    run = st.session_state.run
    for mart, title in TITLES.items():
        st.subheader(title)
        if mart in run.held:
            st.warning("Not updated: an input failed its checks. These are the last good numbers.")
        frame = st.session_state.published[mart]
        if mart == "mart_completion":
            by_course = frame.groupby("course", as_index=False)[["students", "completed"]].sum()
            by_course["completion_pct"] = (100 * by_course.completed / by_course.students).round(1)
            st.bar_chart(by_course, x="course", y="completion_pct", horizontal=True)
            frame = by_course
        st.dataframe(frame, hide_index=True, width="stretch")
    st.subheader("Matching the college enrollment file")
    if "mart_college" in run.held:
        st.write("Matching is paused until the file is fixed.")
    else:
        match = run.con.execute(
            "select match_status, count(*) as records from int_clearinghouse_match group by 1 order by 2 desc").df()
        st.dataframe(match, hide_index=True, width="stretch")
        st.caption("A record with two possible students is never guessed; a person decides.")

with access_tab:
    st.write("Staff and AI tools ask through fixed request types. The role decides what comes back.")
    role = st.selectbox("Role", access.ROLES)
    kind = st.radio("Request", ["Totals by group", "List of students"], horizontal=True)
    if kind == "Totals by group":
        by = st.multiselect("Group by", list(access.GROUPS), default=["university", "course"])
    else:
        course = st.selectbox("Course", sources.COURSES)
    if st.button("Send request", type="primary"):
        con = st.session_state.run.con
        if "mart_completion" in st.session_state.run.held:
            answer = access.Answer(False, "Refused: today's student records failed their checks.")
        elif kind == "Totals by group":
            answer = access.counts(con, role, by)
        else:
            answer = access.student_list(con, role, course)
        st.session_state.answer = answer
        st.session_state.log.insert(0, {"role": role, "request": kind, "decision": "allowed" if answer.allowed else "refused"})
    answer = st.session_state.get("answer")
    if answer:
        (st.success if answer.allowed else st.error)(answer.note)
        if answer.rows is not None:
            st.dataframe(answer.rows, hide_index=True, width="stretch")
            st.code(answer.sql, language="sql", wrap_lines=True)
    if st.session_state.log:
        st.subheader("Request log")
        st.dataframe(st.session_state.log, hide_index=True, width="stretch")
