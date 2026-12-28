LIAT MAINTENANCE MANAGEMENT SYSTEM
==================================
Local installation and hosted demonstration instructions

1. LOCAL INSTALLATION (FICTIONAL DATA ONLY)
Prerequisites: compatible Python 3.12+ (Django 5.2), pip, Git or source ZIP.
Open a terminal in the folder containing manage.py.

Windows PowerShell:
  py -m venv .venv
  .\.venv\Scripts\python.exe -m pip install -r requirements.txt
  .\.venv\Scripts\python.exe manage.py migrate
  .\.venv\Scripts\python.exe manage.py seed_demo
  .\.venv\Scripts\python.exe manage.py check
  .\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
  .\.venv\Scripts\python.exe manage.py test
  .\.venv\Scripts\python.exe manage.py runserver

Linux/macOS:
  python3 -m venv .venv
  source .venv/bin/activate
  python -m pip install -r requirements.txt
  python manage.py migrate
  python manage.py seed_demo
  python manage.py check
  python manage.py makemigrations --check --dry-run
  python manage.py test
  python manage.py runserver

Open http://127.0.0.1:8000/; administrator interface is /admin/.
The included migrations create the SQLite schema. Never run makemigrations as
an installation step. Stop the local development server with Ctrl+C.

2. LOCAL DEMONSTRATION ACCOUNTS ONLY
Password for newly seeded local accounts: DemoPass123!
Existing passwords are preserved by seed_demo.
  student1      Requester (student)
  employee1     Requester (employee)
  employee2     Requester (employee)
  technician1   Technician (IT Maintenance)
  technician2   Technician (IT Maintenance)
  technician3   Technician (Facilities Maintenance)
  coordinator1  Coordinator (IT Maintenance)
  coordinator2  Coordinator (Facilities Maintenance)
  admin1        Academy Administrator

These are fictional development credentials. Never use them in the hosted
instance. Do not commit any SQLite data files, deployment secrets or hosted
credentials, or expose the development server to the public internet.

3. HOSTED DEMONSTRATION
https://liat.pythonanywhere.com/ (authentication required)
The same role usernames are used in the demonstration. The reviewer receives
the hosted passwords privately; the local password above does not apply.
PythonAnywhere hosts the public demonstration. The hosting account
owner must renew the free website before expiry and verify HTTPS access.
The recorded environment is Python 3.12, Django 5.2.20, SQLite and WSGI.
See DEPLOYMENT.md for updating and verifying the new revision. Do not seed
or reset the hosted database as part of a routine deployment.

4. DEMONSTRATION WORKFLOW
Report a fault as student1; review it as a coordinator. If the reported
classification is incorrect, refine it with a reason; the original is retained.
Forward an unassigned request to the responsible group with a reason. The
destination coordinator assigns an active qualified technician. If none are
available, keep the request under review and arrange qualified support with
the administrator. Never assign an unqualified technician.
The first assignment can omit a reason. Reassignments and deadline changes
require explanations. The technician starts and completes work with a repair
note, and the coordinator closes or returns the request for correction.
The dashboard includes dates, urgency sorting, rejected and overdue statistics.
The administrator manages master data and accounts, but cannot edit workflow
records or audit histories through Django Admin.

5. TESTING
Run python manage.py test. See TEST_CHECKLIST.md for coverage and outstanding
practical evidence. Keep real participant results separate from automated tests.
The revised source passed all 60 automated tests with normal Django settings
in an isolated Linux environment (65.264 seconds). The live site still needs
the new revision to be deployed and verified separately.
