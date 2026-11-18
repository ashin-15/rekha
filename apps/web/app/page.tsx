import { connection } from "next/server";
import { workspaceMode } from "../src/server/workspace";
import { Workspace } from "../src/ui/workspace";

export default async function Home() {
  await connection();
  return <Workspace mode={workspaceMode()} />;
}
