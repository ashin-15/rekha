import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { auth, accountRequired, googleLoginEnabled } from "../../src/server/auth";
import { workspaceMode } from "../../src/server/workspace";
import { EmailAccountForm, GoogleSignIn } from "../../src/ui/account-controls";
import { RekhaMark } from "../../src/ui/rekha-mark";
import styles from "../../src/ui/login.module.css";

export const metadata: Metadata = { title: "Your Rekha account" };

const messages: Record<string, string> = {
  unavailable: "Account sign-in is temporarily unavailable.",
  account: "Use a verified email address from your workspace’s approved domain.",
  callback: "Google sign-in did not complete. Try again.",
};

export default async function Login({ searchParams }: {
  searchParams: Promise<{ issue?: string | string[]; mode?: string | string[] }>;
}) {
  await connection();
  const { issue, mode } = await searchParams;
  const signup = mode === "signup";
  const available = Boolean(auth);
  const message = available
    ? typeof issue === "string" && Object.hasOwn(messages, issue) ? messages[issue] : undefined
    : "Account sign-in is unavailable. Contact your workspace administrator.";

  return (
    <main className={styles.login}>
      <section className={styles.panel} aria-labelledby="account-heading">
        <header className={styles.brand}>
          <RekhaMark />
          <span>Rekha</span>
          <span className={styles.malayalam} lang="ml">രേഖ</span>
        </header>

        <div className={styles.form}>
          <h1 id="account-heading">{signup ? "Create an account" : "Sign in to Rekha"}</h1>
          <p className={styles.intro}>{signup
            ? "Use your email address to create a Rekha account."
            : "Sign in to open your change intelligence workspace."}</p>
          <EmailAccountForm key={`${signup}:${issue ?? ""}`} signup={signup} available={available} message={message} />
          {googleLoginEnabled && (
            <div className={styles.alternative}>
              <span className={styles.separator}>or</span>
              <GoogleSignIn available={available} canChangeAccount={issue === "account"} />
            </div>
          )}
          <p className={styles.switchMode}>
            {signup ? "Already have an account? " : "New to Rekha? "}
            <Link href={signup ? "/login" : "/login?mode=signup"} scroll={false}>
              {signup ? "Sign in" : "Create an account"}
            </Link>
          </p>
          {!accountRequired && workspaceMode() === "mock" && <Link className={styles.demo} href="/">Open mock workspace</Link>}
        </div>

        <footer className={styles.footer}>
          Need help signing in? Contact your workspace administrator.
        </footer>
      </section>

      <div className={styles.art}>
        <div className={styles.caption}>
          <p>Trace the impact<br />before you change it.</p>
          <span>Find the source behind each decision.</span>
        </div>
      </div>
    </main>
  );
}
