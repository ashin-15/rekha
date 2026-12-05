"use client";

import { Button } from "@/components/ui/button";

import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";
import type { EntityPage, Graph } from "../contract";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";
import type { CitationTarget } from "./evidence-dialog";

const GraphCanvas = dynamic(() => import("./knowledge-graph-canvas"), {
  ssr: false,
  loading: () => <p role="status">Loading graph canvas…</p>,
});

export function KnowledgeGraph({ credential, open }: {
  credential?: string;
  open: (target: CitationTarget, trigger: HTMLButtonElement) => void;
}) {
  const [entities, setEntities] = useState<EntityPage["items"]>();
  const [graph, setGraph] = useState<Graph>();
  const [expanded, setExpanded] = useState<string[]>([]);
  const [selected, setSelected] = useState<string>();
  const [filter, setFilter] = useState("");
  const [starterAttempt, setStarterAttempt] = useState(0);
  const [searched, setSearched] = useState(false);
  const initialRequest = useRef<AbortController | null>(null);
  const retry = useRef<() => void>(() => {});
  const [scope, setScope] = useState("");
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState("");
  const { start } = useLatestRequest();

  useEffect(() => {
    const controller = new AbortController();
    initialRequest.current = controller;
    setPending(true);
    setFailure("");
    retry.current = () => setStarterAttempt((attempt) => attempt + 1);
    void workspaceRequest<EntityPage>("entities?limit=4", credential, controller.signal)
      .then((page) => {
        if (!controller.signal.aborted) {
          setEntities(page.items.slice(0, 4));
          setSearched(false);
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setFailure(errorMessage(error));
      })
      .finally(() => {
        if (!controller.signal.aborted) setPending(false);
      });
    return () => controller.abort();
  }, [credential, starterAttempt]);

  async function load(operation: (signal: AbortSignal) => Promise<void>) {
    initialRequest.current?.abort();
    const signal = start();
    retry.current = () => { void load(operation); };
    setPending(true);
    setFailure("");
    try {
      await operation(signal);
    } catch (error) {
      if (!signal.aborted) setFailure(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const query = String(new FormData(event.currentTarget).get("entity") ?? "").trim();
    if (!query) return;
    void load(async (signal) => {
      const page = await workspaceRequest<EntityPage>(
        `entities?query=${encodeURIComponent(query)}&limit=20`, credential, signal,
      );
      if (!signal.aborted) {
        setEntities(page.items);
        setSearched(true);
        setGraph(undefined);
        setExpanded([]);
        setSelected(undefined);
        setFilter("");
        setScope("");
      }
    });
  }

  function explore(id: string, reset = false) {
    setSelected(id);
    if (!reset && expanded.includes(id)) return;
    if (reset) {
      setGraph(undefined);
      setExpanded([]);
    }
    const roots = reset ? [id] : [...expanded, id];
    if (roots.length > 8) {
      setFailure("This view shows up to 8 expanded neighborhoods. Find a new entity to start another view.");
      return;
    }

    void load(async (signal) => {
      // Refresh the existing neighborhoods before combining them with new
      // results so a revoked relationship cannot survive an expansion.
      const neighborhoods = await Promise.allSettled(roots.map((root) =>
        workspaceRequest<Graph>(`entities/${encodeURIComponent(root)}/graph?depth=1`, credential, signal)
      ));
      if (signal.aborted) return;
      const first = neighborhoods[0];
      if (first.status === "rejected") {
        setGraph(undefined);
        setExpanded([]);
        throw first.reason;
      }
      const visible = neighborhoods.flatMap((item) => item.status === "fulfilled" ? [item.value] : []);
      const nodes = new Map(visible.flatMap((result) => result.entities.map((node) => [node.id, node] as const)));
      const edges = new Map(visible.flatMap((result) => result.edges.map((edge) => [edge.id, edge] as const)));
      setGraph({
        ...first.value,
        entities: [...nodes.values()],
        edges: [...edges.values()],
        limits: {
          ...first.value.limits,
          truncated: visible.some((result) => result.limits.truncated),
        },
      });
      setExpanded(visible.map((result) => result.root_entity_id));
      if (reset) {
        setFilter("");
        setScope("");
      }
      const latest = neighborhoods.at(-1);
      if (latest?.status === "rejected") throw latest.reason;
    });
  }

  const names = new Map(graph?.entities.map(({ id, name }) => [id, name]));
  const selectedEntity = graph?.entities.find(({ id }) => id === selected);
  const relations = [...new Set(graph?.edges.map(({ relation }) => relation))];

  const scopes = [...new Set(graph?.edges.flatMap(({ scope }) => scope.environment ? [scope.environment] : []))];
  const edges = graph?.edges.filter((edge) =>
    (!filter || edge.relation === filter) && (!scope || edge.scope.environment === scope),
  ) ?? [];

  return (
    <section className="knowledge-graph">
      <div className="graph-stage">
        {graph ? <GraphCanvas key={graph.root_entity_id} graph={graph} edges={edges} explore={explore} /> : (
          <div className="graph-empty">
            <p>Choose an entity to explore its relationships.</p>
          </div>
        )}
        <div className="graph-search">
          <form className="query-entry" onSubmit={search}>
            <div className="query-field">
              <label htmlFor="graph-entity">Find an entity</label>
              <input id="graph-entity" name="entity" type="text" maxLength={120} required />
            </div>
            <Button type="submit">Find entities</Button>
          </form>
          {pending && <p role="status">Loading graph data…</p>}
          {failure && <div><p role="alert" className="error">{failure}</p>
            <button type="button" className="brief-link" onClick={() => retry.current()}>Retry graph data</button>
          </div>}
          {entities && !entities.length && !pending && <p>{searched ? "No matching entities." : "No entities are visible in this workspace. Import sources to get started."}</p>}
          {!!entities?.length && (
            <ul className="graph-choices graph-starters" aria-label={searched ? "Matching entities" : "Starter entities"}>
              {entities.map(({ id, name, environment }) => (
                <li key={id}>
                  <button type="button" title={environment ? `${name} · ${environment}` : name} onClick={() => explore(id, true)}>{name}</button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
      {graph && (
        <section aria-label="Entity relationships" className="graph-details">
          <details>
            <summary>Filters and relationship evidence</summary>
            <h2>{names.get(graph.root_entity_id) ?? "Entity"} relationships</h2>
            {graph.limits.truncated && <p className="hint">The graph reached a result limit. Explore individual neighbors to see more.</p>}
            {selectedEntity && (
              <p className="muted" aria-live="polite">
                Selected: {selectedEntity.name} · {selectedEntity.kind}
                {selectedEntity.environment && ` · ${selectedEntity.environment}`}
              </p>
            )}
            <label htmlFor="graph-relation">Relationship</label>
            <select id="graph-relation" value={filter} onChange={(event) => setFilter(event.target.value)}>
              <option value="">All relationships</option>
              {relations.map((relation) => <option key={relation} value={relation}>{relation.replaceAll("_", " ")}</option>)}
            </select>
            <label htmlFor="graph-scope">Environment</label>
            <select id="graph-scope" value={scope} onChange={(event) => setScope(event.target.value)}>
              <option value="">All environments</option>
              {scopes.map((item) => <option key={item} value={item}>{item}</option>)}
            </select>

            {!edges.length && <p>No visible relationships match these filters.</p>}
            <ul className="graph-choices">
              {edges.map((edge) => (
                <li key={edge.id}>
                  <button className="brief-link" type="button" aria-label={`Explore ${names.get(edge.from_entity_id) ?? "entity"}`} onClick={() => explore(edge.from_entity_id)}>
                    {names.get(edge.from_entity_id) ?? "Entity"}
                  </button>
                  {" "}{edge.relation.replaceAll("_", " ")}{" "}
                  <button className="brief-link" type="button" aria-label={`Explore ${names.get(edge.to_entity_id) ?? "entity"}`} onClick={() => explore(edge.to_entity_id)}>
                    {names.get(edge.to_entity_id) ?? "Entity"}
                  </button>
                  {edge.scope.environment && <span className="muted"> · {edge.scope.environment}</span>}
                  <div className="claim-citations">
                    {edge.evidence_ids.map((id, index) => (
                      <button key={id} className="citation" type="button" onClick={(event) => open({ id }, event.currentTarget)}>
                        Open relationship evidence{edge.evidence_ids.length > 1 ? ` ${index + 1}` : ""}
                      </button>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          </details>
        </section>
      )}
    </section>
  );
}
