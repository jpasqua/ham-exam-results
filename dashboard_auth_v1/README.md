# Dashboard authentication component

`dashboard_auth_v1` is a framework-independent, Python-standard-library-only component for protecting WSGI dashboards with HTTP Basic authentication. Its canonical source is the `dashboard_auth_v1/` directory in the ExamTools Results Processor repository. The component version is `__version__` in `__init__.py`; `0.1.0` is the initial development version and does not imply a published release.

## Distribution and updates

Each application keeps a tested copy of this directory in its own repository. Include `__init__.py`, `__main__.py`, and this README; omit `__pycache__`. Record the copied version in the application's documentation. No package registry, Git submodule, shared filesystem path, third-party Python package, or network access is required to run the bundled component. A separate library repository is not needed for the current apps.

Make component changes and run its tests in the canonical repository first. Increment `__version__` before distributing changed component code, then copy the complete directory into each application that adopts the update. Run that application's authentication and routing tests and update its documented version. Deploy each application separately when explicitly requested. Do not edit an application's copied component independently; contribute fixes to the canonical source and propagate a new version. Git history records which component version was included in each app; a version string does not by itself verify file integrity.

Use semantic versioning: patch versions for compatible fixes, minor versions for compatible additions, and a new major version for breaking changes. During `0.x` development, document any incompatible change explicitly. The import directory `dashboard_auth_v1` denotes the major interface and hash format family, not the complete component version. A future incompatible major version must use a distinct import directory and document migration, including whether it can read existing password hash files. The hash file's `pbkdf2-sha256-v1` identifier is a separate format version; do not change its meaning when updating the component.

The results processor additionally supports an explicitly configured external component directory via `DASHBOARD_AUTH_DIR`. On a host where applications choose to share a copy, install immutable versioned directories outside the web root and configure each app to select a tested version. Do not overwrite a versioned directory in place. App-local copies remain the default. Support for selecting an external path must be implemented and documented by each other app before using it there. All apps may point to the same password hash file without sharing component code, provided they support its format and have permission to read it.

## Integration contract

The application determines whether a request is for a protected dashboard and then calls `check(environ, password_file)`. The function returns `None` on success, or `(status, headers, body)` on denial, where the status is a WSGI status string, headers are a list of pairs, and body is bytes. A missing or invalid password file returns a configuration error; an absent or incorrect credential returns a Basic challenge. The integrating app must add `Cache-Control: no-store` to all protected responses, including errors and successful responses. It must also fail closed on dashboard requests if the component cannot be loaded while keeping public routes available.

The component does not enforce HTTPS or rate-limit requests. The hosting setup must provide HTTPS, redirect HTTP at the edge, protect backend access, forward the Authorization header, and address throttling. These hosting requirements and Namecheap compatibility still need verification before public use.

Run `python -m dashboard_auth_v1 /path/outside/web-root/password-file` to create or rotate a hash. The command prompts without echoing the password and replaces the file atomically. The invoking account and application process need suitable permissions on the destination and its parent directory. See the application README for deployment and local testing instructions.
