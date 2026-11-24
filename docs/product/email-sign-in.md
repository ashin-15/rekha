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
4. For a live workspace, set `AIGNITE_API_BASE_URL` to the private API
   origin. After an account is created, find its user ID in Neon Auth and
   add an entry to the server-only `AIGNITE_NEON_USER_CREDENTIALS` JSON
   object. Use the ID from the intended Auth branch and the issued API
   credential for the authorized persona. Confirm the account owner's
   identity before assigning access. Restart the web process with the
   updated environment. Until then, the account sees a request-access
   message and the proxy denies live data requests.

Example configuration shape with synthetic values

```dotenv
AIGNITE_NEON_USER_CREDENTIALS='{"neon-user-id":"issued-api-credential"}'
```

The proxy uses the Neon user ID to look up the source grant and sends the
issued bearer credential to the API under OpenAPI `0.1.0`. Keep the mapping
and the API origin private. Remove an entry and restart the web process to
revoke that account's source access through Rekha.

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
data for that run. The local browser fixture independently verified the
server-side bearer mapping and denial for a signed-out or unassigned user.
