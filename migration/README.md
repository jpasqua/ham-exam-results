# PythonAnywhere migration notice

This small Flask app displays a link to the new site for any requested path.
It carries the `team` or `brand` query parameter to that link. Visitors choose
when to follow the link; the app does not automatically redirect them.

## Deploy on PythonAnywhere

1. Push the repository changes and pull them into the existing PythonAnywhere
   checkout.
2. In the PythonAnywhere Web tab, open the WSGI configuration file. Back up its
   current contents, then replace them with the contents of `migration/wsgi.py`.
   Adjust `PROJECT_HOME` to the checkout location if necessary. The existing
   virtual environment must have Flask installed.
3. Reload the web app from the Web tab. Visit the old site, including a link
   with `?team=KR4ML`, and check that the notice links to the new site.

The PythonAnywhere web app must remain enabled for the notice to be available.

For a local check from the repository root, run `python -m migration.app` and
open the address shown in the terminal.
