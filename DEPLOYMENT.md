# PythonAnywhere update and verification

The existing live demonstration is hosted on PythonAnywhere. These are instructions for updating it, not evidence that this revision is already deployed.

1. On the local computer, back up SQLite, apply the reviewed source changes, run checks, migrations and the entire test suite. Commit source and documentation only and push. Never push databases or credentials.
2. In PythonAnywhere Bash, activate the existing virtual environment, change into the project directory, and inspect `git status --short`. Stop if unexpected changes appear. Back up the current database with SQLite's backup API before any migration:

   ```bash
   cd ~/LIAT-Maintenance-Management-System
   source ~/.virtualenvs/liat/bin/activate
   umask 077
   python - <<'PY'
   import sqlite3
   from pathlib import Path
   from datetime import datetime
   dest = Path.home() / ('liat_before_update_' + datetime.now().strftime('%Y%m%d_%H%M%S') + '.sqlite3')
   with sqlite3.connect('liat_dev.sqlite3') as src, sqlite3.connect(dest) as dst:
       src.backup(dst)
       assert dst.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
   print('Backup verified:', dest)
   PY
   git pull --ff-only origin main
   python manage.py migrate --settings=liat_pythonanywhere_settings
   python manage.py collectstatic --settings=liat_pythonanywhere_settings --noinput
   python manage.py check --deploy --settings=liat_pythonanywhere_settings
   ```

3. Confirm the existing private file `~/.liat_secret` contains a securely generated secret and has restrictive permissions (`chmod 600 ~/.liat_secret`). Do not print or publish its contents. Change the WSGI configuration's settings module to `liat_pythonanywhere_settings`; keep the current project path and Python 3.12 virtualenv. Save, enable Force HTTPS in the Web tab, confirm static mapping `/static/` → `/home/LIAT/liat_static`, then reload. Do not enable Django SSL redirects until the host's forwarded-protocol behaviour is independently verified.
4. Verify `DEBUG=False`, secure session/CSRF cookies, correct allowed host and origin, HTTPS redirect at host, access via a private browser, administrator and ordinary logins, and the new UI. Django's deploy check may warn about SSL redirect (handled by host) and HSTS subdomains/preload (not required for this bounded demonstration); record actual output, not an assumed clean check.
5. The public settings do not include passwords. Verify seeded local passwords do not work on hosted accounts and supply hosted passwords privately. Never run seed_demo on the live database during an update.
6. Renew the free web app in the hosting dashboard before expiry; confirm it will remain active through the final defence. Record the deployed Git commit, actual Python/Django versions, and the results.
7. For rollback, stop/restrict access before restoring a database, ensure there were no intervening user changes, and use the recorded prior commit plus the verified pre-migration backup. Preserve the current database separately rather than overwriting it without a backup.
