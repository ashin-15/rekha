"use client";

import { useState } from "react";
import styles from "./login.module.css";

async function googleAuthClient() {
  const { createAuthClient } = await import("@neon/auth/next");
  return createAuthClient();
}

export function GoogleSignIn({ available, message, canChangeAccount }: {
  available: boolean;
  message?: string;
  canChangeAccount: boolean;
}) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(message);

  async function signIn() {
    if (pending || !available) return;
    setPending(true);
    setError(undefined);
    try {
      const client = await googleAuthClient();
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

export function GoogleSignOut({ email }: { email: string }) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState(false);

  async function signOut() {
    if (pending) return;
    setPending(true);
    setError(false);
    try {
      const client = await googleAuthClient();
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
