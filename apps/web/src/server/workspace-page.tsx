import { notFound, redirect } from "next/navigation";
import { connection } from "next/server";
import { accountRequired, hasPersonalWorkspace, workspaceIdentity } from "./auth";
import { workspaceMode } from "./workspace";
import type { Desk } from "../desk-routing";
import { Workspace } from "../ui/workspace";

export async function WorkspacePage({ initialDesk }: { initialDesk: Desk }) {
  await connection();
  const mode = workspaceMode();
  if (!accountRequired) {
    if (initialDesk === "settings") notFound();
    return <Workspace initialDesk={initialDesk} mode={mode} demoCredentialLogin={mode === "live"} />;
  }

  const identity = await workspaceIdentity();
  if (identity.status === "unavailable") redirect("/login?issue=unavailable");
  if (identity.status === "denied") redirect("/login?issue=account");
  if (identity.status === "signed-out") redirect("/login");

  const canManageAi = mode === "live" && hasPersonalWorkspace(identity.id);
  if (initialDesk === "settings" && !canManageAi) notFound();
  return <Workspace initialDesk={initialDesk} mode={mode} accountEmail={identity.email} canManageAi={canManageAi} />;
}
