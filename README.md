# PeopleLedger | HR and Payroll Management

A Django portfolio demo for employee self-service and month-end HR: clock-in and clock-out, paid and unpaid leave, a staff-only roster, monthly salary calculation, and downloadable payslips. The responsive interface includes an original, animated 3D payroll illustration in CSS and SVG, with a reduced-motion mode. It needs no remote assets or account.

## Quick start on Windows

Use Python 3.10 or later. Extract this project’s ZIP and open PowerShell in the folder containing `manage.py`.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Open <http://127.0.0.1:8000/>. The commands use the environment’s Python directly, so you do not need to change PowerShell’s script policy. On macOS or Linux use `python3 -m venv .venv`, then substitute `.venv/bin/python` for `.\.venv\Scripts\python.exe`.

## Try the demo

| User | Password | What to try |
| --- | --- | --- |
| `demo_hr` | `PeopleDemo!42` | Review a leave request, add or link an employee, generate a completed month, and download staff payslips. |
| `demo_maya` | `PeopleDemo!42` | Clock in and out, request time off and download your own payslip. |

All demo names, accounts, and pay figures are fictional. The seed command is local-only and can run again without overwriting existing matching records. It creates a payroll snapshot for the previous calendar month and a small forward-looking approval queue. To see a first-time payroll run, choose a different completed payroll month; if it has no eligible days the result will be zero.

1. Sign in as an employee and open **Attendance**. Log the start and end of a shift. Only one shift per employee per day is allowed.
2. Go to **Leave**, submit a dated request, then sign in as HR to approve or decline it. The review is stamped with the reviewer and time.
3. Go to **Payroll**, select a completed month, and generate records. Open a **PDF** link to download a statement. Re-running a month does not overwrite its payslips.
4. At **Create account**, register an employee login. The new login has no HR access and cannot see other records. HR can link it in **Employees** by entering the exact username, filling in the job details, and leaving name and password blank.

## How the demo works

- **Permissions:** The seeded HR group has separate permissions for managing people, reviewing leave, and running payroll. It is not a Django admin account. Staff actions are checked on the server. Employees are scoped to their own attendance, leave, and payslips; guessed PDF URLs for other employees do not reveal records.
- **Payroll:** Demo gross = monthly base salary × (completed weekday attendance + approved paid-leave weekdays) ÷ scheduled weekdays. Same-day attendance and paid leave are counted once. Unpaid leave, open shifts, and weekends are not payable in this formula. Figures are rounded to two decimals. Demo deductions are zero, so net equals gross.
- **Snapshots:** A payslip keeps the employee’s salary and day counts as of generation. It is not a payment. The demo does not implement employee start or end dates, historical salary changes, a holiday calendar, statutory taxes, or correction runs. New runs use currently active employees and their current base salary.
- **PDFs:** ReportLab generates statements on demand after authentication. The demo PDF fonts are best suited to Latin-script names.
- **Database:** SQLite is included with Python and is created by migrations; no database with personal records is shipped. Before using real employee data, add a production database with tested locking, deployment/security configuration, operational controls, and jurisdiction-specific payroll rules. Do not expose the seeded account credentials online.

## Tests

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py test
```

The test suite exercises portal routes, login and CSRF, registration and HR linking, clock transitions, leave review permissions, payroll calculations and duplicate prevention, and PDF ownership and download.

Layout: `people/models.py` holds the records, `people/services.py` performs month-end calculations, and `people/views.py`, `templates/`, and `static/` implement the portal. Django settings are in `config/`. Local development defaults to debug mode, localhost access, and an ephemeral signing key; set a private `DJANGO_SECRET_KEY` to preserve sessions across local restarts if needed. This is a demonstration, not payroll, legal, or deployment advice.

## Admin and audit logs

Run `python manage.py migrate`, then open `/admin/` on this project's address.
For a fresh database, use `python manage.py createsuperuser` and enter a unique
password at the hidden prompt.

- **Audit logs > Request and sign-in events** shows route patterns, response
  statuses, sign-ins, sign-outs, and failed sign-ins. Actor IDs match user IDs.
- **Administration > Log entries** shows changes made through Django Admin.
- Both views are read-only and restricted to superusers. The audit table does
  not store passwords, raw URLs, query parameters, form data, or uploads.
  Static files, routine admin reads, historical logs, and external service logs
  are not collected. Manage the audit table's retention with your database.

Open `/admin/logs/` for the separate, searchable audit dashboard. It combines
app requests, authentication events, and Django Admin changes in a single
timeline. Sign in with the same active Django superuser account.
