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
  const method = answer.answer_method === "local_fallback" ? "Cloud AI unavailable. Rekha used rule-based source extraction."
    : answer.answer_method === "groq" ? "Evidence selected with Groq."
      : answer.answer_method === "gemini" ? "Evidence selected with Gemini."
        : answer.answer_method === "ollama" ? "Evidence selected with a local Ollama model."
          : answer.answer_method === "experimental_groq" ? "Evidence selected with experimental Groq."
            : answer.answer_method === "rule_based" ? "Answer checked with rule-based source extraction." : undefined;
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
