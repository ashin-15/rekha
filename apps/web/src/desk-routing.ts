export const deskPaths = {
  overview: "/",
  query: "/ask",
  graph: "/knowledge-graph",
  impact: "/impact-studio",
  findings: "/knowledge-health",
  sources: "/knowledge-hub",
  settings: "/settings",
} as const;

export type Desk = keyof typeof deskPaths;

export function deskFromPath(path: string): Desk | undefined {
  return (Object.keys(deskPaths) as Desk[]).find((desk) => deskPaths[desk] === path);
}
