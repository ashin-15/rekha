"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import {
  Field, FieldDescription, FieldGroup, FieldLabel, Input, InputGroup, InputGroupAddon, InputGroupInput,
} from "./account-fields";
import styles from "./login.module.css";

async function neonAuthClient() {
  const { createAuthClient } = await import("@neon/auth/next");
  return createAuthClient();
}

function accountErrorMessage(error: unknown, signup: boolean) {
  if (!error || typeof error !== "object") {
    return "Could not reach account sign-in. Check your connection and try again.";
  }
  // Neon can return a Better Auth error or throw a wrapper with the HTTP details.
  const details = "error" in error && error.error && typeof error.error === "object"
    ? error.error
    : error;
  const code = "code" in details ? details.code : undefined;
  const status = "status" in details ? details.status : undefined;
  if (code === "EMAIL_NOT_VERIFIED") {
    return "This workspace requires a verified email address. Contact your workspace administrator.";
  }
  if (status === 429) return "Too many attempts. Wait a moment and try again.";
  if (typeof status !== "number") {
    return "Could not reach account sign-in. Check your connection and try again.";
  }
  if (status >= 500) return "Account sign-in is temporarily unavailable. Try again in a moment.";
  return signup
    ? "Could not create an account. Check your details or sign in if you already have an account."
    : "Could not sign in. Check your email address and password.";
}

export function EmailAccountForm({ signup, available, message }: {
  signup: boolean;
  available: boolean;
  message?: string;
}) {
  const [pending, setPending] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(message);
  const [notice, setNotice] = useState<string>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || !available) return;
    const form = event.currentTarget;
    const fields = new FormData(form);
    const email = String(fields.get("email")).trim();
    const password = String(fields.get("password"));
    setPending(true);
    setError(undefined);
    setNotice(undefined);
    try {
      const client = await neonAuthClient();
      const { data, error: authError } = signup
        ? await client.signUp.email({
          email,
          password,
          name: email.split("@")[0],
          callbackURL: `${window.location.origin}/`,
        })
        : await client.signIn.email({ email, password });
      if (authError) {
        setError(accountErrorMessage(authError, signup));
        return;
      }
      if (signup && !data?.token) {
        form.reset();
        setShowPassword(false);
        setNotice("Account created. Sign in to continue.");
        return;
      }
      window.location.replace("/");
    } catch (error) {
      setError(accountErrorMessage(error, signup));
    } finally {
      setPending(false);
    }
  }

  return (
    <form method="post" onSubmit={submit}>
      <FieldGroup disabled={pending || !available}>
        <Field>
          <FieldLabel htmlFor="account-email">Email address</FieldLabel>
          <Input id="account-email" name="email" type="email" autoComplete="username" spellCheck={false}
            enterKeyHint="next" required />
        </Field>
        <Field>
          <FieldLabel htmlFor="account-password">Password</FieldLabel>
          <InputGroup>
            <InputGroupInput id="account-password" name="password" type={showPassword ? "text" : "password"}
              autoComplete={signup ? "new-password" : "current-password"} enterKeyHint="go"
              aria-describedby={signup ? "password-hint" : undefined} minLength={signup ? 8 : undefined}
              maxLength={128} spellCheck={false} autoCapitalize="none" required />
            <InputGroupAddon>
              <button className={styles.reveal} type="button" aria-controls="account-password"
                aria-label={showPassword ? "Hide password" : "Show password"}
                onClick={() => setShowPassword((shown) => !shown)}>
                {showPassword ? "Hide" : "Show"}
              </button>
            </InputGroupAddon>
          </InputGroup>
          {signup && <FieldDescription id="password-hint">Use at least 8 characters.</FieldDescription>}
        </Field>
        <button className={styles.submit} type="submit">
          {pending ? signup ? "Creating account…" : "Signing in…" : signup ? "Create account" : "Sign in"}
        </button>
      </FieldGroup>
      <div className={styles.feedback}>
        <p role="status">{notice ?? (pending ? "Contacting Neon Auth…" : "")}</p>
        <p role="alert">{error}</p>
      </div>
    </form>
  );
}

export function GoogleSignIn({ available, canChangeAccount }: {
  available: boolean;
  canChangeAccount: boolean;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();

  async function signIn() {
    if (pending || !available) return;
    setPending(true);
    setError(undefined);
    try {
      const client = await neonAuthClient();
      if (canChangeAccount) {
        const { error: signOutError } = await client.signOut();
        if (signOutError) throw signOutError;
      }
      const { data, error: signInError } = await client.signIn.social({
        provider: "google",
        callbackURL: `${window.location.origin}/`,
        errorCallbackURL: `${window.location.origin}/login?issue=callback`,
      });
      if (signInError || !data?.url) throw signInError ?? new Error("Missing authorization URL");
    } catch {
      setError("Google sign-in could not start. Try again in a moment.");
      setPending(false);
    }
  }

  return (
    <>
      <button className={styles.google} type="button" disabled={!available} aria-disabled={pending}
        onClick={signIn}>
        <img src="/google-g.png" alt="" width="18" height="18" />
        Continue with Google
      </button>
      <div className={styles.feedback}>
        <p role="status">{pending ? "Opening Google sign-in…" : ""}</p>
        <p role="alert">{error}</p>
      </div>
    </>
  );
}

export function AccountSignOut({ email }: { email: string }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);

  async function signOut() {
    if (pending) return;
    setPending(true);
    setError(false);
    try {
      const client = await neonAuthClient();
      const { error: signOutError } = await client.signOut();
      if (signOutError) throw signOutError;
      window.location.replace("/login");
    } catch {
      setError(true);
      setPending(false);
    }
  }

  return (
    <>
      <span className={styles.account} title={email}>{email}</span>
      <button type="button" className="disconnect" onClick={signOut} aria-disabled={pending}>
        {pending ? "Signing out…" : "Sign out"}
      </button>
      {error && <span className="error" role="alert">Could not sign out. Try again.</span>}
    </>
  );
}
