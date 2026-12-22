from datetime import timedelta
import pytest
from sqlalchemy import select, create_engine, text

from cms import services as sv, auth, assistant, backup, db as database
from cms.db import today
from cms.models import *  # noqa
from cms.permissions import Denied, Invalid, PERMISSIONS, require
from conftest import PW

def uid(db, role):
    return db.scalar(select(User.id).where(User.username == ("root.admin" if role == "super_admin" else f"demo.{role}")))

def students(db):
    return db.scalars(select(Student).order_by(Student.student_no)).all()

def test_permission_matrix_is_deny_by_default(db):
    for perm, (_, roles) in PERMISSIONS.items():
        for role in ["super_admin", "second_admin", "teacher", "student", "parent", "librarian", "employee", "hod", "hostel_warden"]:
            if role in roles:
                assert require(db, uid(db, role), perm)
            else:
                with pytest.raises(Denied):
                    require(db, uid(db, role), perm)

@pytest.mark.parametrize("role", ["student", "parent"])
def test_student_and_parent_see_only_own_records(db, role):
    me, mine = uid(db, role), students(db)[0].id
    assert [s.id for s in sv.list_students(db, me)] == [mine]
    assert {a.student_id for a, _, _ in sv.list_attendance(db, me)} == {mine}
    assert {f.student_id for f, _ in sv.list_fees(db, me)} == {mine}
    exam = db.scalar(select(Exam))
    assert [r["Roll No"] for r in sv.result_rows(db, me, exam.id)] == ["DEMO-001"]
    other = db.scalar(select(Payment))  # belongs to the fifth student
    with pytest.raises(Denied):
        sv.receipt_html(db, me, other.id)

def test_revoked_parent_link_removes_access(db):
    link = db.scalar(select(ParentLink))
    sv.decide_parent_link(db, uid(db, "super_admin"), link.id, "revoked")
    assert sv.list_students(db, uid(db, "parent")) == []
    assert list(sv.list_fees(db, uid(db, "parent"))) == []

def test_teacher_limited_to_assigned_course_and_dates(db):
    admin, teacher = uid(db, "super_admin"), uid(db, "teacher")
    other = sv.save_course(db, admin, code="X-1", title="Other", department="Physics")
    with pytest.raises(Denied):
        sv.record_attendance(db, teacher, other.id, today(), {})
    with pytest.raises(Invalid):
        sv.record_attendance(db, teacher, 1, today() - timedelta(days=30), {students(db)[0].id: "Present"})
    with pytest.raises(Invalid):
        sv.record_attendance(db, teacher, 1, today() + timedelta(days=1), {students(db)[0].id: "Present"})
    with pytest.raises(Invalid):  # already saved
        sv.record_attendance(db, teacher, 1, today(), {students(db)[0].id: "Absent"})

def test_attendance_correction_needs_second_person(db):
    teacher, hod = uid(db, "teacher"), uid(db, "hod")
    row = db.scalar(select(Attendance).where(Attendance.status == "Present"))
    sv.request_correction(db, teacher, row.id, "Late", "Arrived late")
    corr = db.scalar(select(AttendanceCorrection))
    with pytest.raises(Denied):
        sv.decide_correction(db, teacher, corr.id, True)
    sv.decide_correction(db, hod, corr.id, True)
    assert row.status == "Late"

def test_result_workflow_order_and_separation(db):
    t, h, a = uid(db, "teacher"), uid(db, "hod"), uid(db, "super_admin")
    exam = sv.create_exam(db, t, 1, "Quiz", today(), [("Q", 10)])
    comp = sv.components(db, exam.id)[0]
    with pytest.raises(Invalid):
        sv.submit_exam(db, t, exam.id)
    with pytest.raises(Invalid):
        sv.save_marks(db, t, exam.id, {(students(db)[0].id, comp.id): 11})
    sv.save_marks(db, t, exam.id, {(s.id, comp.id): 7 for s in students(db)})
    assert exam.id not in {e.id for e, _ in sv.list_exams(db, uid(db, "student"))}
    sv.submit_exam(db, t, exam.id)
    with pytest.raises(Invalid):
        sv.save_marks(db, t, exam.id, {(students(db)[0].id, comp.id): 9})
    with pytest.raises(Denied):  # approver cannot skip the HOD
        sv.review_exam(db, a, exam.id, True)
    sv.review_exam(db, h, exam.id, True)
    with pytest.raises(Denied):
        sv.review_exam(db, h, exam.id, True)
    with pytest.raises(Denied):
        sv.result_rows(db, uid(db, "student"), exam.id)
    sv.review_exam(db, a, exam.id, True)
    assert sv.result_rows(db, uid(db, "student"), exam.id)[0]["Total"] == 7
    sv.reopen_exam(db, a, exam.id, "Re-check")
    note = db.scalar(select(ResultEvent.note).where(ResultEvent.action == "reopened"))
    assert "published_marks" in note

def test_fees_receipts_and_authorisation(db):
    a, second = uid(db, "super_admin"), uid(db, "second_admin")
    fee = sv.issue_fee(db, a, students(db)[0].id, "Exam fee", 1000, today())
    with pytest.raises(Invalid):
        sv.record_payment(db, second, fee.id, 1001, "Cash", today())
    p1 = sv.record_payment(db, second, fee.id, 400, "Cash", today())
    p2 = sv.record_payment(db, second, fee.id, 600, "Cash", today())
    assert p1.receipt_no != p2.receipt_no and fee.status == "Paid"
    with pytest.raises(Denied):
        sv.void_payment(db, second, p1.id, "x")
    sv.void_payment(db, a, p1.id, "Entered twice")
    assert sv.fee_balance(fee) == 400 and fee.status == "Partial"
    sv.grant_concession(db, a, fee.id, 400, "Merit")
    assert sv.fee_balance(fee) == 0

def test_library_circulation_and_fine(db):
    lib, student = uid(db, "librarian"), uid(db, "student")
    c1, c2 = db.scalars(select(BookCopy)).all()[:2]
    loan = sv.issue_book(db, lib, c1.id, student)
    assert db.get(Book, c1.book_id).available_copies == 2
    with pytest.raises(Invalid):
        sv.issue_book(db, lib, c1.id, uid(db, "teacher"))
    with pytest.raises(Invalid):
        sv.issue_book(db, lib, c2.id, uid(db, "parent"))
    with pytest.raises(Denied):
        sv.issue_book(db, student, c2.id, student)
    loan.due_on = today() - timedelta(days=4)
    assert sv.return_book(db, lib, loan.id) == 20
    with pytest.raises(Invalid):  # unpaid fine blocks borrowing
        sv.issue_book(db, lib, c2.id, student)
    assert len(sv.list_loans(db, uid(db, "teacher"))) == 0
    assert len(sv.list_loans(db, uid(db, "parent"))) == 1

def test_hostel_capacity_and_transfer(db):
    w, s = uid(db, "hostel_warden"), students(db)
    small = sv.save_room(db, w, "H", "1", 1)
    first = sv.allocate(db, w, s[1].id, small.id)
    with pytest.raises(Invalid):
        sv.allocate(db, w, s[2].id, small.id)
    with pytest.raises(Invalid):
        sv.allocate(db, w, s[1].id, 1)
    moved = sv.transfer(db, w, first.id, 1)
    assert small.occupied == 0 and db.get(HostelRoom, 1).occupied == 2 and moved.bed_no == 2
    assert len(sv.list_allocations(db, uid(db, "student"))) == 1

def test_announcement_targeting(db):
    a, h = uid(db, "super_admin"), uid(db, "hod")
    sv.save_announcement(db, a, "Teachers only", "x", "teacher")
    sv.save_announcement(db, a, "Later", "x", "Everyone", publish_on=today() + timedelta(days=2))
    sv.save_announcement(db, a, "Physics", "x", "Everyone", department="Physics")
    titles = {r.title for r in sv.visible_announcements(db, uid(db, "student"))}
    assert titles == {"Welcome to the pilot"}
    n = sv.save_announcement(db, h, "CS", "x", "Everyone", department="Physics")
    assert n.department == "Computer Science"

def test_account_rules_and_permission_overrides(db):
    a, second = uid(db, "super_admin"), uid(db, "second_admin")
    with pytest.raises(Denied):
        sv.create_user(db, second, "evil.admin", "E", "second_admin", PW)
    with pytest.raises(Denied):
        sv.update_user(db, second, a, "x", "super_admin", "", "", False)
    with pytest.raises(Denied):
        auth.issue_reset_token(db, second, a)
    with pytest.raises(Denied):
        sv.set_permission(db, second, "teacher", "fees.view", True)
    with pytest.raises(Invalid):
        sv.set_permission(db, a, "second_admin", "system.manage", True)
    sv.set_permission(db, a, "second_admin", "users.manage", False)
    with pytest.raises(Denied):
        sv.create_user(db, second, "someone", "S", "student", PW)

def test_login_lockout_reset_and_mfa(env):
    with env.session_scope() as db:
        for _ in range(5):
            assert auth.login(db, "demo.student", "wrong")[0] is None
        user, msg = auth.login(db, "demo.student", PW)
        assert user is None and "Too many" in msg
        token = auth.issue_reset_token(db, 1, uid(db, "student"))
        auth.redeem_reset_token(db, "demo.student", token, "Brand-New-Secret-9")
        assert auth.login(db, "demo.student", "Brand-New-Secret-9")[0]
        with pytest.raises(Invalid):
            auth.redeem_reset_token(db, "demo.student", token, "Another-Secret-123")
        secret, _ = auth.start_mfa(db, 1)
        import time
        auth.confirm_mfa(db, 1, auth.totp_at(secret, int(time.time() // 30)))
        assert auth.login(db, "root.admin", PW)[0] is None
        nxt = auth.totp_at(secret, int(time.time() // 30) + 1)
        assert auth.login(db, "root.admin", PW, nxt)[0]
        assert auth.login(db, "root.admin", PW, nxt)[0] is None  # no replay

def test_totp_matches_rfc6238():
    import base64
    assert auth.totp_at(base64.b32encode(b"12345678901234567890").decode(), 1) == "287082"

def test_assistant_privacy_and_sources(db):
    s = uid(db, "student")
    calls = []
    llm = lambda system, q: calls.append(system) or "14 days [Sample]"
    assert assistant.ask(db, s, "What is my fee balance?", llm)[0] == assistant.REFUSE_PRIVATE
    assert assistant.ask(db, s, "My CNIC is 21505-1234567-1", llm)[0] == assistant.REFUSE_SENSITIVE
    assert assistant.ask(db, s, "Who won the cricket match yesterday?", llm)[0] == assistant.FALLBACK
    assert not calls
    answer, src = assistant.ask(db, s, "How long are library books issued?", llm)
    assert src == ["Sample library rules (fictional)"] and "Sample Student" not in calls[0]

def test_export_safety(db):
    assert "'=cmd" in sv.to_csv([{"a": "=cmd"}])
    assert "<script>" not in sv.printable("t", rows=[{"a": "<script>"}])
    with pytest.raises(Denied):
        sv.build_report(db, uid(db, "student"), "Fee balances")
    with pytest.raises(Denied):
        sv.build_report(db, uid(db, "librarian"), "Fee balances")

def test_backup_restore_round_trip(env, tmp_path):
    with env.session_scope() as db:
        payload = backup.export_backup(db, 1)
    env.init_db(f"sqlite:///{tmp_path}/restored.db")
    with env.session_scope() as db:
        backup.restore(db, payload)
    with env.session_scope() as db:
        assert len(students(db)) == 5 and auth.login(db, "root.admin", PW)[0]
        with pytest.raises(Invalid):
            backup.restore(db, payload)

def test_upgrade_from_original_mvp(tmp_path):
    """Run the real original app's table definitions, then upgrade and check rows survive."""
    import re, subprocess, os
    src = subprocess.check_output(["git", "-C", os.environ.get("MVP_REPO", "/nonexistent"), "show",
                                   "HEAD:gpgc-cms-streamlit-github/gpgc-cms-streamlit/app.py"], text=True) if os.environ.get("MVP_REPO") else None
    if not src:
        pytest.skip("set MVP_REPO to a clone of the original repository")
    block = src[src.index("class Base(DeclarativeBase)"):src.index("def get_setting")]
    head = src[:src.index("APP_NAME")].replace("import streamlit as st\n", "")
    ns = {"__name__": "old"}
    exec(head + block, ns)
    url = os.environ.get("TEST_PG_URL") or f"sqlite:///{tmp_path}/old.db"
    old = create_engine(database.normalise_url(url))
    if old.dialect.name == "postgresql":
        with old.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE")); c.execute(text("CREATE SCHEMA public"))
    ns["Base"].metadata.create_all(old)
    with old.begin() as c:
        c.execute(text("INSERT INTO users(username,full_name,email,role,department,password_hash,active,created_at) VALUES('p','Parent','','parent','',:h,TRUE,'2026-01-01 00:00:00')"), {"h": auth.ph.hash(PW)})
        c.execute(text("INSERT INTO students(student_no,full_name,program,department,academic_session,parent_user_id,status,created_at) VALUES('R1','Old Student','','','',1,'Active','2026-01-01 00:00:00')"))
        c.execute(text("INSERT INTO books(accession_no,title,author,category,total_copies,available_copies) VALUES('A1','Old Book','','',2,2)"))
        c.execute(text("INSERT INTO fee_records(student_id,description,amount,paid_amount,status,created_at) VALUES(1,'old',100,40,'Partial','2026-01-01 00:00:00')"))
    database.init_db(url); database.init_db(url)  # repeatable
    with database.session_scope() as db:
        sv.migrate_legacy_parent_links(db); sv.ensure_copies(db)
    with database.session_scope() as db:
        assert auth.login(db, "p", PW)[0]
        assert [s.full_name for s in sv.list_students(db, 1)] == ["Old Student"]
        assert sv.fee_balance(sv.list_fees(db, 1)[0][0]) == 60
        assert len(db.scalars(select(BookCopy)).all()) == 2

def test_extra_rights_only_for_second_admin(db):
    a = uid(db, "super_admin")
    with pytest.raises(Invalid):
        sv.set_permission(db, a, "hod", "fees.manage", True)
    sv.set_permission(db, a, "teacher", "ai.use", False)
    sv.set_permission(db, a, "teacher", "ai.use", True)
    sv.set_permission(db, a, "second_admin", "fees.manage", True)
