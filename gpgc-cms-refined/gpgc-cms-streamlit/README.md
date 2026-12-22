# GPGC Miran Shah Smart Campus Management System

Streamlit + SQLAlchemy pilot for nine roles. **Use sample data only** until the college gives written approval.

See [PRD coverage](docs/PRD_COVERAGE.md) and the [permission matrix](docs/PERMISSION_MATRIX.md).

## Update your deployed app

1. **Back up your current database first.** The new version adds tables and columns on first start.
2. In your GitHub repository, replace the contents of `gpgc-cms-streamlit-github/gpgc-cms-streamlit/` with this folder.
   Include the hidden `.gitignore`. The main file is still `app.py`.
   Also copy `.streamlit/config.toml` to `.streamlit/config.toml` at the **repository root**: Streamlit Cloud reads it from there.
3. In Streamlit Cloud, keep your existing secrets. See `.streamlit/secrets.toml.example`.
4. Use a managed **PostgreSQL** `DATABASE_URL`. SQLite on Streamlit Cloud is erased on restart.
5. Reboot the app and sign in with your existing administrator account.

Existing accounts and records are kept. Old parent links become approved links to verify under **Parent Links**.
Teachers now see only students **enrolled** in their courses, so enrol students under **Courses**.

## First setup

1. Structure: departments, programmes, sessions.
2. User Management: accounts (temporary password, changed at first sign-in).
3. Students, then link each student login and verify parent links.
4. Courses: assign a teacher and enrol students.
5. System: confirm the college rules. My Account: turn on two-step verification.

For a demo, add `ENABLE_SAMPLE_DATA = "true"` to secrets, then **System → Load sample data** (works only with no students).
Demo usernames are `demo.teacher`, `demo.student`, `demo.parent`, `demo.hod` and so on. Remove them before any real use.

## Run locally

```
pip install -r requirements.txt
streamlit run app.py
```

## Test

```
pip install -r requirements-dev.txt
python -m pytest -q
```

Set `TEST_PG_URL` to test on PostgreSQL. **It erases that database**, so use a throwaway one.

## Backup and restore

**System → Prepare backup**, or `python -m cms.backup backup FILE`.
Restore into an empty database: set `DATABASE_URL`, then `python -m cms.backup restore FILE`.
The file holds personal data and password hashes; never commit it.

## Layout

`app.py` sign-in and navigation · `cms/permissions.py` access rules · `cms/services.py` business rules ·
`cms/models.py` tables · `cms/ui/` screens · `tests/` automated tests.
