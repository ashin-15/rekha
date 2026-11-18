"""Conservative extractive QA over re-authorized evidence."""

import re
from dataclasses import dataclass
from time import perf_counter
from uuid import UUID

from p03.config import Principal, Settings
from p04.evidence import Passage, ranked_ids, resolve, words

ABSTAIN_MESSAGE = "The available sources do not establish an answer to this question."
MAX_CANDIDATES = 40
SEGMENTS = re.compile(r"[^\n][\s\S]*?(?:[.!?](?=\s|$)|(?=\n(?:\s*\n|[ \t]*[-#*]))|$)")
MARKDOWN_LABEL = re.compile(
    r"^\s*(?:[-*]\s+)?\*\*(?:Source|Synthetic fixture)\*\*", re.IGNORECASE
)
OWNER = re.compile(r"\b(?:owns?|owners?|owned)\b", re.IGNORECASE)
OWNER_LABEL = re.compile(r"^[-*]\s+\*\*Owner\*\*\s*[-:]", re.IGNORECASE)
NAMED_QUEUE = re.compile(r"\b[A-Z][\w-]*(?: +[A-Z][\w-]*)* +[Qq]ueue\b")
MARKER_VALUE = re.compile(r"\b[A-Z]{2,}[A-Z0-9]*-[0-9]+\b")
QUESTION_PREFIX = re.compile(r"^\s*(?:what|which|who|when|where)\b", re.IGNORECASE)
CLAUSE_BREAK = re.compile(
    r"\s+(?:and|or)\s+(?=(?:what|which|who|when|where|how|why)\b)", re.IGNORECASE
)


@dataclass(frozen=True)
class Claim:
    passage_id: UUID
    start: int
    end: int
    text: str


def _term_key(word: str) -> str:
    # Normalize common inflections; matching remains strict for identifiers.
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    for suffix in ("ing", "ed", "es", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            stem = word[: -len(suffix)]
            return (
                stem[:-1]
                if suffix in {"ing", "ed"} and stem[-2:] in {"mm", "tt", "pp", "nn"}
                else stem
            )
    return word


def _terms(text: str) -> set[str]:
    return {_term_key(word) for word in words(text)}


def _extract(question: str, passages: list[Passage]) -> Claim | None:
    if not QUESTION_PREFIX.match(question):
        return None
    requested = _terms(question)
    ownership = bool(OWNER.search(question))
    named_value = None
    ignored = set()
    if ownership:
        ignored = _terms("owns owner owned own")
    elif question.lstrip().lower().startswith(("which ", "what ")):
        if "queu" in requested:
            named_value = NAMED_QUEUE
            ignored = _terms(
                "receives receive routes route handles handle requests request"
            )
        elif "marker" in requested:
            named_value = MARKER_VALUE
            ignored = _terms("records record gives give tracks track assigns assign")
    anchors = requested - ignored
    if len(anchors) < 2:
        return None

    best = None
    best_score = None
    values = set()
    for position, passage in enumerate(passages):
        for match in SEGMENTS.finditer(passage.quote):
            raw = match.group()
            text = raw.strip()
            if text.startswith("#") or text.endswith("?") or MARKDOWN_LABEL.match(text):
                continue
            sentence = _terms(text)
            if ownership:
                if not OWNER.search(text):
                    continue
                # A tagged owner belongs to this document. For prose, match the
                # subject in the ownership statement itself.
                scope = (
                    _terms(f"{passage.title} {passage.quote}")
                    if OWNER_LABEL.match(text)
                    else sentence
                )
                if not anchors <= scope:
                    continue
            elif not anchors <= sentence or not sentence - requested:
                continue

            if named_value is not None:
                value = named_value.search(text)
                if value is None:
                    continue
                values.add(value.group().lower())
            score = (len(requested & sentence), -position, -len(text))
            if best_score is None or score > best_score:
                start = match.start() + len(raw) - len(raw.lstrip())
                best = Claim(passage.id, start, start + len(text), text)
                best_score = score
    return best if len(values) <= 1 else None


def _duration(start: float) -> int:
    return int((perf_counter() - start) * 1000)


def answer(settings: Settings, principal: Principal, question: str) -> dict:
    start = perf_counter()
    ids = ranked_ids(settings, principal, question, MAX_CANDIDATES)
    passages = resolve(settings, principal, ids)
    clauses = CLAUSE_BREAK.split(question)
    claims = (
        [_extract(clause, passages) for clause in clauses] if len(clauses) <= 3 else []
    )
    if claims and all(claim is not None for claim in claims):
        selected = list(dict.fromkeys(claim for claim in claims if claim is not None))
        ids = list(dict.fromkeys(claim.passage_id for claim in selected))
        fresh = {passage.id: passage for passage in resolve(settings, principal, ids)}
        if all(
            claim.passage_id in fresh
            and fresh[claim.passage_id].quote[claim.start : claim.end] == claim.text
            for claim in selected
        ):
            return {
                "status": "answered",
                "claims": [
                    {"text": claim.text, "evidence_ids": [f"ev_{claim.passage_id.hex}"]}
                    for claim in selected
                ],
                "evidence": [fresh[chunk_id].evidence() for chunk_id in ids],
                "duration_ms": _duration(start),
            }
    return {
        "status": "abstained",
        "reason": "insufficient_evidence",
        "message": ABSTAIN_MESSAGE,
        "duration_ms": _duration(start),
    }
