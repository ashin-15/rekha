"""Conservative extractive QA over re-authorized evidence."""

import re
from collections.abc import Iterator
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
CONDITION = re.compile(
    r"^if (?P<topic>[^,]+?) (?:is|are) (?P<state>[\w-]+),", re.IGNORECASE
)
CONDITIONAL_ROUTE = re.compile(
    r"\b(?:if|when|unless|except|only|provided|never|not)\b", re.IGNORECASE
)
ENVIRONMENT = r"production|staging|sandbox"
IMPACT_QUESTION = re.compile(
    r"^why (?:could|might|would|does|can|may) (?:the )?"
    r"(?P<provider>.+?) (?P<event>cutover|migration|shutdown|retirement|change)"
    r" (?:affect|impact|disrupt) (?:the )?(?P<target>[^?]+)\??$",
    re.IGNORECASE,
)
CHANGE = re.compile(
    r"^(?:the )?(?P<provider>.+?) will stop (?:issuing|providing|serving|publishing|returning)"
    r" (?P<resource>.+?) (?:at|during|after) (?:the )?(?:planned )?"
    r"(?P<event>cutover|migration|shutdown|retirement|change)\.$",
    re.IGNORECASE,
)
REQUIREMENT = re.compile(
    rf"^in (?P<scope>{ENVIRONMENT}), (?:the )?(?P<consumer>.+?)"
    r" (?:requests|retrieves|obtains|fetches) (?:a |an |the )?(?P<resource>.+?)"
    r" (?:directly )?from (?:the )?(?P<provider>.+?)"
    r" before it (?:serves|returns|provides|publishes) (?P<output>[^.!?]+)\.$",
    re.IGNORECASE,
)
READ = re.compile(
    r"^when (?:an?|the) (?:agent|user|operator) (?:opens|views|looks up) (?P<output>.+?)"
    r" in (?:the )?(?P<consumer>[^,]+), (?:the )?(?P<subject>.+?)"
    r" (?:gets|reads|fetches|retrieves) (?:the )?(?P<resource>.+?)"
    r" from (?:the )?(?P<provider>[^.!?]+)\.$",
    re.IGNORECASE,
)
NEGATION = re.compile(r"\b(?:not|never|no longer|without)\b", re.IGNORECASE)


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


def _extract(
    question: str,
    passages: list[Passage],
    *,
    shared_state: str | None = None,
) -> Claim | None:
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
    if shared_state is not None:
        ignored |= _terms(shared_state)
    anchors = requested - ignored
    if len(anchors) < 2:
        return None

    best = None
    best_score = None
    values = set()
    for position, passage in enumerate(passages):
        for candidate in _sentences(passage):
            text = candidate.text
            if shared_state is not None and CONDITIONAL_ROUTE.search(text):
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
                best = candidate
                best_score = score
    return best if len(values) <= 1 else None


def _sentences(passage: Passage) -> Iterator[Claim]:
    for match in SEGMENTS.finditer(passage.quote):
        raw = match.group()
        text = raw.strip()
        if (
            not text
            or text.startswith("#")
            or text.endswith("?")
            or MARKDOWN_LABEL.match(text)
        ):
            continue
        start = match.start() + len(raw) - len(raw.lstrip())
        yield Claim(passage.id, start, start + len(text), text)


def _entity(text: str, default_scope: str = "") -> tuple[str, str]:
    name = text.lower().removeprefix("the ")
    first, _, rest = name.partition(" ")
    if first in {"production", "staging", "sandbox"}:
        default_scope, name = first, rest
    return default_scope, name.removesuffix(" service")


def _impact_claims(question: re.Match[str], passages: list[Passage]) -> list[Claim]:
    provider = _entity(question["provider"])
    target = _terms(question["target"])
    surface_terms = _terms(f"{provider[0]} view lookup")
    event = question["event"].lower()
    if not provider[0]:
        return []

    changes = []
    requirements = []
    reads = []
    for passage in passages:
        for claim in _sentences(passage):
            text = " ".join(claim.text.split())
            if NEGATION.search(text):
                continue
            change = CHANGE.fullmatch(text)
            if (
                change
                and _entity(change["provider"]) == provider
                and change["event"].lower() == event
            ):
                changes.append((claim, _terms(change["resource"])))
                continue
            requirement = REQUIREMENT.fullmatch(text)
            if requirement and requirement["scope"].lower() == provider[0]:
                if _entity(requirement["provider"], provider[0]) == provider:
                    requirements.append(
                        (
                            claim,
                            _entity(requirement["consumer"], provider[0]),
                            _terms(requirement["resource"]),
                            _terms(requirement["output"]),
                        )
                    )
                continue
            read = READ.fullmatch(text)
            if not read:
                continue
            scope, name = _entity(read["consumer"])
            name_terms = _terms(name)
            output = _terms(read["output"])
            resource = _terms(read["resource"])
            if (
                name_terms
                and resource
                and scope == provider[0]
                and name_terms <= target <= name_terms | output | surface_terms
                and target & (output - name_terms)
                and read["subject"].lower() in {"it", name, name.split()[-1]}
                and resource <= output
            ):
                reads.append((claim, _entity(read["provider"], scope), output))

    chain = None
    for change, removed in changes:
        for requirement, consumer, needed, output in requirements:
            if not removed or removed != needed:
                continue
            for read, source, requested in reads:
                if consumer != source or output != requested:
                    continue
                candidate = (change, requirement, read)
                if chain is not None and candidate != chain:
                    return []
                chain = candidate
    return list(chain) if chain else []


def _direct_claims(question: str, passages: list[Passage]) -> list[Claim]:
    clauses = CLAUSE_BREAK.split(question)
    if len(clauses) > 3:
        return []
    claims = [_extract(clause, passages) for clause in clauses]
    # A separately cited instruction may establish a case-specific state.
    # Pair it only with an unconditional routing rule for the same topic.
    if len(clauses) == 2 and claims[0] is None and claims[1] is not None:
        condition = CONDITION.match(" ".join(claims[1].text.split()))
        if condition and clauses[0].lower().startswith("which queue "):
            topic = _terms(condition["topic"])
            state = condition["state"]
            requested = _terms(clauses[0])
            if len(topic) >= 2 and topic | _terms(state) <= requested:
                claims[0] = _extract(clauses[0], passages, shared_state=state)
    return [claim for claim in claims if claim is not None] if all(claims) else []


def _duration(start: float) -> int:
    return int((perf_counter() - start) * 1000)


def answer(settings: Settings, principal: Principal, question: str) -> dict:
    start = perf_counter()
    ids = ranked_ids(settings, principal, question, MAX_CANDIDATES)
    passages = resolve(settings, principal, ids)
    impact = IMPACT_QUESTION.fullmatch(" ".join(question.split()))
    claims = (
        _impact_claims(impact, passages)
        if impact
        else _direct_claims(question, passages)
    )
    if claims:
        selected = list(dict.fromkeys(claims))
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
