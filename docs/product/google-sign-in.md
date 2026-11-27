# Google sign-in for Rekha

Rekha can offer Google alongside [email signup and sign-in](email-sign-in.md).
The web app checks the session before opening the workbench and on each
request to `/api/workspace/*`. Both sign-in methods open a
personal workspace for each Neon account.

## Local and company setup

1. Enable Managed Better Auth on a Neon development branch. Neon provides
   shared Google OAuth credentials for development. Add the exact local origin
   you will use, such as `http://localhost:3000`, in Auth's trusted domains.
   Use an Auth branch dedicated to this app and enable Google as a provider.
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
   checks the domain and requires a verified email when a domain is set. This email check is additional to the
   Google Workspace organization policy.
3. For company use, create an OAuth web client in the company's Google Cloud
   project with an **Internal** audience. Register the callback from the Neon
   Google provider configuration, which has the shape
   `{NEON_AUTH_BASE_URL}/callback/google`. Set the client ID and secret on
   the Neon branch. Add the deployed HTTPS workbench origin under Neon's
   trusted domains.
4. Run `npm --prefix apps/web run dev` and open `/`. For a sign-in rehearsal
   with synthetic sources, set `AIGNITE_MODE=mock` on that command. Set
   `AIGNITE_GOOGLE_LOGIN=1` to show Google as an additional sign-in option.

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
- In live mode, configure the shared server signing secret as described in
  the [email signup guide](email-sign-in.md). Sign in, import a synthetic
  document in **Knowledge Hub**, then retrieve it in **Ask Rekha** after indexing.
  Confirm a second account cannot read the first account's sources.
- Select **Sign out**, revisit `/`, and repeat the signed-out API check.

Keep the FastAPI origin private when using the Next.js proxy as the
user-facing entry point.

## Current verification

Chromium reached Google’s real authorization page from a local Rekha
preview using Neon’s shared development Google provider.
A work-account consent and callback still need to be verified against the
company's own OAuth client.
