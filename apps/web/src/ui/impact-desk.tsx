"use client";

import { useState } from "react";
import type { FormEvent } from "react";
import example from "../../../../packages/contracts/examples/0.1.0/analyzeImpact-request-ok.json";
import entityExample from "../../../../packages/contracts/examples/0.1.0/listEntities-response-ok.json";
import { ID_PATTERN } from "../contract";
import type { EntityPage, ImpactAnalysis, RequestBody } from "../contract";
import { WorkbenchIcon } from "./workbench-icon";
import { errorMessage, useLatestRequest, workspaceRequest } from "./api";
import type { CitationTarget } from "./evidence-dialog";
import { ImpactGraph } from "./impact-graph";

type ImpactRequest = RequestBody<"analyzeImpact">;
type Entity = EntityPage["items"][number];
type ImpactResult = { analysis: ImpactAnalysis; change: string };
type OpenCitation = (target: CitationTarget, trigger: HTMLButtonElement) => void;

const mockEntities = entityExample as EntityPage;

const cutoffLabels: Record<ImpactAnalysis["limits"]["cutoff_reasons"][number], string> = {
  depth: "hop limit",
  node_limit: "entity limit",
  edge_limit: "dependency limit",
  path_limit: "path limit",
  timeout: "time limit",
};

function EvidenceLinks({ ids, label, open }: { ids: string[]; label: string; open: OpenCitation }) {
  if (!ids.length) return <span className="hint">Evidence unavailable</span>;
  return (
    <div className="claim-citations">
      {ids.map((id, index) => (
        <button key={id} className="citation" type="button" onClick={(event) => open({ id }, event.currentTarget)}>
          Open {label}{ids.length > 1 ? ` ${index + 1}` : ""}<WorkbenchIcon name="arrow" />
        </button>
      ))}
    </div>
  );
}

function ImpactResults({ result, open }: { result: ImpactResult; open: OpenCitation }) {
  const [selected, setSelected] = useState<string>();
  const { analysis: data, change } = result;
  const entities = new Map(data.entities.map((entity) => [entity.id, entity.name]));
  const edges = new Map(data.edges.map((edge) => [edge.id, edge]));
  const owners = new Map<string, ImpactAnalysis["owners"]>();
  for (const owner of data.owners) {
    const list = owners.get(owner.entity_id) ?? [];
    list.push(owner);
    owners.set(owner.entity_id, list);
  }
  const { limits } = data;

  return (
    <div className="impact-results">
      <p className="muted">{data.environment} · <time dateTime={data.as_of}>{data.as_of.slice(0, 19).replace("T", " ")} UTC</time></p>
      <p className="impact-change-summary"><strong>Proposed change</strong> · {change}</p>
      <p>{data.caveat}</p>
      <p className="hint">
        Traversal limited to {limits.max_depth} {limits.max_depth === 1 ? "hop" : "hops"}, {limits.max_nodes} entities
        {limits.max_paths === null ? "" : `, ${limits.max_paths} paths`}.
      </p>
      {limits.truncated && (
        <p className="impact-cutoff">
          Traversal stopped early{limits.cutoff_reasons.length ? `: ${limits.cutoff_reasons.map((reason) => cutoffLabels[reason]).join(", ")}` : ""}.
        </p>
      )}
      {!data.paths.length && <p className="empty">No impact paths found.</p>}
      {data.paths.length > 0 && (
        <>
          <ImpactGraph paths={data.paths} names={entities} selected={selected}
            select={(entity) => setSelected((previous) => previous === entity ? undefined : entity)} />
          <div className="path-list-header">
            <h3>Dependency paths</h3>
            {selected && <span role="status">Highlighting paths through {entities.get(selected) ?? "unavailable entity"}</span>}
          </div>
          <ul className="results-list">
            {data.paths.map(({ entity_ids: entityIds, edge_ids: edgeIds }) => (
              <li className="impact-path" key={edgeIds.join("/")} data-highlighted={selected !== undefined && entityIds.includes(selected)}>
                <h3>{edgeIds.length === 1 ? "Direct" : "Indirect"} path to {entities.get(entityIds.at(-1) ?? "") ?? "unavailable entity"}</h3>
                <p className="impact-root"><strong>Changed entity</strong> · {entities.get(entityIds[0]) ?? "Entity unavailable"}</p>
                <ol className="impact-hops">
                  {entityIds.slice(1).map((id, index) => {
                    const edge = edges.get(edgeIds[index]);
                    const dependent = entities.get(id) ?? "Unavailable entity";
                    const prerequisite = entities.get(entityIds[index]) ?? "unavailable entity";
                    const evidence = edge?.relation === "depends_on" && edge.from_entity_id === id
                      && edge.to_entity_id === entityIds[index] ? edge.evidence_ids : [];
                    return (
                      <li key={id}>
                        <p><strong>{dependent}</strong> depends on {prerequisite}</p>
                        <EvidenceLinks ids={evidence} label="dependency evidence" open={open} />
                        {owners.get(id)?.map((owner) => (
                          <div key={owner.owner_entity_id} className="impact-owner">
                            <p>Owner · {entities.get(owner.owner_entity_id) ?? "Unavailable entity"}</p>
                            <EvidenceLinks ids={owner.evidence_ids} label="owner evidence" open={open} />
                          </div>
                        ))}
                      </li>
                    );
                  })}
                </ol>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function EntityLookup({ credential, mock, entity, select }: {
  credential?: string;
  mock: boolean;
  entity?: Entity;
  select: (entity: Entity) => void;
}) {
  const [page, setPage] = useState<EntityPage | undefined>(mock ? mockEntities : undefined);
  const [lastQuery, setLastQuery] = useState("");
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const { start } = useLatestRequest();

  async function load(query: string, cursor?: string) {
    if (pending) return;
    setPending(true);
    setFailure(undefined);
    if (!cursor) setPage(undefined);
    const signal = start();
    try {
      const params = new URLSearchParams();
      if (query) params.set("query", query);
      if (cursor) params.set("cursor", cursor);
      const found = await workspaceRequest<EntityPage>(`entities?${params}`, credential, signal);
      if (!signal.aborted) {
        setPage(found);
        setLastQuery(query);
      }
    } catch (error) {
      if (!signal.aborted) setFailure(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  return (
    <form className="query-form impact-lookup" onSubmit={(event) => {
      event.preventDefault();
      void load(String(new FormData(event.currentTarget).get("entity-query")).trim());
    }}>
      <label htmlFor="impact-lookup">Find a system or entity</label>
      <div className="query-entry">
        <input id="impact-lookup" name="entity-query" type="text" maxLength={1000} autoComplete="off"
          placeholder="Search by name or alias" />
        <button type="submit" className="secondary" disabled={pending}>Find entities</button>
      </div>
      <div role="status">
        {pending && <p className="hint">Finding entities…</p>}
        {page && !page.items.length && <p className="hint">No matching entities.</p>}
        {page && page.items.length > 0 && <p className="sr-only">{page.items.length} matching entities.</p>}
      </div>
      {failure && <p className="error" role="alert">{failure}</p>}
      {page && page.items.length > 0 && (
        <div className="form-field">
          <label htmlFor="impact-root">Changed entity</label>
          <select id="impact-root" value={page.items.some((item) => item.id === entity?.id) ? entity?.id : ""}
            onChange={(event) => {
              const selected = page.items.find((item) => item.id === event.target.value);
              if (selected) select(selected);
            }}>
            <option value="" disabled>Choose an entity</option>
            {page.items.map((item) => (
              <option key={item.id} value={item.id}>
                {item.name}{item.environment && !item.name.toLowerCase().startsWith(`${item.environment} `) ? ` (${item.environment})` : ""}
              </option>
            ))}
          </select>
        </div>
      )}
      {page?.next_cursor && (
        <button className="secondary form-field" type="button" disabled={pending}
          onClick={() => void load(lastQuery, page.next_cursor ?? undefined)}>Next entity results</button>
      )}
    </form>
  );
}

export function ImpactDesk({ credential, mock, open }: { credential?: string; mock: boolean; open: OpenCitation }) {
  const [entity, setEntity] = useState<Entity | undefined>(mock ? mockEntities.items[0] : undefined);
  const [environment, setEnvironment] = useState<ImpactRequest["environment"]>("production");
  const [result, setResult] = useState<ImpactResult>();
  const [pending, setPending] = useState(false);
  const [failure, setFailure] = useState<string>();
  const { start } = useLatestRequest();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending) return;
    const fields = new FormData(event.currentTarget);
    const root = entity?.id;
    const change = String(fields.get("change")).trim();
    const date = new Date(`${fields.get("as-of")}Z`);
    if (!root || !ID_PATTERN.test(root) || !change || change.length > 1000 || !Number.isFinite(date.getTime())
      || !/^[0-9]{4}-/.test(String(fields.get("as-of")))) {
      setResult(undefined);
      setFailure("Choose an entity and enter a change description and valid UTC date and time.");
      return;
    }
    const body: ImpactRequest = {
      root_entity_id: root,
      change,
      environment,
      as_of: date.toISOString(),
      max_depth: Number(fields.get("depth")),
    };
    setPending(true);
    setFailure(undefined);
    setResult(undefined);
    const signal = start();
    try {
      const data = await workspaceRequest<ImpactAnalysis>("impact-analyses", credential, signal, body);
      if (!signal.aborted) setResult({ analysis: data, change });
    } catch (error) {
      if (!signal.aborted) setFailure(errorMessage(error));
    } finally {
      if (!signal.aborted) setPending(false);
    }
  }

  return (
    <>
      <div className="impact-controls">
        <EntityLookup credential={credential} mock={mock} entity={entity} select={(selected) => {
          setEntity(selected);
          if (selected.environment) setEnvironment(selected.environment);
        }} />
        <form className="query-form impact-form" onSubmit={submit}>
          {entity && <p className="impact-selection">Selected entity · <strong>{entity.name}</strong></p>}
          <div>
            <label htmlFor="impact-change">Proposed change</label>
            <textarea id="impact-change" name="change" required maxLength={1000} rows={2}
              defaultValue={mock ? example.change : undefined} />
          </div>
          <div className="impact-scope">
            <div>
              <label htmlFor="impact-environment">Environment</label>
              <select id="impact-environment" value={environment}
                onChange={(event) => setEnvironment(event.target.value as ImpactRequest["environment"])}>
                <option value="production">Production</option>
                <option value="staging">Staging</option>
                <option value="sandbox">Sandbox</option>
              </select>
            </div>
            <div className="impact-time">
              <label htmlFor="impact-as-of">Effective time (UTC)</label>
              <input id="impact-as-of" name="as-of" type="datetime-local" required step="1"
                defaultValue={mock ? example.as_of.slice(0, -1) : undefined} />
            </div>
            <div>
              <label htmlFor="impact-depth">Maximum hops</label>
              <select id="impact-depth" name="depth" defaultValue="3">
                <option value="1">1</option>
                <option value="2">2</option>
                <option value="3">3</option>
              </select>
            </div>
          </div>
          <button type="submit" className="primary" disabled={pending || !entity}>Analyze change</button>
        </form>
      </div>
      <section className="result-area" aria-labelledby="impact-heading">
        <h2 id="impact-heading">Possible impact</h2>
        <div role="status">
          {pending && <p className="empty">Tracing dependent systems…</p>}
          {result && <span className="sr-only">Impact analysis ready. {result.analysis.paths.length} paths found.</span>}
        </div>
        {failure && <p className="error" role="alert">{failure}</p>}
        <div aria-busy={pending}>{result && <ImpactResults result={result} open={open} />}</div>
      </section>
    </>
  );
}
