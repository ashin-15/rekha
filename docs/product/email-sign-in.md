# Email signup and sign-in

Rekha uses Neon Managed Better Auth for email and password signup, sign-in,
and sign-out. The browser opens `/login` from a signed-out workspace.

1. Enable Managed Better Auth on the intended Neon branch. Under Auth
   configuration, enable email and password sign-in and allow signup. Turn
   off required email verification and verification emails at signup and
   sign-in. Leave `AIGNITE_GOOGLE_EMAIL_DOMAIN` empty for this flow.
2. Set `NEON_AUTH_BASE_URL` to the branch's complete Auth URL and
   `NEON_AUTH_COOKIE_SECRET` to the output of `openssl rand -base64 32`.
   Set both in ignored `apps/web/.env.local` or the hosting secret store.
   Register the app's exact origin as trusted in Neon Auth.
3. Start the web app with `npm --prefix apps/web run dev`, then open
   `http://localhost:3000` and select **Create an account**. Set
   `AIGNITE_MODE=mock` to try the account flow with synthetic sources.
4. For live use, set `AIGNITE_API_BASE_URL` to the private API origin.
   Generate a separate secret with `openssl rand -base64 32` and set it as
   `AIGNITE_WORKSPACE_SIGNING_SECRET` in both the web and API processes.
   Restart both processes with the matching setting. After signup or sign-in,
   an account opens its own workspace and can upload and search its sources.

The proxy signs a short-lived credential for the authenticated Neon account.
The FastAPI service verifies the signature and scopes its existing OpenAPI
`0.1.0` operations to that workspace. The workspace namespace is based on
the Auth branch URL and the Neon user ID. Keep the same Auth URL for accounts
that already have sources. Signing key rotation changes the credentials used
between services while preserving workspace identities.

The optional server-side map `AIGNITE_NEON_USER_CREDENTIALS` preserves
existing demo assignments. Use it only when deliberately granting an account
access to the shared demo workspace.

For local synthetic API rehearsals that use preissued personas, start live
mode with `AIGNITE_DEMO_CREDENTIAL_LOGIN=1` and omit Neon Auth settings.
The browser then offers the credential form used by the scripted demos.

[Neon Next.js guide](https://neon.com/docs/auth/quick-start/nextjs-api-only) ·
[Browser acceptance](../../tests/e2e/README.md#rekha-email-sign-in)

## Verification

Chromium exercised signup, an invalid password, password sign-in, session
restoration, and sign-out against the temporary `aignite-google-login-smoke`
Neon Auth branch on November 24, 2026. Signup opened a session with an
unverified email and no verification step. The workspace used synthetic
data for that run. The browser fixture also covers signup for a new personal workspace and
continues to exercise explicit demo assignments. The API suite checks that
two accounts can index and search their own sources and cannot access one
another’s citations or jobs.
