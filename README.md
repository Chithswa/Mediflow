# MediFlow Pro – Hospital Appointment & Patient Flow Management

Educational Flask + SQLite project using HTML, CSS and JavaScript.

## Windows setup
1. Extract the ZIP into a new folder.
2. Open the folder in VS Code and select Terminal > New Terminal > Command Prompt.
3. Run:

```cmd
python -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
python seed.py
python app.py
```

If activation is blocked, run without activating:

```cmd
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe seed.py
.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 and keep the terminal open.

## Demo accounts
- Admin: `admin@mediflow.demo` / `AdminDemo123!`
- Demo doctor: `rahul@mediflow.demo` / `DoctorDemo123!`
- Patient: register through the website.

Change demo passwords and SECRET_KEY before any deployment. Use synthetic demo records only.

## Admin CRUD and record lifecycle
- Doctors: create, list/search (directory), edit details/password/department, activate/deactivate.
- Departments: create, list, edit, activate/deactivate, and permanently delete only when no doctor or appointment references them.
- Patients: list/search, edit profile/contact/password, activate/deactivate.
- Appointments: list/filter, edit patient/doctor/department/date/time/reason, update status, cancel while retaining history.

For safety and auditability, doctors and patients are deactivated rather than permanently deleted; appointment records are cancelled/retained rather than erased. This avoids orphaned foreign keys and preserves the visit history. Department deletion is blocked while records reference it.

## Other features
Patient registration/login, doctor login, role-specific dashboards, doctor search, department filtering, appointment booking, unique slot conflict checks, queue tokens, patient cancellation, doctor status updates, profile editing, in-app notices, admin overview and monthly appointment chart.

## Database
SQLite database: `instance/mediflow_pro.db`. The `instance` directory is created automatically. Existing databases are preserved; this update does not require destructive database reset.

## Important limitations
This is a portfolio/learning MVP, not a production clinical information system. It does not provide clinical-grade records, billing, insurance, emergency workflows, verified medical advice, or regulatory compliance. Before real deployment, add HTTPS, production secret management, CSRF and security review, backups, audit retention policies, robust migrations, privacy controls and professional compliance review.
