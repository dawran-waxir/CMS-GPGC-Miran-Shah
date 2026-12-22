import streamlit as st
from sqlalchemy import select

from .. import services as sv, assistant, backup
from ..db import session_scope, local, today, get_setting
from ..models import (User, Book, BookCopy, HostelRoom, Announcement, FeeCategory, KnowledgeDocument, Student,
                      Department)
from ..permissions import ROLES, ROLE_LABELS, permissions_for
from .common import header, query, act, table, pick
from .people import names, accounts, who

def slabel(s):
    return f"{s.student_no} — {s.full_name}"

def fees_page(me):
    header("Fee Records", "Manual payments, receipts and balances. No online payment.")
    rows = query(sv.list_fees, me["id"])
    pays = query(sv.list_payments, me["id"])
    a, b, c = st.columns(3)
    a.metric("Charged (PKR)", f"{sum(f.amount for f, _ in rows):,.0f}")
    b.metric("Received (PKR)", f"{sum(f.paid_amount for f, _ in rows):,.0f}")
    c.metric("Outstanding (PKR)", f"{sum(sv.fee_balance(f) for f, _ in rows):,.0f}")
    table([{"Fee #": f.id, "Roll No": s.student_no, "Student": s.full_name, "Category": f.category, "Description": f.description,
            "Amount": f.amount, "Concession": f.concession or 0, "Paid": f.paid_amount, "Balance": sv.fee_balance(f),
            "Due": f.due_date, "Status": f.status} for f, s in rows], "No fee records.")
    if "fees.manage" in me["perms"]:
        with st.expander("Issue fee"):
            students = query(sv.list_students, me["id"]) if "students.view" in me["perms"] else []
            def cats(db):
                return list(db.scalars(select(FeeCategory.name).order_by(FeeCategory.name)))
            with st.form("issue_fee", clear_on_submit=True):
                sid = pick("Student", students, slabel, "fee_student")
                cat = st.selectbox("Category", query(cats) or ["Tuition"], accept_new_options=True)
                desc = st.text_input("Description", "Semester tuition fee")
                amt = st.number_input("Amount (PKR)", 0.0, step=500.0)
                due = st.date_input("Due date", today())
                ok = st.form_submit_button("Issue fee", type="primary")
            if ok and sid:
                def issue(db, actor):
                    if cat and not db.scalar(select(FeeCategory).where(FeeCategory.name == cat)):
                        db.add(FeeCategory(name=cat))
                    sv.issue_fee(db, actor, sid, desc, amt, due, cat or "")
                act(issue, me["id"])
        unpaid = [(f, s) for f, s in rows if sv.fee_balance(f) > 0]
        if unpaid:
            with st.expander("Record payment"):
                by = {f.id: f"#{f.id} {s.full_name} — {f.description} (balance {sv.fee_balance(f):,.2f})" for f, s in unpaid}
                with st.form("pay", clear_on_submit=True):
                    fid = st.selectbox("Fee", list(by), format_func=by.get)
                    amt = st.number_input("Amount received (PKR)", 0.0, step=500.0)
                    method = st.selectbox("Method", ["Cash", "Bank deposit slip", "Cheque"])
                    day = st.date_input("Payment date", today(), max_value=today())
                    ok = st.form_submit_button("Record and issue receipt", type="primary")
                if ok:
                    act(sv.record_payment, me["id"], fid, amt, method, day, success="Payment recorded. Download the receipt below.")
    if "fees.adjust" in me["perms"] and rows:
        with st.expander("Concession or void receipt (Super Admin)"):
            by = {f.id: f"#{f.id} {s.full_name} — {f.description}" for f, s in rows}
            with st.form("concession", clear_on_submit=True):
                fid = st.selectbox("Fee", list(by), format_func=by.get)
                amt = st.number_input("Concession (PKR)", 0.0)
                why = st.text_input("Reason", key="conc_reason")
                ok = st.form_submit_button("Grant concession")
            if ok:
                act(sv.grant_concession, me["id"], fid, amt, why)
            live = {p.id: f"{p.receipt_no} — PKR {p.amount:,.2f}" for p in pays if not p.voided}
            if live:
                with st.form("void", clear_on_submit=True):
                    pid = st.selectbox("Receipt", list(live), format_func=live.get)
                    why = st.text_input("Reason", key="void_reason")
                    ok = st.form_submit_button("Void receipt")
                if ok:
                    act(sv.void_payment, me["id"], pid, why)
    if pays:
        st.markdown("#### Receipts")
        table([{"Receipt": p.receipt_no, "Fee #": p.fee_id, "Amount": p.amount, "Method": p.method, "Date": p.paid_on,
                "Void": bool(p.voided)} for p in pays])
        by = {p.id: p.receipt_no for p in pays}
        pid = st.selectbox("Receipt to print", list(by), format_func=by.get)
        st.download_button("Download receipt", query(sv.receipt_html, me["id"], pid), f"{by[pid]}.html", "text/html")

def library_page(me):
    header("Library", "Catalogue, copies, loans and fines")
    manage = "library.manage" in me["perms"]
    def load(db):
        return db.scalars(select(Book).order_by(Book.title)).all()
    books = query(load)
    term = st.text_input("Search title, author or category").lower()
    table([{"Accession": b.accession_no, "Title": b.title, "Author": b.author, "Category": b.category, "Copies": b.total_copies,
            "Available": b.available_copies} for b in books if term in f"{b.title} {b.author} {b.category}".lower()], "No books found.")
    st.markdown("#### Loans" if manage else "#### My loans")
    loans = query(sv.list_loans, me["id"])
    def fine(l):
        return l.fine if l.returned_on else query(sv.fine_for, l, today())
    table([{"Copy": c.copy_no, "Title": b.title, "Borrower": u.full_name, "Issued": l.issued_on, "Due": l.due_on,
            "Returned": l.returned_on, "Fine (PKR)": fine(l), "Fine paid": bool(l.fine_paid)} for l, c, b, u in loans], "No loans.")
    if not manage:
        return
    with st.expander("Add book"):
        with st.form("add_book", clear_on_submit=True):
            a, b = st.columns(2)
            acc = a.text_input("Accession number *"); title = b.text_input("Title *")
            author = a.text_input("Author"); cat = b.text_input("Category")
            n = a.number_input("Copies", 1, 500, 1)
            ok = st.form_submit_button("Add book", type="primary")
        if ok:
            act(sv.add_book, me["id"], acc, title, author, cat, n)
    def copies_load(db):
        return db.execute(select(BookCopy, Book.title).join(Book).order_by(BookCopy.copy_no)).all()
    copies = query(copies_load)
    free = {c.id: f"{c.copy_no} — {t}" for c, t in copies if c.status == "available"}
    borrowers = [u for u in accounts() if u.active and u.role != "parent"]
    with st.expander("Issue a book"):
        if not free:
            st.info("No available copies.")
        else:
            with st.form("issue", clear_on_submit=True):
                cid = st.selectbox("Copy", list(free), format_func=free.get)
                uid = pick("Borrower", borrowers, who, "borrower")
                ok = st.form_submit_button("Issue", type="primary")
            if ok:
                act(sv.issue_book, me["id"], cid, uid, success="Book issued.")
    open_ = {l.id: f"{c.copy_no} — {u.full_name} (due {l.due_on})" for l, c, b, u in loans if not l.returned_on}
    due = {l.id: f"{u.full_name} — PKR {l.fine:,.0f}" for l, c, b, u in loans if l.fine > 0 and not l.fine_paid}
    with st.expander("Return a book or receive a fine"):
        if open_:
            lid = st.selectbox("Open loan", list(open_), format_func=open_.get)
            if st.button("Record return", type="primary"):
                act(sv.return_book, me["id"], lid, success="Book returned.")
        if due:
            fid = st.selectbox("Unpaid fine", list(due), format_func=due.get)
            if st.button("Mark fine paid"):
                act(sv.pay_fine, me["id"], fid)
        if not open_ and not due:
            st.info("Nothing outstanding.")
    other = {c.id: f"{c.copy_no} — {t} ({c.status})" for c, t in copies if c.status != "issued"}
    if other:
        with st.expander("Mark a copy lost or withdrawn"):
            with st.form("copy_status"):
                cid = st.selectbox("Copy", list(other), format_func=other.get, key="status_copy")
                new = st.selectbox("New status", ["available", "lost", "withdrawn"])
                ok = st.form_submit_button("Update copy")
            if ok:
                act(sv.set_copy_status, me["id"], cid, new)

def hostel_page(me):
    header("Hostel", "Rooms, allocation, transfer and vacancies")
    manage = "hostel.manage" in me["perms"]
    allocs = query(sv.list_allocations, me["id"], current_only=not manage)
    current = [(a, s, r) for a, s, r in allocs if not a.check_out]
    if not manage:
        table([{"Student": s.full_name, "Hostel": r.hostel_name, "Room": r.room_no, "Bed": a.bed_no, "Since": a.check_in} for a, s, r in current],
              "No hostel allocation.")
        return
    def load(db):
        return (db.scalars(select(HostelRoom).order_by(HostelRoom.hostel_name, HostelRoom.room_no)).all(),
                db.scalars(select(Student).where(Student.status == "Active").order_by(Student.full_name)).all())
    rooms, students = query(load)
    a_, b_, c_ = st.columns(3)
    a_.metric("Beds", sum(r.capacity for r in rooms)); b_.metric("Occupied", sum(r.occupied for r in rooms))
    c_.metric("Vacant", sum(r.capacity - r.occupied for r in rooms))
    table([{"Hostel": r.hostel_name, "Room": r.room_no, "Capacity": r.capacity, "Occupied": r.occupied,
            "Vacant": r.capacity - r.occupied, "Status": r.status} for r in rooms], "No rooms yet.")
    def rlabel(r):
        return f"{r.hostel_name} / {r.room_no} ({r.capacity - r.occupied} free)"
    with st.expander("Add or edit room"):
        options = [None] + [r.id for r in rooms]
        labels = {r.id: rlabel(r) for r in rooms}
        rid = st.selectbox("Room", options, format_func=lambda i: labels.get(i, "New room"))
        room = next((r for r in rooms if r.id == rid), None)
        with st.form(f"room_{rid}"):
            hostel = st.text_input("Hostel name *", room.hostel_name if room else "", key=f"hn{rid}")
            no = st.text_input("Room number *", room.room_no if room else "", key=f"rn{rid}")
            cap = st.number_input("Capacity", 1, 50, room.capacity if room else 2, key=f"cp{rid}")
            ok = st.form_submit_button("Save room", type="primary")
        if ok:
            act(sv.save_room, me["id"], hostel, no, cap, rid)
    housed = {s.id for _, s, _ in current}
    free = [r for r in rooms if r.occupied < r.capacity]
    waiting = [s for s in students if s.id not in housed]
    with st.expander("Allocate a student"):
        if free and waiting:
            with st.form("allocate"):
                sid = pick("Student", waiting, slabel, "alloc_student")
                rid = pick("Room", free, rlabel, "alloc_room")
                ok = st.form_submit_button("Allocate", type="primary")
            if ok:
                act(sv.allocate, me["id"], sid, rid)
        else:
            st.info("Need a free room and an unallocated active student.")
    with st.expander("Transfer or check out"):
        if current:
            by = {a.id: f"{s.full_name} — {r.hostel_name}/{r.room_no} bed {a.bed_no}" for a, s, r in current}
            aid = st.selectbox("Resident", list(by), format_func=by.get)
            if free:
                rid = pick("Move to", free, rlabel, "move_room")
                if st.button("Transfer", type="primary"):
                    act(sv.transfer, me["id"], aid, rid)
            if st.button("Check out"):
                act(sv.check_out, me["id"], aid)
        else:
            st.info("No residents.")
    st.markdown("#### Allocation history")
    table([{"Student": s.full_name, "Room": f"{r.hostel_name}/{r.room_no}", "Bed": a.bed_no, "In": a.check_in,
            "Out": a.check_out, "Reason": a.end_reason} for a, s, r in allocs], "No history yet.")

def notice_form(me, row=None):
    k = row.id if row else "new"
    audiences = ["Everyone"] + ROLES
    with st.form(f"notice_{k}", clear_on_submit=not row):
        title = st.text_input("Title *", row.title if row else "", key=f"nt{k}")
        body = st.text_area("Details *", row.body if row else "", key=f"nb{k}")
        a, b = st.columns(2)
        aud = a.selectbox("Audience", audiences, audiences.index(row.audience) if row and row.audience in audiences else 0,
                          format_func=lambda r: ROLE_LABELS.get(r, r), key=f"na{k}")
        if me["role"] == "hod":
            dept = me["department"]; b.text_input("Department", dept, disabled=True, key=f"nd{k}")
        else:
            opts = names(Department)
            if row and row.department not in opts:
                opts.append(row.department)
            dept = b.selectbox("Department (blank = all)", opts, opts.index(row.department) if row else 0, key=f"nd{k}")
        cats = ["General", "Academic", "Examination", "Fee", "Library", "Hostel"]
        cat = a.selectbox("Category", cats, cats.index(row.category) if row and row.category in cats else 0, key=f"nc{k}")
        day = b.date_input("Show from (optional)", row.publish_on if row else None, key=f"np{k}")
        pub = st.checkbox("Published", row.published if row else True, key=f"nu{k}")
        ok = st.form_submit_button("Save notice", type="primary")
    if ok:
        act(sv.save_announcement, me["id"], title, body, aud, dept, cat, day, pub, row.id if row else None)

def notices(me):
    rows = query(sv.visible_announcements, me["id"])
    read = query(sv.read_ids, me["id"])
    if not rows:
        st.info("No notices yet.")
    for r in rows[:30]:
        with st.expander(f"{'' if r.id in read else '🔵 '}{r.title} · {r.category} · {local(r.created_at)}"):
            st.text(r.body)
            if r.id not in read and st.button("Mark as read", key=f"read{r.id}"):
                act(sv.mark_read, me["id"], r.id, success="Marked as read.")

def announcements_page(me):
    header("Announcements", "Targeted by role and department")
    notices(me)
    if "announce.manage" not in me["perms"]:
        return
    st.markdown("#### Manage notices")
    with st.expander("New notice"):
        notice_form(me)
    def load(db):
        q = select(Announcement).order_by(Announcement.id.desc()).limit(200)
        if me["role"] == "hod":
            q = q.where(Announcement.department == me["department"], Announcement.department != "")
        return db.scalars(q).all()
    rows = query(load)
    if rows:
        with st.expander("Edit or delete"):
            by = {r.id: f"{r.title} ({'published' if r.published else 'draft'})" for r in rows}
            nid = st.selectbox("Notice", list(by), format_func=by.get)
            notice_form(me, next(r for r in rows if r.id == nid))
            if st.button("Delete this notice"):
                act(sv.delete_announcement, me["id"], nid, success="Notice deleted.")

def reports_page(me):
    header("Reports", "Filtered, scoped and exportable")
    allowed = [n for n, p in sv.REPORTS.items() if p in me["perms"]]
    name = st.selectbox("Report", allowed)
    a, b = st.columns(2)
    start = a.date_input("From", None); end = b.date_input("To", None)
    rows = query(sv.build_report, me["id"], name, start, end)
    table(rows, "No data for this report.")
    if rows:
        if name == "Attendance summary":
            st.bar_chart({f"{r['Roll No']} {r['Course']}": r["Attendance %"] or 0 for r in rows[:40]})
        x, y = st.columns(2)
        slug = name.lower().replace(" ", "_")
        def logged():
            with session_scope() as db:
                sv.log_export(db, me["id"], name)
        x.download_button("Download CSV", sv.to_csv(rows), f"{slug}.csv", "text/csv", on_click=logged)
        y.download_button("Download printable", sv.printable(name, rows=rows), f"{slug}.html", "text/html", on_click=logged)

def assistant_page(me):
    header("Information Assistant", "Answers only from college-approved documents")
    st.caption("It cannot see student or staff records. Do not type CNIC numbers, phone numbers or passwords.")
    with st.form("ask"):
        q = st.text_area("Your question", max_chars=1000)
        ok = st.form_submit_button("Ask", type="primary")
    if ok:
        got = act(assistant.ask, me["id"], q, rerun=False)
        if got:
            st.markdown(got[0])
            if got[1]:
                st.caption("Sources: " + "; ".join(got[1]))
    if "ai.manage" not in me["perms"]:
        return
    st.markdown("#### Approved documents")
    with st.expander("Add document"):
        with st.form("doc", clear_on_submit=True):
            title = st.text_input("Document title *")
            up = st.file_uploader("Text or Markdown file", type=["txt", "md"])
            text = st.text_area("…or paste the text")
            ok = st.form_submit_button("Add (starts unapproved)", type="primary")
        if ok:
            content = up.getvalue()[:400_000].decode("utf-8", "replace") if up else text
            act(assistant.add_document, me["id"], title, content)
    def load(db):
        return db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.id.desc())).all()
    for d in query(load):
        a, b = st.columns([4, 1])
        a.write(f"**{d.title}** — {'approved' if d.approved else 'not approved'}")
        with a.expander("Read before approving"):
            st.text(d.content[:5000])
        if b.button("Withdraw" if d.approved else "Approve", key=f"doc{d.id}"):
            act(assistant.set_approved, me["id"], d.id, not d.approved)

def audit_page(me):
    header("Audit Log", "Who did what, when, to which record, and the outcome")
    a, b, c, d = st.columns(4)
    text = a.text_input("Search"); start = b.date_input("From", None); end = c.date_input("To", None)
    outcome = d.selectbox("Outcome", ["", "success", "failed", "denied"], format_func=lambda x: x or "Any")
    table(query(sv.search_audit, me["id"], text, start, end, outcome), "No events.")
