import { createHash, createHmac } from "node:crypto";
import { createNeonAuth } from "@neon/auth/next/server";
import { CREDENTIAL_PATTERN } from "../contract";
import { workspaceMode } from "./workspace";

export const googleLoginEnabled = process.env.AIGNITE_GOOGLE_LOGIN === "1";

const baseUrl = process.env.NEON_AUTH_BASE_URL?.trim();
const secret = process.env.NEON_AUTH_COOKIE_SECRET;
const workspaceSigningSecret = process.env.AIGNITE_WORKSPACE_SIGNING_SECRET ?? "";
const emailDomain = process.env.AIGNITE_GOOGLE_EMAIL_DOMAIN?.trim().toLowerCase();

export const auth = baseUrl && secret && secret.length >= 32
  ? createNeonAuth({ baseUrl, cookies: { secret, sessionDataTtl: 60 } })
  : null;

const authConfigured = Boolean(baseUrl || secret || googleLoginEnabled);
export const demoCredentialLogin = !authConfigured && process.env.AIGNITE_DEMO_CREDENTIAL_LOGIN === "1";
export const accountRequired = authConfigured || (workspaceMode() === "live" && !demoCredentialLogin);

export async function workspaceIdentity() {
  if (!auth) return { status: "unavailable" } as const;
  try {
    const { data, error } = await auth.getSession();
    if (error) return { status: "unavailable" } as const;
    if (!data?.user) return { status: "signed-out" } as const;
    const { id, email, emailVerified } = data.user;
    if (emailDomain && (!emailVerified || email.split("@")[1]?.toLowerCase() !== emailDomain)) {
      return { status: "denied" } as const;
    }
    return { status: "allowed", id, email } as const;
  } catch {
    return { status: "unavailable" } as const;
  }
}

export function hasPersonalWorkspace(userId: string): boolean {
  return Boolean(baseUrl && Buffer.byteLength(workspaceSigningSecret) >= 32 && !assignedCredential(userId));
}

export function workspaceCredential(userId: string): string | undefined {
  const assigned = assignedCredential(userId);
  if (assigned) return assigned;
  if (!baseUrl || Buffer.byteLength(workspaceSigningSecret) < 32) return;

  const namespace = createHash("sha256")
    .update(JSON.stringify([baseUrl.replace(/\/+$/, ""), userId]))
    .digest("hex");
  const expiry = Math.floor(Date.now() / 1000) + 60;
  const payload = `workspace-v1.${namespace}.${expiry}`;
  const signature = createHmac("sha256", workspaceSigningSecret).update(payload).digest("hex");
  return `${payload}.${signature}`;
}

function assignedCredential(userId: string): string | undefined {
  try {
    const grants: unknown = JSON.parse(process.env.AIGNITE_NEON_USER_CREDENTIALS ?? "{}");
    if (!grants || typeof grants !== "object" || Array.isArray(grants) || !Object.hasOwn(grants, userId)) return;
    const credential: unknown = Reflect.get(grants, userId);
    if (typeof credential === "string" && CREDENTIAL_PATTERN.test(credential)) return credential;
  } catch {
    return;
  }
}
