import { createNeonAuth } from "@neon/auth/next/server";

export const googleLoginEnabled = process.env.AIGNITE_GOOGLE_LOGIN === "1";

const baseUrl = process.env.NEON_AUTH_BASE_URL?.trim();
const secret = process.env.NEON_AUTH_COOKIE_SECRET;
const emailDomain = process.env.AIGNITE_GOOGLE_EMAIL_DOMAIN?.trim().toLowerCase();

export const auth = googleLoginEnabled && baseUrl && secret && secret.length >= 32
  ? createNeonAuth({ baseUrl, cookies: { secret, sessionDataTtl: 60 } })
  : null;

export async function workspaceIdentity() {
  if (!auth) return { status: "unavailable" } as const;
  try {
    const { data, error } = await auth.getSession();
    if (error) return { status: "unavailable" } as const;
    if (!data?.user) return { status: "signed-out" } as const;
    const { email, emailVerified } = data.user;
    if (!emailVerified || (emailDomain && email.split("@")[1]?.toLowerCase() !== emailDomain)) {
      return { status: "denied" } as const;
    }
    return { status: "allowed", email } as const;
  } catch {
    return { status: "unavailable" } as const;
  }
}
