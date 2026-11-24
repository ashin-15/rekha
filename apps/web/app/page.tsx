import { redirect } from "next/navigation";
import { connection } from "next/server";
import { accountRequired, workspaceCredential, workspaceIdentity } from "../src/server/auth";
import { workspaceMode } from "../src/server/workspace";
import { Workspace } from "../src/ui/workspace";

export default async function Home() {
  await connection();
  const mode = workspaceMode();
  if (!accountRequired) return <Workspace mode={mode} demoCredentialLogin={mode === "live"} />;

  const identity = await workspaceIdentity();
  if (identity.status === "unavailable") redirect("/login?issue=unavailable");
  if (identity.status === "denied") redirect("/login?issue=account");
  if (identity.status === "signed-out") redirect("/login");

  return <Workspace mode={mode} accountEmail={identity.email}
    accessPending={mode === "live" && !workspaceCredential(identity.id)} />;
}
