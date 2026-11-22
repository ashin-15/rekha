import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { auth, googleLoginEnabled } from "../../src/server/auth";
import { workspaceMode } from "../../src/server/workspace";
import { GoogleSignIn } from "../../src/ui/google-auth-controls";
import { RekhaMark } from "../../src/ui/rekha-mark";
import styles from "../../src/ui/login.module.css";

export const metadata: Metadata = { title: "Sign in to Rekha" };

const messages: Record<string, string> = {
  unavailable: "Google sign-in is temporarily unavailable.",
  account: "This account cannot access Rekha. Try your company account.",
  callback: "Google sign-in did not complete. Try again.",
};

export default async function Login({ searchParams }: {
  searchParams: Promise<{ issue?: string | string[] }>;
}) {
  await connection();
  const { issue } = await searchParams;
  const available = Boolean(auth);
  const message = available
    ? typeof issue === "string" && Object.hasOwn(messages, issue) ? messages[issue] : undefined
    : "Google sign-in has not been configured for this workspace.";

  return (
    <main className={styles.login}>
      <div className={styles.panel}>
        <header className={styles.brand}>
          <RekhaMark />
          <span>Rekha</span>
          <span className={styles.malayalam} lang="ml">രേഖ</span>
        </header>

        <div className={styles.form}>
          <h1>Sign in to Rekha</h1>
          <p className={styles.intro}>Use your work Google account to access your workspace.</p>
          <GoogleSignIn available={available} message={message} canChangeAccount={issue === "account"} />
          {!googleLoginEnabled && workspaceMode() === "mock" && <Link className={styles.demo} href="/">Open mock workspace</Link>}
        </div>

        <footer className={styles.footer}>
          Need access? Contact your workspace administrator.
        </footer>
      </div>

      <div className={styles.art}>
        <div className={styles.caption}>
          <p>Trace the impact<br />before you change it.</p>
          <span>Find the source behind each decision.</span>
        </div>
      </div>
    </main>
  );
}
