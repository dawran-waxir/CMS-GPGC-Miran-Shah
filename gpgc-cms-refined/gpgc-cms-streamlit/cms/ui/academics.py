import pandas as pd
import streamlit as st
from sqlalchemy import select

from .. import services as sv
from ..db import session_scope, local, today
from ..models import User, Course, Exam, ExamComponent, ResultEvent, Department, Programme
from ..permissions import course_ids, ROLE_LABELS
from .common import header, query, act, table, pick
from .people import names, accounts, who

def my_courses(me, include_archived=False):
    with session_scope() as db:
        user = db.get(User, me["id"])
        q = select(Course).where(Course.id.in_(course_ids(db, user))).order_by(Course.code)
        if not include_archived:
            q = q.where(Course.archived == False)  # noqa: E712
        return db.scalars(q).all()

def clabel(c):
    return f"{c.code} — {c.title}"

def course_form(me, c=None):
    k = c.id if c else "new"
    teachers = {u.id: who(u) for u in accounts("teacher") if u.active}
    ids = [None] + list(teachers)
    with st.form(f"course_{k}", clear_on_submit=not c):
        a, b = st.columns(2)
        data = {"code": a.text_input("Course code *", c.code if c else "", key=f"cc{k}"),
                "title": b.text_input("Course title *", c.title if c else "", key=f"ct{k}")}
        for box, label, field, model in ((a, "Department", "department", Department), (b, "Programme", "program", Programme)):
            opts = names(model)
            cur = getattr(c, field) if c else (me["department"] if field == "department" and me["role"] == "hod" else "")
            if cur not in opts:
                opts.append(cur)
            data[field] = box.selectbox(label, opts, opts.index(cur), accept_new_options=True, key=f"{field}c{k}") or ""
        data["term"] = a.text_input("Semester / term", c.term if c else "", key=f"tm{k}")
        data["credits"] = b.number_input("Credit hours", 0, 12, c.credits if c else 3, key=f"cr{k}")
        data["contact_hours"] = a.number_input("Contact hours", 0, 20, c.contact_hours if c else 3, key=f"ch{k}")
        data["teacher_user_id"] = b.selectbox("Instructor", ids, ids.index(c.teacher_user_id) if c and c.teacher_user_id in ids else 0,
                                              format_func=lambda i: teachers.get(i, "Unassigned"), key=f"tc{k}")
        data["archived"] = st.checkbox("Archived", c.archived if c else False, key=f"ar{k}")
        ok = st.form_submit_button("Save course", type="primary")
    if ok:
        act(sv.save_course, me["id"], c.id if c else None, **data)

def courses_page(me):
    header("Courses", "Course offerings, teacher assignment and enrolment")
    courses = my_courses(me, include_archived="courses.manage" in me["perms"])
    teachers = {u.id: u.full_name for u in accounts("teacher")}
    table([{"Code": c.code, "Title": c.title, "Department": c.department, "Programme": c.program, "Term": c.term,
            "Credits": c.credits, "Instructor": teachers.get(c.teacher_user_id, "Unassigned"), "Archived": bool(c.archived)} for c in courses],
          "No courses assigned to you yet.")
    if "courses.manage" not in me["perms"]:
        return
    with st.expander("Create course"):
        course_form(me)
    if not courses:
        return
    with st.expander("Edit course"):
        cid = pick("Course", courses, clabel, "edit_course")
        course_form(me, next(c for c in courses if c.id == cid))
    with st.expander("Enrol students", expanded=False):
        cid = pick("Course", courses, clabel, "enrol_course")
        def load(db):
            current = [s.id for s in sv.enrolled(db, cid)]
            q = select(sv.Student).order_by(sv.Student.full_name)
            if me["role"] == "hod":
                q = q.where(sv.Student.department == me["department"])
            return current, db.scalars(q).all()
        current, students = query(load)
        labels = {s.id: f"{s.student_no} — {s.full_name}" for s in students}
        with st.form(f"enrol_{cid}"):
            chosen = st.multiselect("Enrolled students", list(labels), [i for i in current if i in labels], format_func=labels.get)
            ok = st.form_submit_button("Save enrolment", type="primary")
        if ok:
            act(sv.set_enrollment, me["id"], cid, chosen)

def attendance_page(me):
    header("Attendance", "Class registers, summaries and corrections")
    tabs = ["Records", "Summary"]
    record = "attendance.record" in me["perms"]
    approve = "attendance.approve" in me["perms"]
    if record: tabs.insert(0, "Take attendance")
    if me["role"] != "parent": tabs.append("Request correction")
    if approve: tabs.append("Decide corrections")
    t = dict(zip(tabs, st.tabs(tabs)))
    if record:
        with t["Take attendance"]:
            courses = my_courses(me)
            if not courses:
                st.info("No course is assigned to you.")
            else:
                cid = pick("Course", courses, clabel, "att_course")
                day = st.date_input("Class date", today(), max_value=today())
                students = [s for s in query(sv.enrolled, cid) if s.status == "Active"]
                if not students:
                    st.info("No active students are enrolled in this course.")
                else:
                    frame = pd.DataFrame([{"Roll No": s.student_no, "Name": s.full_name, "Status": "Present"} for s in students])
                    with st.form(f"register_{cid}_{day}"):
                        edited = st.data_editor(frame, hide_index=True, width="stretch", disabled=["Roll No", "Name"],
                                                column_config={"Status": st.column_config.SelectboxColumn(options=sv.ATT_STATUSES, required=True)})
                        ok = st.form_submit_button("Save register", type="primary")
                    if ok:
                        act(sv.record_attendance, me["id"], cid, day, {s.id: edited.iloc[i]["Status"] for i, s in enumerate(students)},
                            success="Register saved.")
    with t["Records"]:
        a, b = st.columns(2)
        start = a.date_input("From", None, key="att_from"); end = b.date_input("To", None, key="att_to")
        rows = query(sv.list_attendance, me["id"], start, end)
        table([{"Date": a_.attendance_date, "Roll No": s.student_no, "Student": s.full_name, "Course": c.code, "Status": a_.status}
               for a_, s, c in rows[:1000]], "No attendance recorded yet.")
    with t["Summary"]:
        st.caption("Late counts as attended; excused classes are left out. The alert threshold is set under System.")
        table(query(sv.attendance_summary, me["id"]), "Nothing to summarise yet.")
    if "Request correction" in t:
        with t["Request correction"]:
            rows = query(sv.list_attendance, me["id"])[:200]
            if not rows:
                st.info("No entries to correct.")
            else:
                by = {a_.id: f"{a_.attendance_date} · {s.full_name} · {c.code} · {a_.status}" for a_, s, c in rows}
                with st.form("correction", clear_on_submit=True):
                    aid = st.selectbox("Entry", list(by), format_func=by.get)
                    new = st.selectbox("Correct status", sv.ATT_STATUSES)
                    reason = st.text_input("Reason *")
                    ok = st.form_submit_button("Send request", type="primary")
                if ok:
                    act(sv.request_correction, me["id"], aid, new, reason, success="Request sent.")
    if approve:
        with t["Decide corrections"]:
            pending = query(sv.pending_corrections, me["id"])
            if not pending:
                st.info("No requests waiting.")
            for corr, att, stu, course in pending:
                st.write(f"**{stu.full_name}** · {course.code} · {att.attendance_date}: {att.status} → {corr.new_status}")
                st.caption(f"Reason: {corr.reason}")
                a, b = st.columns(2)
                if a.button("Approve", key=f"ok{corr.id}", type="primary"):
                    act(sv.decide_correction, me["id"], corr.id, True)
                if b.button("Reject", key=f"no{corr.id}"):
                    act(sv.decide_correction, me["id"], corr.id, False)

def history(exam_id):
    def load(db):
        return db.execute(select(ResultEvent, User.full_name).join(User, ResultEvent.actor_id == User.id)
                          .where(ResultEvent.exam_id == exam_id).order_by(ResultEvent.id)).all()
    table([{"Time (PKT)": local(e.created_at), "Who": n, "Action": e.action, "Note": e.note[:300]} for e, n in query(load)])

def results_page(me):
    header("Examinations & Results", "Teacher → HOD review → approval → publication")
    if "results.enter" in me["perms"]:
        with st.expander("Create examination"):
            courses = my_courses(me)
            if not courses:
                st.info("No course is assigned to you.")
            else:
                with st.form("new_exam", clear_on_submit=True):
                    cid = pick("Course", courses, clabel, "exam_course")
                    title = st.text_input("Exam title *", placeholder="Final Term 2027")
                    day = st.date_input("Exam date", today())
                    st.caption("Assessment components")
                    comps = st.data_editor(pd.DataFrame([{"Component": "Midterm", "Max marks": 30.0}, {"Component": "Final", "Max marks": 70.0}]),
                                           num_rows="dynamic", hide_index=True, width="stretch")
                    ok = st.form_submit_button("Create exam", type="primary")
                if ok:
                    pairs = [(r["Component"], r["Max marks"]) for _, r in comps.dropna().iterrows()]
                    act(sv.create_exam, me["id"], cid, title, day, pairs)
    exams = query(sv.list_exams, me["id"])
    if not exams:
        st.info("No results to show yet.")
        return
    by = {e.id: f"{c.code} · {e.title} · {e.status}" for e, c in exams}
    eid = st.selectbox("Examination", list(by), format_func=by.get)
    exam, course = next((e, c) for e, c in exams if e.id == eid)
    if "results.enter" in me["perms"] and exam.status == "draft":
        def load(db):
            return sv.enrolled(db, exam.course_id), sv.components(db, eid), sv.marks_map(db, eid)
        students, comps, have = query(load)
        if not students:
            st.info("Enrol students in this course first.")
        else:
            frame = pd.DataFrame([{"Roll No": s.student_no, "Name": s.full_name,
                                   **{f"{c.name} (/{c.max_marks:g})": have.get((s.id, c.id)) for c in comps}} for s in students])
            for c in comps:
                col = f"{c.name} (/{c.max_marks:g})"
                frame[col] = frame[col].astype(float)
            with st.form(f"marks_{eid}"):
                edited = st.data_editor(frame, hide_index=True, width="stretch", disabled=["Roll No", "Name"])
                ok = st.form_submit_button("Save marks", type="primary")
            if ok:
                entries = {(s.id, c.id): edited.iloc[i][f"{c.name} (/{c.max_marks:g})"] for i, s in enumerate(students) for c in comps}
                act(sv.save_marks, me["id"], eid, entries, success="Marks saved.")
            if st.button("Submit to HOD"):
                act(sv.submit_exam, me["id"], eid, success="Submitted for review.")
    else:
        rows = query(sv.result_rows, me["id"], eid)
        table(rows, "No marks to show.")
        if exam.status == "published" and rows:
            html = sv.printable(f"Result Statement — {course.code} {course.title} — {exam.title}", rows=rows)
            st.download_button("Download printable statement", html, f"result_{eid}.html", "text/html")
    stage = {"submitted": "results.recommend", "recommended": "results.approve"}.get(exam.status)
    if stage and stage in me["perms"]:
        with st.form(f"review_{eid}"):
            note = st.text_input("Note (required when returning)")
            a, b = st.columns(2)
            yes = a.form_submit_button("Recommend approval" if exam.status == "submitted" else "Approve and publish", type="primary")
            no = b.form_submit_button("Return to teacher")
        if yes or no:
            act(sv.review_exam, me["id"], eid, bool(yes), note)
    if exam.status == "published" and "results.approve" in me["perms"]:
        with st.form(f"reopen_{eid}"):
            reason = st.text_input("Reason for correcting a published result")
            ok = st.form_submit_button("Reopen for correction")
        if ok:
            act(sv.reopen_exam, me["id"], eid, reason)
    if me["role"] not in ("student", "parent"):
        with st.expander("Approval history"):
            history(eid)
