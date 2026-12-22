import streamlit as st
from sqlalchemy import select

from .. import services as sv, auth
from ..db import session_scope, local, today
from ..models import User, Student, StaffProfile, ParentLink, Department, Programme, AcademicSession
from ..permissions import ROLES, ROLE_LABELS, PERMISSIONS, FIXED, permissions_for
from .common import header, query, act, table, pick

def names(model):
    with session_scope() as db:
        return [""] + list(db.scalars(select(model.name).order_by(model.name)))

def accounts(*roles):
    with session_scope() as db:
        q = select(User).order_by(User.full_name)
        if roles:
            q = q.where(User.role.in_(roles))
        return db.scalars(q).all()

def who(u):
    return f"{u.full_name} ({u.username})"

def users_page(me):
    header("User Management", "Create, activate, deactivate and assign accounts")
    with st.expander("Create account"):
        with st.form("new_user", clear_on_submit=True):
            a, b = st.columns(2)
            username = a.text_input("Username *")
            full = b.text_input("Full name *")
            email = a.text_input("Email")
            role = b.selectbox("Role", ROLES, format_func=ROLE_LABELS.get, index=ROLES.index("student"))
            dept = a.selectbox("Department", names(Department), accept_new_options=True)
            pwd = b.text_input("Temporary password *", type="password", help="12+ characters. The user must change it at first sign-in.")
            ok = st.form_submit_button("Create account", type="primary")
        if ok:
            act(sv.create_user, me["id"], username, full, role, pwd, email, dept or "", success="Account created.")
    users = [u for u in accounts() if me["role"] == "super_admin" or u.role not in ("super_admin", "second_admin")]
    table([{"Username": u.username, "Name": u.full_name, "Role": ROLE_LABELS.get(u.role, u.role), "Department": u.department,
            "Active": u.active, "MFA": bool(u.mfa_enabled), "Created": local(u.created_at)} for u in users])
    if not users:
        return
    st.markdown("#### Edit account")
    uid = pick("Account", users, who, "edit_user")
    u = next(x for x in users if x.id == uid)
    with st.form(f"edit_user_{uid}"):
        a, b = st.columns(2)
        full = a.text_input("Full name", u.full_name, key=f"fn{uid}")
        role = b.selectbox("Role", ROLES, ROLES.index(u.role), format_func=ROLE_LABELS.get, key=f"rl{uid}")
        dept = a.text_input("Department", u.department, key=f"dp{uid}")
        email = b.text_input("Email", u.email, key=f"em{uid}")
        active = a.checkbox("Account active", u.active, key=f"ac{uid}")
        mfa = b.checkbox("Reset this user's MFA (lost phone)", key=f"mf{uid}", disabled=not u.mfa_enabled)
        ok = st.form_submit_button("Save changes", type="primary")
    if ok:
        act(sv.update_user, me["id"], uid, full, role, dept, email, active, mfa)
    if st.button("Create password reset code", key=f"reset{uid}"):
        token = act(auth.issue_reset_token, me["id"], uid, rerun=False)
        if token:
            st.warning("Give this one-time code to the user in person. It expires in 30 minutes and is shown only now.")
            st.code(token)

def permissions_page(me):
    header("Permissions", "Delegate to the Second Admin, or remove rights from other roles. Security and approval-step rights are fixed.")
    role = st.selectbox("Role", [r for r in ROLES if r != "super_admin"], format_func=ROLE_LABELS.get)
    have = query(permissions_for, role)
    with st.form(f"perms_{role}"):
        chosen = {p: st.checkbox(f"{desc}  (`{p}`)", p in have, key=f"{role}:{p}", disabled=p in FIXED or (role != "second_admin" and role not in PERMISSIONS[p][1]))
                  for p, (desc, _) in PERMISSIONS.items()}
        ok = st.form_submit_button("Save permissions", type="primary")
    if ok:
        changes = [(p, v) for p, v in chosen.items() if p not in FIXED and v != (p in have)]
        def apply(db, actor):
            for p, v in changes:
                sv.set_permission(db, actor, role, p, v)
        if changes:
            act(apply, me["id"])
    st.caption("Data scope always applies: students see their own records, parents their verified children, teachers their classes, HODs their department.")

def student_form(me, s=None):
    k = s.id if s else "new"
    def val(f, d=""):
        return getattr(s, f) if s else d
    def choices(model, field):
        opts = names(model)
        current = val(field)
        if current not in opts:
            opts.append(current)
        return opts, opts.index(current)
    logins = [None] + [u.id for u in accounts("student")]
    labels = {u.id: who(u) for u in accounts("student")}
    with st.form(f"student_{k}", clear_on_submit=not s):
        a, b = st.columns(2)
        data = {"student_no": a.text_input("Roll number *", val("student_no"), key=f"no{k}"),
                "full_name": b.text_input("Full name *", val("full_name"), key=f"nm{k}")}
        for box, label, field, model in ((a, "Programme", "program", Programme), (b, "Department", "department", Department),
                                         (a, "Academic session", "academic_session", AcademicSession)):
            opts, i = choices(model, field)
            data[field] = box.selectbox(label, opts, i, accept_new_options=True, key=f"{field}{k}") or ""
        data["class_section"] = b.text_input("Class / section", val("class_section"), key=f"cs{k}")
        data["semester"] = a.text_input("Semester", val("semester"), key=f"se{k}")
        data["status"] = b.selectbox("Status", sv.STUDENT_STATUSES, sv.STUDENT_STATUSES.index(val("status", "Active")), key=f"st{k}")
        data["guardian_name"] = a.text_input("Guardian name", val("guardian_name"), key=f"gn{k}")
        data["guardian_phone"] = b.text_input("Guardian phone", val("guardian_phone"), key=f"gp{k}")
        data["admission_date"] = a.date_input("Admission date", val("admission_date", None), key=f"ad{k}")
        data["user_id"] = b.selectbox("Linked student login", logins, logins.index(val("user_id", None)) if val("user_id", None) in logins else 0,
                                      format_func=lambda i: labels.get(i, "Not linked"), key=f"lg{k}")
        data["document_notes"] = st.text_input("Documents on file (description only)", val("document_notes"), key=f"dn{k}")
        ok = st.form_submit_button("Save student", type="primary")
    if ok:
        act(sv.save_student, me["id"], s.id if s else None, **data)

def students_page(me):
    header("Students", "Profiles within your data scope")
    rows = query(sv.list_students, me["id"])
    manage = "students.manage" in me["perms"]
    term = st.text_input("Search by name, roll number, programme or department").lower()
    shown = [s for s in rows if term in f"{s.full_name} {s.student_no} {s.program} {s.department}".lower()]
    out = [{"Roll No": s.student_no, "Name": s.full_name, "Programme": s.program, "Department": s.department,
            "Session": s.academic_session, "Class": s.class_section, "Semester": s.semester, "Status": s.status} for s in shown]
    if me["role"] in ("student", "parent"):
        for row, s in zip(out, shown):
            row.update({"Guardian": s.guardian_name, "Guardian phone": s.guardian_phone})
    table(out, "No student records are linked to you yet." if me["role"] in ("student", "parent") else "No students found.")
    if manage:
        with st.expander("Register new student"):
            student_form(me)
        if shown:
            with st.expander("Edit or archive a student"):
                sid = pick("Student", shown, lambda s: f"{s.student_no} — {s.full_name}", "edit_student")
                student_form(me, next(s for s in shown if s.id == sid))

def parents_page(me):
    header("Parent Links", "A parent sees a student only after identity and relationship are verified")
    parents = accounts("parent")
    students = query(sv.list_students, me["id"])
    if parents and students:
        with st.form("link_parent", clear_on_submit=True):
            pid = pick("Parent account", parents, who)
            sid = pick("Student", students, lambda s: f"{s.student_no} — {s.full_name}")
            rel = st.selectbox("Relationship", ["Father", "Mother", "Guardian", "Brother", "Sister", "Uncle"])
            ev = st.text_input("Evidence checked *", help="Say what was checked. Do not type CNIC numbers.")
            ok = st.form_submit_button("Submit link request", type="primary")
        if ok:
            act(sv.request_parent_link, me["id"], pid, sid, rel, ev)
    else:
        st.info("Create at least one Parent account and one student profile first.")
    def load(db):
        return db.execute(select(ParentLink, User, Student).join(User, ParentLink.parent_user_id == User.id)
                          .join(Student, ParentLink.student_id == Student.id).order_by(ParentLink.id.desc())).all()
    links = query(load)
    table([{"Parent": u.full_name, "Student": f"{s.student_no} — {s.full_name}", "Relationship": l.relationship_type,
            "Evidence": l.evidence, "Status": l.status} for l, u, s in links], "No links yet.")
    if links:
        by = {l.id: f"{u.full_name} → {s.full_name} ({l.status})" for l, u, s in links}
        lid = st.selectbox("Decide link", list(by), format_func=by.get)
        for col, (label, status) in zip(st.columns(3), [("Approve", "approved"), ("Suspend", "suspended"), ("Revoke", "revoked")]):
            if col.button(label, width="stretch"):
                act(sv.decide_parent_link, me["id"], lid, status, success=f"Link {status}.")

def staff_page(me):
    header("Staff Records", "Restricted HR information")
    staff = accounts(*[r for r in ROLES if r not in ("student", "parent")])
    def load(db):
        return {p.user_id: p for p in db.scalars(select(StaffProfile))}
    profiles = query(load)
    table([{"Name": u.full_name, "Role": ROLE_LABELS[u.role], "Department": u.department,
            "Designation": getattr(profiles.get(u.id), "designation", ""), "Status": getattr(profiles.get(u.id), "employment_status", ""),
            "Phone": getattr(profiles.get(u.id), "phone", "")} for u in staff])
    uid = pick("Edit staff member", staff, who, "staff_pick")
    p = profiles.get(uid) or StaffProfile(designation="", employment_status="Active", phone="", address="", responsibilities="", hr_notes="")
    with st.form(f"staff_{uid}"):
        a, b = st.columns(2)
        data = {"designation": a.text_input("Designation", p.designation, key=f"de{uid}"),
                "employment_status": b.selectbox("Employment status", ["Active", "On Leave", "Retired", "Left"],
                                                 ["Active", "On Leave", "Retired", "Left"].index(p.employment_status or "Active"), key=f"es{uid}"),
                "phone": a.text_input("Phone", p.phone, key=f"ph{uid}"), "address": b.text_input("Address", p.address, key=f"adr{uid}"),
                "joining_date": a.date_input("Joining date", p.joining_date, key=f"jd{uid}"),
                "responsibilities": st.text_area("Responsibilities", p.responsibilities, key=f"rs{uid}"),
                "hr_notes": st.text_area("Confidential HR notes", p.hr_notes, key=f"hr{uid}")}
        ok = st.form_submit_button("Save staff record", type="primary")
    if ok:
        act(sv.save_staff, me["id"], uid, **data)

def structure_page(me):
    header("Academic Structure", "Departments, programmes and academic sessions")
    for title, model in (("Departments", Department), ("Programmes", Programme), ("Academic sessions", AcademicSession)):
        st.markdown(f"#### {title}")
        st.write(", ".join(names(model)[1:]) or "None yet.")
        with st.form(f"add_{model.__tablename__}", clear_on_submit=True):
            name = st.text_input("Name", key=f"n_{model.__tablename__}")
            extra = {"department": st.selectbox("Department", names(Department))} if model is Programme else {}
            ok = st.form_submit_button("Add")
        if ok:
            act(sv.add_structure, me["id"], model, name, **extra)

def account_page(me):
    header("My Account", "Password, two-step verification and staff details")
    if "staff.self" in me["perms"]:
        def load(db):
            return db.scalar(select(StaffProfile).where(StaffProfile.user_id == me["id"]))
        p = query(load)
        st.markdown("#### My staff details")
        st.write(f"**Designation:** {getattr(p, 'designation', '') or 'Not set'}  ·  **Status:** {getattr(p, 'employment_status', '') or 'Not set'}")
        st.write(f"**Responsibilities:** {getattr(p, 'responsibilities', '') or 'Not set'}")
        with st.form("my_contact"):
            phone = st.text_input("My phone", getattr(p, "phone", ""))
            addr = st.text_input("My address", getattr(p, "address", ""))
            ok = st.form_submit_button("Update contact details")
        if ok:
            act(sv.update_own_contact, me["id"], phone, addr)
    st.markdown("#### Change password")
    change_password_form(me)
    if me["role"] in ("super_admin", "second_admin"):
        st.markdown("#### Two-step verification (recommended for administrators)")
        if me["mfa"]:
            st.success("Two-step verification is on.")
        elif st.button("Set up authenticator app") or st.session_state.get("mfa_setup"):
            st.session_state.mfa_setup = True
            got = act(auth.start_mfa, me["id"], rerun=False)
            if got:
                st.write("In Google or Microsoft Authenticator choose **Enter a setup key** (time based):")
                st.code(got[0])
                with st.form("mfa_confirm"):
                    code = st.text_input("6-digit code", max_chars=6)
                    ok = st.form_submit_button("Turn on", type="primary")
                if ok:
                    act(auth.confirm_mfa, me["id"], code, success="Two-step verification is on.")

def change_password_form(me):
    with st.form("change_pw", clear_on_submit=True):
        cur = st.text_input("Current password", type="password")
        new = st.text_input("New password (12+ characters)", type="password")
        rep = st.text_input("Repeat new password", type="password")
        ok = st.form_submit_button("Change password", type="primary")
    if ok:
        if new != rep:
            st.error("The new passwords do not match.")
        else:
            version = act(auth.change_password, me["id"], cur, new, rerun=False)
            if version:
                st.session_state.session_version = version
                st.session_state.flash = "Password changed."
                st.rerun()
