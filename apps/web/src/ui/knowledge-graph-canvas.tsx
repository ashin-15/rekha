"use client";

import { Background, Controls, MarkerType, ReactFlow } from "@xyflow/react";
import type { Edge, Node, ReactFlowInstance } from "@xyflow/react";
import { useEffect, useRef, useState } from "react";
import "@xyflow/react/dist/style.css";
import type { Graph } from "../contract";

export default function KnowledgeGraphCanvas({ graph, edges, explore }: {
  graph: Graph;
  edges: Graph["edges"];
  explore: (id: string) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const [instance, setInstance] = useState<ReactFlowInstance | null>(null);
  useEffect(() => {
    if (!instance || !container.current) return;
    const observer = new ResizeObserver(() => {
      void instance.fitView({ padding: .2, maxZoom: 1 });
    });
    observer.observe(container.current);
    return () => observer.disconnect();
  }, [instance]);
  const adjacency = new Map(graph.entities.map(({ id }) => [id, new Set<string>()]));
  for (const { from_entity_id, to_entity_id } of graph.edges) {
    adjacency.get(from_entity_id)?.add(to_entity_id);
    adjacency.get(to_entity_id)?.add(from_entity_id);
  }
  const depth = new Map([[graph.root_entity_id, 0]]);
  const frontier = [graph.root_entity_id];
  for (const id of frontier) {
    const nextDepth = (depth.get(id) ?? 0) + 1;
    for (const peer of adjacency.get(id) ?? []) {
      if (depth.has(peer)) continue;
      depth.set(peer, nextDepth);
      frontier.push(peer);
    }
  }
  const columns = new Map<number, Graph["entities"]>();
  const disconnectedColumn = Math.max(...depth.values()) + 1;
  for (const entity of graph.entities) {
    const column = depth.get(entity.id) ?? disconnectedColumn;
    const items = columns.get(column) ?? [];
    items.push(entity);
    columns.set(column, items);
  }
  const nodes: Node[] = Array.from(columns).flatMap(([column, entities]) =>
    entities.map(({ id, name }, index) => ({
      id,
      data: { label: name },
      position: { x: column * 250, y: (index - (entities.length - 1) / 2) * 78 },
      className: id === graph.root_entity_id ? "graph-root" : undefined,
    })),
  );
  const links: Edge[] = edges.map((edge) => ({
    id: edge.id,
    source: edge.from_entity_id,
    target: edge.to_entity_id,
    label: edge.relation.replaceAll("_", " "),
    markerEnd: { type: MarkerType.ArrowClosed },
  }));

  return (
    <div className="knowledge-canvas" ref={container}>
      <ReactFlow
        nodes={nodes}
        edges={links}
        fitView
        fitViewOptions={{ padding: .2, maxZoom: 1 }}
        onInit={setInstance}
        nodesDraggable={false}
        nodesConnectable={false}
        onSelectionChange={({ nodes: selected }) => {
          const node = selected[0];
          if (node && node.id !== graph.root_entity_id) explore(node.id);
        }}
      >
        <Background />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
