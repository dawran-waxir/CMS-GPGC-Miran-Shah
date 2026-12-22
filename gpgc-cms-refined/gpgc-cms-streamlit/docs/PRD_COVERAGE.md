# PRD coverage

"Done" means built and exercised with sample data. It does not mean validated with the college.

| ID | Requirement | Status | Notes / gap |
|---|---|---|---|
| FR-01 | Authentication, secure sessions | Partial | Argon2id, 5-attempt lockout, 30-min idle sign-out, forced first password change, reset codes, admin TOTP. Streamlit keeps the session in the server connection, so a browser refresh signs the user out; there are no configurable secure cookies. |
| FR-02 | Server-side permission checks | Done | Checked inside every service function, not by hiding menus. |
| FR-03 | Account create/activate/deactivate/assign | Done | |
| FR-04 | Student and staff records | Done | "Archive" is a status; records are not deleted. |
| FR-05 | Attendance for assigned classes and dates | Done | Back-dating limit is configurable. |
| FR-06 | Student/parent data scope | Done | Parent links need approval and can be revoked. |
| FR-07 | Marks, submission, review, publication | Done | Percent and pass/fail only; grading scale needs college confirmation. |
| FR-08 | Fee payments and numbered receipts | Done | Manual payments only. Receipts are HTML; print from the browser. |
| FR-09 | Library copies, issue/return, fines | Done | |
| FR-10 | Hostel allocation and transfer by capacity | Done | |
| FR-11 | Targeted announcements | Done | Role, department and start date. In-app only. |
| FR-12 | Audit events | Done | Actor, action, time, target, outcome. |
| FR-13 | Filtered reports | Done | Five reports with date range, CSV and printable HTML. |
| FR-14 | AI assistant from approved sources | Partial | Keyword retrieval over pasted/uploaded text; no PDF import. The private-question and CNIC/phone filters are pattern based and can miss phrasing. It has no code path to student tables. |
| FR-15 | Export and backup restoration | Partial | Manual JSON backup and tested restore. No scheduled backups; use your database provider's. |

## Not done

- **Django + PostgreSQL migration (PRD section 7).** This is still Streamlit. `cms/services.py` and `cms/permissions.py` hold the rules apart from the screens to ease a port.
- **Versioned migrations.** The upgrade step only adds missing tables and columns. Use Alembic before any rename or type change.
- **Money** is stored as floating point, rounded to 2 places. Move to decimal in the migration.
- **Duplicate protection** for attendance is enforced in code, not by a database constraint.
- Usability testing, performance measurement, independent security review, user manuals, ER diagram and literature review.
- Email/SMS notifications (optional in the PRD).

## Confirm with the college

Attendance threshold (75%), pass mark (40%), back-date window (3 days), loan period (14 days), fine (PKR 5/day), loan limit (3),
who approves results, and the permission matrix. All numbers are placeholders, editable under **System**.
