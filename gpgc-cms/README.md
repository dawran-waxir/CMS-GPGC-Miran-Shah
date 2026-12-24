# GPGC Miran Shah College Management System

Flask + HTML5 + CSS + JavaScript. Main file: `app.py`.

## This is no longer a Streamlit app
Streamlit Community Cloud cannot run it. Use a Python web host such as Render.

## Preview on your computer (sample data)
    pip install -r requirements.txt
    python seed_demo.py
    DEMO_MODE=1 python app.py          # Windows PowerShell: $env:DEMO_MODE="1"; python app.py
Open http://localhost:5000 and click **Demo Mode**.

## Put it online (Render)
1. **Back up your database first** (in Neon, create a branch).
2. Upload these files to a new GitHub repository, with `app.py` at the top level.
3. In Render choose New > Blueprint and select the repository.
4. Enter `DATABASE_URL` (the same Neon value as in your Streamlit secrets),
   `BOOTSTRAP_ADMIN_USERNAME`, `BOOTSTRAP_ADMIN_PASSWORD` and, if used, `GROQ_API_KEY`.
5. Keep the old Streamlit app until you have checked the new one.

Existing tables are not altered. Three tables are added: `student_profiles`, `exam_results`, `register_periods`.

## Rules built in
- Attendance: Present and Late count as attended; Leave is left out. Below 75% is flagged.
- Grades: A 80+, B 70+, C 60+, D 50+, F below 50. CGPA uses A=4 ... F=0, weighted by credit hours.
  Change `GRADES` in `cms/services.py` if your university uses another scale.
- Students and parents see only their own records. An admin links accounts on the student's page.

## Layout
    app.py                 entry point
    cms/                   configuration, database, models, security, calculations
    cms/routes/            one file per area
    templates/             HTML pages
    static/css, static/js  styles and scripts
