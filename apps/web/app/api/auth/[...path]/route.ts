import { auth, googleLoginEnabled } from "../../../../src/server/auth";
import { errorResponse } from "../../../../src/server/workspace";

type Context = { params: Promise<{ path: string[] }> };

const handler = auth?.handler();

export async function GET(request: Request, context: Context) {
  const path = (await context.params).path.join("/");
  if (path !== "get-session") return errorResponse(404, "The requested resource was not found.");
  if (!handler) return errorResponse(503, "Account sign-in is unavailable.");
  return handler.GET(request, context);
}

export async function POST(request: Request, context: Context) {
  const path = (await context.params).path.join("/");
  if (path !== "sign-in/email" && path !== "sign-up/email" && path !== "sign-out"
    && !(googleLoginEnabled && path === "sign-in/social")) {
    return errorResponse(404, "The requested resource was not found.");
  }
  if (!handler) return errorResponse(503, "Account sign-in is unavailable.");
  if (path === "sign-in/social") {
    let body: { provider?: unknown } | null;
    try {
      body = await request.clone().json();
    } catch {
      return errorResponse(400, "The sign-in request could not be read.");
    }
    if (body?.provider !== "google") return errorResponse(400, "Use Google to sign in.");
  }
  return handler.POST(request, context);
}
