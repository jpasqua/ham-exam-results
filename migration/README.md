# PythonAnywhere migration notice

This small Flask app displays a link to the new site for any requested path.
It carries the `team` or `brand` query parameter to that link. Visitors choose
when to follow the link; the app does not automatically redirect them.

## Deploy on PythonAnywhere

1. Push the repository changes to GitHub. In a PythonAnywhere Bash console,
   update the existing checkout (substitute the checkout path and branch if
   yours differ):

   ```bash
   cd /home/KG6G/ham-exam-results
   git pull origin main
   ```

2. In the PythonAnywhere Web tab, find the **WSGI configuration file** path.
   Substitute that path in the commands below to back up the existing file and
   install the migration configuration. The backup command asks before
   overwriting an existing backup; stop if you do not want to replace it.

   ```bash
   wsgi_file=/var/www/your_wsgi_file.py
   cp -i "$wsgi_file" "$wsgi_file.before-migration"
   cp migration/wsgi.py "$wsgi_file"
   ```

   The migration configuration uses `/home/KG6G/ham-exam-results` as
   `PROJECT_HOME`. If the checkout is elsewhere, edit that path in the installed
   WSGI configuration before reloading.
   The existing virtual environment must have Flask installed. The WSGI file
   imports `migration/app.py`, which loads the notice template; leave those
   files in the checkout.

3. Reload the web app from the Web tab. Visit the old site, including a link
   with `?team=KR4ML`, and check that the notice links to the new site.

The PythonAnywhere web app must remain enabled for the notice to be available.

For a local check from the repository root, run `python -m migration.app` and
open the address shown in the terminal.
