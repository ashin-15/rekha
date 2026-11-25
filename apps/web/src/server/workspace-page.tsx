import { redirect } from "next/navigation";
import { connection } from "next/server";
import { accountRequired, workspaceIdentity } from "./auth";
import { workspaceMode } from "./workspace";
import type { Desk } from "../desk-routing";
import { Workspace } from "../ui/workspace";

export async function WorkspacePage({ initialDesk }: { initialDesk: Desk }) {
  await connection();
  const mode = workspaceMode();
  if (!accountRequired) return <Workspace initialDesk={initialDesk} mode={mode} demoCredentialLogin={mode === "live"} />;

  const identity = await workspaceIdentity();
  if (identity.status === "unavailable") redirect("/login?issue=unavailable");
  if (identity.status === "denied") redirect("/login?issue=account");
  if (identity.status === "signed-out") redirect("/login");

  return <Workspace initialDesk={initialDesk} mode={mode} accountEmail={identity.email} />;
}
