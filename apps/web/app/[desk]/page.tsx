import { notFound } from "next/navigation";
import { deskFromPath } from "../../src/desk-routing";
import { WorkspacePage } from "../../src/server/workspace-page";

export default async function DeskPage({ params }: { params: Promise<{ desk: string }> }) {
  const desk = deskFromPath(`/${(await params).desk}`);
  if (!desk) notFound();
  return <WorkspacePage initialDesk={desk} />;
}
