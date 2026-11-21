const paths = {
  search: "M11 11l4 4M12 7.5a4.5 4.5 0 1 1-9 0 4.5 4.5 0 0 1 9 0Z",
  arrow: "M4 9h10m-4-4 4 4-4 4",
  check: "m4 9 3 3 7-7",
} as const;

export function WorkbenchIcon({ name }: { name: keyof typeof paths }) {
  return <svg className="workbench-icon" viewBox="0 0 18 18" aria-hidden="true">
    <path d={paths[name]} />
  </svg>;
}
