import { redirect } from "next/navigation";
import { connection } from "next/server";
import { googleLoginEnabled, workspaceIdentity } from "../src/server/auth";
import { workspaceMode } from "../src/server/workspace";
import { Workspace } from "../src/ui/workspace";

export default async function Home() {
  await connection();
  if (!googleLoginEnabled) return <Workspace mode={workspaceMode()} />;

  const identity = await workspaceIdentity();
  if (identity.status === "unavailable") redirect("/login?issue=unavailable");
  if (identity.status === "denied") redirect("/login?issue=account");
  if (identity.status === "signed-out") redirect("/login");

  return <Workspace mode={workspaceMode()} accountEmail={identity.email} />;
}
