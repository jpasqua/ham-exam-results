# Proposal: Password protection for app dashboards

## Purpose and scope

Protect the statistics dashboards for Ham Question of the Day (QOTD), Ham Fact of the Day (FOTD), and ExamTools Results Processor with HTTP Basic authentication. Normal app pages, public APIs, and embedded widgets remain accessible without a password.

The statistics are not highly sensitive. The design therefore favors low administration and a single shared credential over individual accounts, a login service, a database, or sessions. This proposal requires password protection for dashboards in all deployments, including self-hosted installations. There is no public-dashboard mode in this design.

This document is a proposal for review; it does not implement or deploy authentication.

## Requirements

- All dashboard views and dashboard-specific data responses require authentication, including dynamically loaded sections and every supported time period.
- Normal app functionality remains public. Authentication must not interfere with report submissions, widgets, question or fact APIs, or static resources used by public pages.
- A single password may protect all three apps on the same server. Password changes should take effect across them without editing each app's configuration or restarting them.
- Store only a salted password hash on the server, in a file outside the web document root and source repositories. Do not log passwords or authorization headers.
- A missing, unreadable, empty, invalid, or unsupported hash file, or a missing or unloadable shared component, must leave dashboards closed and return a useful configuration error. The rest of each app continues to operate.
- Require HTTPS for protected access. Configure the hosting server to redirect HTTP to HTTPS before requests reach the applications, and verify that the applications cannot be accessed through an unprotected public backend.
- Support Namecheap shared hosting and other WSGI-capable hosts. Document configuration, installation, recovery, and testing for each app.
- The shared component and its password-management utility must use only the Python standard library. Do not add third-party dependencies to QOTD, FOTD, or future apps to support authentication.
- Avoid introducing applicant or visitor information into statistics. Authentication must not change the processor's privacy commitments.

## Design choices

### Authentication and user experience

Use HTTP Basic authentication. An unauthenticated dashboard request receives a `401` response with a `WWW-Authenticate` challenge; the browser presents its standard credentials prompt. The shared password is the credential being checked; the username is ignored and the instructions will say to enter any nonempty username for browser compatibility. No individual identities or audit trail are implied.

Basic authentication transmits credentials on authenticated requests, so HTTPS is essential for the entire interaction. Browser caching behavior varies: there is no reliable app-controlled logout. A private browsing session is convenient for testing; closing it normally clears that session's cached credentials.

Return `Cache-Control: no-store` on dashboard responses and authentication errors. Avoid putting credentials in URLs, source code, statistics, or application logs. Verify that server and proxy access/error logs do not record authorization headers.

### Shared WSGI-compatible library

Keep Flask in the results processor. Flask already exposes a WSGI application and provides the existing routing, multipart uploads, request limits, and templates. Replacing it is outside the scope of this work; QOTD and FOTD remain standalone WSGI applications.

Create a small, versioned shared Python authentication component with a WSGI-compatible interface. The apps (whether Flask-based or standalone WSGI apps) each integrate that same component at the point where they dispatch their dashboard and any dashboard-specific data. The app's own route decision determines whether authentication is required; the component handles credential parsing, password-hash verification, and consistent challenge and configuration-error responses.

Integrations must handle a missing component or import failure without preventing the public app from starting. In that case, dashboard requests return a configuration error and never bypass authentication.

The shared component must not depend on an independently duplicated interpretation of `view=stats`. Tests should cover duplicate or unusual query parameters and establish that every response selected as a dashboard by the app requires authentication. Future dashboard endpoints must explicitly use the same protection.

Use Python standard-library password-derivation and verification primitives and an explicitly versioned, documented hash format. The shared component must not require Flask, Werkzeug, or any other third-party package, even though an integrating app may already use them. Use established password-hashing primitives rather than designing a new algorithm, use a cryptographically random salt and constant-time comparison, validate stored parameters and input lengths, and verify algorithm availability and performance cost on Namecheap before finalizing the format. Provide a small standard-library-only utility for generating and safely replacing the hash file. It uses the same documented format and verification rules as the component.

Maintain the canonical component in the results processor repository under `dashboard_auth_v1/`, with its own version number and documented interface. Each application includes a tested, version-pinned copy in its own repository; copying that directory requires no package installation or third-party dependency. An application upgrade deliberately updates its copy and runs its tests. On Namecheap, an operator may instead install versioned shared copies outside the web root and explicitly configure each app to use one; installing a new version must not overwrite a copy in use. Self-hosters can use the bundled copy without a shared path. The distribution and compatibility rules are documented in `dashboard_auth_v1/README.md`.

### Shared password hash

On Namecheap, keep a single hash file in the account's home directory, outside the document root, for example `~/.dashboard_password`. Restrict its permissions to the account owner. All three applications point to that file; the actual path is configurable so other hosts can use their own layout. The application process must be able to read it, and it must not be exposed by the web server or committed to a repository.

Read the file for each protected request so a password change takes effect on the next request in every app using that file. The file contains a complete salted password hash in the chosen supported format, not a plaintext password. Invalid configuration must fail closed. Log a concise configuration error without the hash, password, or request authorization header.

To change the password, use the documented standard-library-only utility. It must prompt without echoing the password or placing it in command arguments or shell history. Write the result to a new owner-only temporary file in the same directory, validate it before replacing the current file, and atomically rename it into place. Do not truncate the live file while generating a replacement. Document exact commands after choosing the hash format and verifying the host. Back up and restore the hash file securely as needed; never paste actual passwords or hashes into public documentation or tickets.

### HTTPS, proxies, and authentication header

Configure the Namecheap HTTPS redirect at the hosting layer for the relevant sites, not solely in application code. Verify HTTPS and redirect behavior on each public domain. An application-side scheme check may be added as defense in depth only after the actual proxy topology is understood; trust forwarded headers only from the configured proxy, never blindly from clients.

Confirm that Namecheap's web server and Passenger pass the `Authorization` header to each WSGI app. If forwarding configuration is needed, document and test it. For other hosts, document equivalent requirements, including HTTPS, trusted proxy configuration, and restricting direct access to the WSGI backend.

For local development only, allow a clearly documented loopback-only HTTP exception, explicitly enabled by the developer and disabled by default. It must be rejected unless the server is bound exclusively to loopback; a client-provided host or forwarding header is not sufficient proof. If the deployment cannot reliably establish the bind address, use local HTTPS instead. This exception must never be enabled on a publicly reachable server.

### Abuse and practical limits

Use a long, unique password generated and stored in a password manager. Investigate available Namecheap request throttling and measure the cost of repeated password verification before deployment. A single shared password and no individual accounts mean that access cannot be revoked for one person without changing the password for everyone. If a suitable reliable throttling mechanism is unavailable, document the remaining risk and resource implications and obtain the operator's decision before enabling the feature on a public host; do not rely on per-process counters as a cross-worker limit.

## Setup and maintenance workflow

### Namecheap, initial setup

1. Install a tested version of the shared component for each app using the documented deployment method.
2. Generate one password hash using the documented standard-library utility. Put it in an owner-only file outside the document root using the safe replacement procedure.
3. Configure each app with the same hash-file path and the shared library's supported settings. Restart apps as required for the code and configuration changes.
4. Configure the hosting-layer HTTPS redirect and check that the Authorization header reaches each application.
5. Test public functionality and protected dashboards for all three apps as described below.

Namecheap's Setup Python App provides environment-variable configuration and an application restart control. The exact shared-component installation and variable names will be finalized and verified during implementation.

### Other servers

Install a compatible version of the shared component, generate a hash with the documented standard-library utility, and configure a readable hash-file path outside the web root. Configure HTTPS, proxy trust, and Authorization-header forwarding for that server. Each installation requires its own configured hash; it may share one file across apps only when those apps run under an account that can read it.

### Routine operations

- **Change password:** safely replace the shared hash file. Each app reads the new hash on its next protected request; users may need to replace browser-cached credentials.
- **Add an app:** install a compatible component version, point it at the hash file, integrate the guard into every dashboard and data route, and run the access checks.
- **Update the shared component:** update and test each app’s pinned copy deliberately. If using shared installed copies, install the new version separately and switch apps only after testing; retain the prior version for rollback while it is still needed.
- **Lost or damaged hash:** generate a new password and hash and replace the file safely. Dashboards remain closed until repaired; public app functionality stays available.
- **Backup:** protect the hash and any deployment configuration. Treat a hash as sensitive configuration even though it is not the plaintext password.

## Verification and acceptance criteria

For every app, test both automated behavior and the deployed hosting path:

1. Public pages, widgets, normal APIs, and report processing work without credentials.
2. Dashboard requests without credentials return a `401` challenge. A wrong password is rejected; the correct password works.
3. Every dashboard period, dynamically loaded section, and dashboard-specific endpoint remains protected, including malformed and duplicate query parameters.
4. Missing, empty, unreadable, malformed, or unsupported hash files, and a missing or unloadable authentication component, keep the dashboard closed without disabling ordinary app use or disclosing sensitive values.
5. The dashboard and authentication responses use `Cache-Control: no-store`; logs contain neither credentials nor hashes.
6. Replacing the hash invalidates the old password and accepts the new one on the next protected request in each app, without a restart. Interrupted replacement leaves the prior hash usable.
7. Public HTTP redirects to HTTPS at the hosting layer; the HTTPS dashboard authenticates successfully without a proxy redirect loop. Confirm that no public backend bypasses HTTPS.
8. Test the Authorization header and verification cost on Namecheap, verify the documented deployment method on another WSGI server or representative local configuration, and test that the development HTTP exception cannot be enabled on a public listener.
9. Run each app's existing relevant tests and add focused authentication and routing tests, including multiprocess deployment assumptions where applicable.

## Remaining implementation and deployment decisions

- Choose and document the standard-library-supported hash format, algorithm, and bounded parameters after verifying compatibility and performance on Namecheap.
- Finalize the versioned component installation path and configuration names after checking the host's capabilities.
- Investigate Namecheap's available throttling controls. If none is suitable, present the residual risk and measured resource cost to the operator for a decision before enabling the feature publicly.

Password-required dashboards, the ignored username and shared password, versioned component copies, and retaining Flask in the results processor are design decisions in this proposal.
