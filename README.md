# LIAT Maintenance Management System

A web application for one fictional educational academy. Students and employees report faults; coordinators classify and route them, assign qualified technicians, maintain deadlines and approve completion. The administrator manages users and master data but cannot perform maintenance workflow actions.

## Local installation

See [README.txt](README.txt) for commands, demo accounts and local credentials. The normal verification command is `python manage.py test`. Use the included migration files; do not generate migrations during installation.

## Hosted demonstration

The [public demonstration](https://liat.pythonanywhere.com) is hosted on PythonAnywhere. The hosted instance uses Python 3.12, Django 5.2, SQLite, WSGI and HTTPS. The December 28 revision must be deployed and verified separately. Hosted login passwords are distributed privately and must never be published. See [DEPLOYMENT.md](DEPLOYMENT.md) for controlled update and rollback steps.

## Current functionality

- Role-scoped visibility and coordinator authorisation.
- Original problem type and equipment-location snapshots are immutable through the workflow.
- Review-stage classification refinement and forwarding without a technician; classification and allocation changes retain actors, reasons and histories.
- Assignment requires an active matching account, membership and competency. First assignment needs no reason; subsequent assignments do.
- Unassigned/routed work may remain under review if no suitable technician is available; contact the administrator to arrange qualified support.
- Deadline and submission dates, clickable titles, overdue highlighting, rejected and overdue statistics, and configurable task sorting with finished work last.
- Transactional maintenance workflow, repair histories, administration and reporting.

## Verification

See [TEST_CHECKLIST.md](TEST_CHECKLIST.md) for the automated coverage and outstanding practical checks. A successful automated suite is not evidence that usability and independent physical installation have been completed.

The isolated revised-source test run passed all 60 tests with normal Django
settings (65.264 seconds). Fresh migration and seeding also succeeded. The
newly revised hosted instance and independent physical installation have not
yet been verified.
