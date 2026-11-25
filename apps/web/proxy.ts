import { NextResponse, type NextRequest } from "next/server";
import { auth } from "./src/server/auth";

const protect = auth?.middleware({ loginUrl: "/login" });

export function proxy(request: NextRequest) {
  return protect ? protect(request) : NextResponse.next();
}

// The SDK completes the OAuth verifier exchange on the workspace return URL.
export const config = { matcher: ["/", "/ask", "/knowledge-graph", "/impact-studio", "/knowledge-health", "/knowledge-hub"] };
