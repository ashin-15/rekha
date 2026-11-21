import { useId } from "react";
import type { ImpactAnalysis } from "../contract";

function graphLayout(paths: ImpactAnalysis["paths"]) {
  if (paths.length > 24) return;
  const layers = new Map<number, Set<string>>();
  for (const path of paths) {
    path.entity_ids.forEach((id, hop) => {
      const layer = layers.get(hop) ?? new Set<string>();
      layer.add(id);
      layers.set(hop, layer);
    });
  }
  const rows = Math.max(0, ...Array.from(layers.values(), (layer) => layer.size));
  if (rows > 5 || layers.size > 4 || layers.size === 0) return;

  const column = 1000 / layers.size;
  const positions = Array.from(layers, ([hop, layer]) => new Map(
    Array.from(layer, (id, row) => [id, {
      id, hop, x: (hop + .5) * column, y: (row + .5) * 1000 / layer.size,
    }]),
  ));
  const nodes = positions.flatMap((layer) => Array.from(layer.values()));
  const links = new Map<string, { x1: number; y1: number; x2: number; y2: number; hop: number }>();
  for (const path of paths) {
    path.edge_ids.forEach((edge, hop) => {
      const from = positions[hop]?.get(path.entity_ids[hop]);
      const to = positions[hop + 1]?.get(path.entity_ids[hop + 1]);
      if (!from || !to) return;
      links.set(JSON.stringify([hop, edge]), {
        x1: from.x + column * .38, y1: from.y,
        x2: to.x - column * .38 - 8, y2: to.y, hop: hop + 1,
      });
    });
  }
  return { column, nodes, links, rows };
}

export function ImpactGraph({ paths, names, selected, select }: {
  paths: ImpactAnalysis["paths"];
  names: ReadonlyMap<string, string>;
  selected?: string;
  select: (entity: string) => void;
}) {
  const id = useId();
  const layout = graphLayout(paths);
  if (!layout) return <p className="hint">Use the path list to inspect this larger result.</p>;
  const height = Math.max(190, layout.rows * 80);

  return (
    <figure className="impact-graph">
      <figcaption>
        <strong>Dependency graph</strong>
        <span className="graph-edge-badge">Evidence hop</span>
        <span className="graph-key"><i className="direct" /> Changed or direct <i /> Indirect</span>
      </figcaption>
      <div className="graph-canvas" style={{ minHeight: height }}>
        <svg className="graph-grid" aria-hidden="true">
          <defs>
            <pattern id={id + "-dots"} width="13" height="13" patternUnits="userSpaceOnUse">
              <circle cx="2" cy="2" r="1" />
            </pattern>
          </defs>
          <rect width="100%" height="100%" fill={`url(#${id}-dots)`} />
        </svg>
        <svg viewBox={`0 0 1000 ${height}`} preserveAspectRatio="none" aria-hidden="true">
          <defs>
            <marker id={id + "-arrow"} viewBox="0 0 8 8" refX="7" refY="4"
              markerWidth="7" markerHeight="7" orient="auto">
              <path d="M0 0L8 4L0 8Z" fill="context-stroke" />
            </marker>
          </defs>
          {Array.from(layout.links, ([key, { x1, y1, x2, y2, hop }]) => {
            const midpoint = (x1 + x2) / 2;
            const start = y1 * height / 1000;
            const end = y2 * height / 1000;
            return <path key={key} className={hop === 1 ? "direct" : undefined}
              d={`M ${x1} ${start} C ${midpoint} ${start}, ${midpoint} ${end}, ${x2} ${end}`}
              markerEnd={`url(#${id}-arrow)`} vectorEffect="non-scaling-stroke" />;
          })}
        </svg>
        {layout.nodes.map(({ id: entity, hop, x, y }) => (
          <button key={JSON.stringify([hop, entity])} type="button" className="graph-node"
            data-hop={hop} aria-pressed={selected === entity}
            style={{ left: `${x / 10}%`, top: `${y / 10}%`, width: `${layout.column * .076}%` }}
            onClick={() => select(entity)}>
            <span>{hop === 0 ? "Changed entity" : hop === 1 ? "Direct · Hop 1" : `Indirect · Hop ${hop}`}</span>
            <strong title={names.get(entity)}>{names.get(entity) ?? "Unavailable entity"}</strong>
          </button>
        ))}
      </div>
    </figure>
  );
}
