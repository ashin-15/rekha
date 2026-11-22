# Google sign-in for Rekha

Rekha uses Neon Managed Better Auth for Google sign-in. The web app checks
the session before opening the workbench and on each request to
`/api/workspace/*`. OpenAPI 0.1.0 still requires an issued API credential
for live source access. The FastAPI service decides which sources a
credential can read, import, or delete.

## Local and company setup

1. Enable Managed Better Auth on a Neon development branch. Neon provides
   shared Google OAuth credentials for development. Add the exact local origin
   you will use, such as `http://localhost:3000`, in Auth's trusted domains.
   Use an Auth branch dedicated to this app with Google as the only sign-in
   provider and password sign-in disabled.
2. Set the following in ignored `apps/web/.env.local` or provide them to
   the web process through its secret store. Generate the cookie secret with
   `openssl rand -base64 32`. Use the branch's **Auth URL**, including its
   path.

   ```dotenv
   AIGNITE_GOOGLE_LOGIN=1
   NEON_AUTH_BASE_URL=https://example.neonauth.region.aws.neon.tech/neondb/auth
   NEON_AUTH_COOKIE_SECRET=
   AIGNITE_GOOGLE_EMAIL_DOMAIN=
   ```

   Fill in the generated secret. For one company email domain, set
   `AIGNITE_GOOGLE_EMAIL_DOMAIN` to that exact domain, without `@`. Rekha
   checks the domain on the server after validating the session and requires a
   verified email in either case. This email check is additional to the
   Google Workspace organization policy.
3. For company use, create an OAuth web client in the company's Google Cloud
   project with an **Internal** audience. Register the callback from the Neon
   Google provider configuration, which has the shape
   `{NEON_AUTH_BASE_URL}/callback/google`. Set the client ID and secret on
   the Neon branch. Add the deployed HTTPS workbench origin under Neon's
   trusted domains.
4. Run `npm --prefix apps/web run dev` and open `/`. For a sign-in rehearsal
   with synthetic sources, set `AIGNITE_MODE=mock` on that command. Omitting
   `AIGNITE_GOOGLE_LOGIN=1` keeps the existing credential and mock flows
   available and exposes the design preview at `/login`.

[Neon Next.js guide](https://neon.com/docs/auth/quick-start/nextjs-api-only) ·
[Neon OAuth setup](https://neon.com/docs/auth/guides/setup-oauth) ·
[Google OAuth app audiences](https://developers.google.com/identity/protocols/oauth2/production-readiness/overview)

## Browser acceptance

- Open `/` in a clean browser profile with Google login enabled. Check the
  redirect to `/login` and verify that the sign-in button works by keyboard.
- Confirm that a direct GET to `/api/workspace/entities` returns 401 before
  sign-in. If login is explicitly enabled but its configuration is missing,
  expect 503 from the route and a configuration message on the sign-in page.
- Select **Continue with Google** and complete consent with an approved work
  identity. Confirm that the workspace opens and the session survives reload.
  If a company domain is configured, try an account outside it and confirm
  that the workspace and proxy deny access.
- In live mode, connect with an issued credential. Open **Sources**, import
  a synthetic document, observe indexing finish, and retrieve it under
  **Query**. Confirm that Google sign-in alone still yields 401 for a live
  workspace request without an API credential.
- Select **Sign out**, revisit `/`, and repeat the signed-out API check.

Google identity-to-source grant mapping and Google Drive ingestion are
separate follow-up work. Continue to keep the FastAPI origin private when
using the Next.js proxy as the user-facing entry point.

## Current verification

The temporary `aignite-google-login-smoke` branch uses Neon's shared
development Google provider. Email and password sign-in is disabled on that
branch. Chromium reached Google's real authorization page from the local
Rekha preview. The test branch is scheduled to expire on November 29, 2026.
A work-account consent and callback still need to be verified against the
company's own OAuth client.
