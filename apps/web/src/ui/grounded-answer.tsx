import type { Evidence, QuestionResult } from "../contract";
import type { CitationTarget } from "./evidence-dialog";
import { WorkbenchIcon } from "./workbench-icon";

export function CitationButton({ evidence, open }: { evidence: Evidence; open: (target: CitationTarget, trigger: HTMLButtonElement) => void }) {
  return (
    <button className="citation" type="button" onClick={(event) => open({ id: evidence.id, versionId: evidence.source.version_id }, event.currentTarget)}>
      Open citation<span className="sr-only"> from {evidence.source.title}</span><WorkbenchIcon name="arrow" />
    </button>
  );
}

export function GroundedAnswer({ answer, open, searchPassages }: {
  answer: QuestionResult;
  open: (target: CitationTarget, trigger: HTMLButtonElement) => void;
  searchPassages: () => void;
}) {
  const method = answer.answer_method === "local_fallback" ? "AI was unavailable. Rekha used rules to find information in your sources."
    : answer.answer_method === "groq" ? "Groq helped select passages from your sources."
      : answer.answer_method === "gemini" ? "Gemini helped select passages from your sources."
        : answer.answer_method === "ollama" ? "Local AI (Ollama) helped select passages from your sources."
          : answer.answer_method === "experimental_groq" ? "Groq helped select passages from your sources using a test setup."
            : answer.answer_method === "rule_based" ? "Rekha used rules to find information in your sources." : undefined;
  if (answer.status === "abstained") {
    const title = {
      insufficient_evidence: "Insufficient evidence",
      conflicting_evidence: "Sources disagree",
      scope_required: "More context needed",
    }[answer.reason];
    return (
      <div className="empty abstention">
        <h3>{title}</h3>
        <p>{answer.message}</p>
        {method && <p className="muted">{method}</p>}
        <button className="secondary" type="button" onClick={searchPassages}>Search source passages</button>
      </div>
    );
  }
  const evidence = new Map(answer.evidence.map((item) => [item.id, item]));
  return (
    <>
      {method && <p className="muted">{method}</p>}
      <ul className="results-list">
        {answer.claims.map((claim, index) => (
          <li key={index} className="answer-claim">
            <p>{claim.text}</p>
            <div className="claim-citations">
              {claim.evidence_ids.map((id) => {
                const citation = evidence.get(id);
                return citation ? <CitationButton key={id} evidence={citation} open={open} /> : (
                  <span key={id} className="hint">Citation unavailable</span>
                );
              })}
            </div>
          </li>
        ))}
      </ul>
    </>
  );
}
