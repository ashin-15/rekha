"""Conservative extractive QA over re-authorized evidence."""

import re
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from time import perf_counter
from typing import NamedTuple
from uuid import UUID

from p03.config import Principal, Settings
from p04.evidence import Passage, ranked_ids, resolve, words
from p06.extract import NAME, without_code
from p06.graph import snapshot
from p08a.claims import FRESHNESS, extract_claims
from p08a.issues import visible_claims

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
ALIAS_QUESTION = re.compile(
    r"^which environment does (?:the )?(?:unqualified )?(?P<alias>.+?) alias"
    r" (?:refer to|identify)\??$",
    re.IGNORECASE,
)
PROPERTY_QUESTION = re.compile(
    rf"^what is (?:the )?(?:single )?(?:current )?(?P<label>(?:{ENVIRONMENT}) .+)\??$",
    re.IGNORECASE,
)
SCHEDULE_QUESTION = re.compile(
    r"^when does (?:the )?(?P<subject>.+?) first run on (?P<days>weekdays?|weekends?)"
    r"(?:,? and how is (?:a )?(?P<action>replay) requested)?\??$",
    re.IGNORECASE,
)
SCHEDULE_FACT = re.compile(
    r"^(?P<subject>.+?) first runs? at (?:[01]?\d|2[0-3]):[0-5]\d UTC"
    r" on (?P<days>weekdays?|weekends?)\.$",
    re.IGNORECASE,
)
REPLAY_FACT = re.compile(
    r"^use (?:the )?.+? (?:queue|channel|form) to request (?:a |an )?"
    r"(?P<subject>.+?) replay\.$",
    re.IGNORECASE,
)
HANDLING_QUESTION = re.compile(
    r"^how does (?:the )?(?P<subject>.+?) handle (?:a |an |the )?(?P<topic>.+?)\??$",
    re.IGNORECASE,
)
HANDLING_FACT = re.compile(
    r"^(?P<subject>.+?) (?:reuses|returns|rejects|discards) .+? for"
    r" (?:a |an |the )?(?P<topic>.+?)\.$",
    re.IGNORECASE,
)
PROVIDERS_QUESTION = re.compile(
    r"^how do (?:the )?(?P<left>.+?) and (?:the )?(?P<right>.+?)"
    r" get their (?P<topic>.+?)\??$",
    re.IGNORECASE,
)
PROVIDER_FACT = re.compile(
    r"^(?P<subject>.+?) depends on (?P<provider>.+?) (?:for|to) (?P<topic>.+?)\.$",
    re.IGNORECASE,
)
REHEARSAL_QUESTION = re.compile(
    r"^what should (?:the )?(?P<topic>.+?) team rehearse,? and which"
    r" (?P<provider>.+?) dependency does it cover\??$",
    re.IGNORECASE,
)
REHEARSAL_FACT = re.compile(
    r"^(?P<subject>.+?) (?:cutover )?rehearsal requires (?P<details>.+?)\.$",
    re.IGNORECASE,
)
REHEARSAL_DEPENDENCY = re.compile(
    rf"^in (?P<scope>{ENVIRONMENT}), (?:the )?(?P<subject>.+?)"
    r" (?:requests|retrieves|obtains|fetches) (?:a |an |the )?(?P<resource>.+?)"
    r" (?:directly )?from (?:the )?(?P<provider>.+?)"
    r" before it (?:confirms|completes|serves|returns) (?P<output>.+?)\.$",
    re.IGNORECASE,
)
HOLD_QUESTION = re.compile(
    rf"^what is (?:the )?(?:active |current )?hold period for"
    rf" (?P<state>[\w-]+) (?P<scope>{ENVIRONMENT}) (?P<topic>.+?)\??$",
    re.IGNORECASE,
)
HOLD_FACT = re.compile(
    rf"^(?:the )?(?P<scope>{ENVIRONMENT}) .+? queue holds (?:a |an |the )?"
    r"(?P<topic>.+?) for \d+ (?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\.$",
    re.IGNORECASE,
)
REVIEW_QUESTION = re.compile(
    r"^at what time (?:was|is) (?:the )?(?P<subject>.+?) due for review\??$",
    re.IGNORECASE,
)
RETENTION_QUESTION = re.compile(
    r"^how long does (?:the )?(?P<subject>.+?) retain (?P<topic>.+?)\??$",
    re.IGNORECASE,
)
RETENTION_FACT = re.compile(
    r"^(?P<subject>.+?) retains (?P<topic>.+?) for \d+"
    r" (?:seconds?|minutes?|hours?|days?|weeks?|months?|years?)\.$",
    re.IGNORECASE,
)
DEPENDENCY_RETENTION_QUESTION = re.compile(
    r"^what does (?:the )?(?P<subject>.+?) need from (?:the )?(?P<provider>.+?),?"
    r" and how long (?:are|is) (?:the )?(?:resulting )?(?P<topic>.+?) retained\??$",
    re.IGNORECASE,
)
MAINTAINER_QUESTION = re.compile(
    r"^who maintains (?:the )?(?P<kind>[\w-]+) that (?:the )?"
    r"(?P<subject>.+?) depends on\??$",
    re.IGNORECASE,
)
MAINTAINER_FACT = re.compile(
    rf"^{NAME} maintains (?:the )?(?P<subject>(?i:{ENVIRONMENT}) {NAME})\.$",
)
CHANGE_CONTRAST_QUESTION = re.compile(
    rf"^how do (?P<changed>{ENVIRONMENT}) and (?P<continuing>{ENVIRONMENT})"
    r" (?P<provider>.+?) behavio[u]?r differ during (?:the )?(?P<event>\w+),?"
    rf" and what still uses (?:the )?(?P<resource_scope>{ENVIRONMENT})"
    r" (?P<resource>.+?)\??$",
    re.IGNORECASE,
)
CONTINUITY_FACT = re.compile(
    r"^(?:the )?(?P<provider>.+?) keeps (?:its )?(?P<resource>.+?) flow"
    r" for .+? during this change\.$",
    re.IGNORECASE,
)
CONTINUING_CONSUMER_FACT = re.compile(
    rf"^during [^,]+, (?:the )?(?P<subject>(?:{ENVIRONMENT}) .+?) service"
    r" (?:requests|retrieves|obtains|fetches) (?:a |an |the )?(?P<resource>.+?)"
    r" (?:directly )?from (?:the )?(?P<provider>.+?)\.$",
    re.IGNORECASE,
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
    for match in SEGMENTS.finditer(without_code(passage.quote)):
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
        end = start + len(text)
        if passage.quote[start:end] == text:
            yield Claim(passage.id, start, end, text)


def _entity(text: str, default_scope: str = "") -> tuple[str, str]:
    name = text.lower().removeprefix("the ")
    first, _, rest = name.partition(" ")
    if first in {"production", "staging", "sandbox"}:
        default_scope, name = first, rest
    return default_scope, name.removesuffix(" service")


def _same_subject(candidate: str, requested: str) -> bool:
    scope, name = _entity(requested)
    actual_scope, actual_name = _entity(candidate)
    return name == actual_name and (not scope or scope == actual_scope)


class Match(NamedTuple):
    claim: Claim
    groups: re.Match[str]
    document_id: UUID
    title: str


def _matching(pattern: re.Pattern[str], passages: list[Passage]) -> Iterator[Match]:
    for passage in passages:
        for claim in _sentences(passage):
            text = " ".join(claim.text.split())
            if (match := pattern.fullmatch(text)) and not NEGATION.search(text):
                yield Match(claim, match, passage.row["document_id"], passage.title)


def _unique(matches: Iterable[Match]) -> Match | None:
    distinct = {}
    for match in matches:
        distinct.setdefault(match.groups.group().casefold(), match)
    return next(iter(distinct.values())) if len(distinct) == 1 else None


def _separate(left: Match | None, right: Match | None) -> list[Claim]:
    if left and right and left.document_id != right.document_id:
        return [left.claim, right.claim]
    return []


def _retention_claims(question: str, passages: list[Passage]) -> list[Claim] | None:
    if query := HOLD_QUESTION.fullmatch(question):
        topic = _terms(f"{query['state']} {query['topic']}")
        hold = _unique(
            item
            for item in _matching(HOLD_FACT, passages)
            if item.groups["scope"].casefold() == query["scope"].casefold()
            and _terms(item.groups["topic"]) == topic
        )
        return [hold.claim] if hold else []
    if query := REVIEW_QUESTION.fullmatch(question):
        subject = _terms(query["subject"])
        review = _unique(
            item
            for item in _matching(FRESHNESS, passages)
            if _terms(item.groups["subject"]) <= subject
            and subject <= _terms(f"{item.title} {item.groups['subject']}")
            and extract_claims(item.claim.text)
        )
        return [review.claim] if review else []
    if query := RETENTION_QUESTION.fullmatch(question):
        retention = _find_retention(
            passages, _entity(query["subject"]), _terms(query["topic"])
        )
        return [retention.claim] if retention else []
    if query := DEPENDENCY_RETENTION_QUESTION.fullmatch(question):
        scope, name = _entity(query["subject"])
        subject = _terms(name)
        topic = _terms(query["topic"])
        if not subject or not topic:
            return []
        dependency = _unique(
            item
            for item in _matching(PROVIDER_FACT, passages)
            if _entity(item.groups["subject"])[0]
            and _same_subject(item.groups["provider"], query["provider"])
            and _entity(item.groups["provider"])[0]
            == _entity(item.groups["subject"])[0]
            and subject <= _terms(_entity(item.groups["subject"])[1])
            and (not scope or scope == _entity(item.groups["subject"])[0])
            and topic <= _terms(item.groups["topic"])
        )
        if not dependency:
            return []
        retention = _find_retention(
            passages,
            _entity(dependency.groups["subject"]),
            _terms(dependency.groups["topic"]),
        )
        return _separate(dependency, retention)
    return None


def _find_retention(
    passages: list[Passage], subject: tuple[str, str], topic: set[str]
) -> Match | None:
    scope, name = subject
    return _unique(
        item
        for item in _matching(RETENTION_FACT, passages)
        if _entity(item.groups["subject"])[1] == name
        and (not scope or scope == _entity(item.groups["subject"])[0])
        and _terms(item.groups["topic"]) == topic
    )


def _maintainer_claims(query: re.Match[str], passages: list[Passage]) -> list[Claim]:
    dependency = _unique(
        item
        for item in _matching(PROVIDER_FACT, passages)
        if _same_subject(item.groups["subject"], query["subject"])
        and _entity(item.groups["subject"])[0]
        and _entity(item.groups["subject"])[0] == _entity(item.groups["provider"])[0]
        and words(item.groups["provider"])[-1:] == words(query["kind"])
    )
    if not dependency:
        return []
    maintainer = _unique(
        item
        for item in _matching(MAINTAINER_FACT, passages)
        if _entity(item.groups["subject"]) == _entity(dependency.groups["provider"])
    )
    return _separate(dependency, maintainer)


def _contrast_claims(query: re.Match[str], passages: list[Passage]) -> list[Claim]:
    changed, continuing = query["changed"].casefold(), query["continuing"].casefold()
    requested = _terms(query["resource"])
    if (
        not requested
        or changed == continuing
        or continuing != query["resource_scope"].casefold()
    ):
        return []
    provider = query["provider"].casefold().removesuffix(" api")
    change = _unique(
        item
        for item in _matching(CHANGE, passages)
        if _entity(item.groups["provider"].casefold().removesuffix(" api"))
        == (changed, provider)
        and query["event"].casefold() == item.groups["event"].casefold()
        and requested <= _terms(item.groups["resource"])
    )
    if not change:
        return []
    removed = _terms(change.groups["resource"])
    continuity = _unique(
        item
        for item in _matching(CONTINUITY_FACT, passages)
        if _entity(item.groups["provider"].casefold().removesuffix(" api"))
        == (continuing, provider)
        # The phrase "this change" must refer to the documented event.
        and item.document_id == change.document_id
        and requested <= _terms(item.groups["resource"]) <= removed
        and len(_terms(item.groups["resource"])) >= 2
    )
    if not continuity:
        return []
    consumer = _unique(
        item
        for item in _matching(CONTINUING_CONSUMER_FACT, passages)
        if _entity(item.groups["provider"]) == _entity(continuity.groups["provider"])
        and _entity(item.groups["subject"])[0] == continuing
        and _terms(item.groups["resource"]) == removed
        and item.document_id != change.document_id
    )
    return [change.claim, continuity.claim, consumer.claim] if consumer else []


def _procedure_claims(question: str, passages: list[Passage]) -> list[Claim] | None:
    if (retention := _retention_claims(question, passages)) is not None:
        return retention
    if query := MAINTAINER_QUESTION.fullmatch(question):
        return _maintainer_claims(query, passages)
    if query := CHANGE_CONTRAST_QUESTION.fullmatch(question):
        return _contrast_claims(query, passages)
    if query := SCHEDULE_QUESTION.fullmatch(question):
        schedule = _unique(
            item
            for item in _matching(SCHEDULE_FACT, passages)
            if _same_subject(item.groups["subject"], query["subject"])
            and item.groups["days"].casefold().rstrip("s")
            == query["days"].casefold().rstrip("s")
        )
        if not schedule or not query["action"]:
            return [schedule.claim] if schedule else []
        scope, name = _entity(schedule.groups["subject"])
        replay = _unique(
            item
            for item in _matching(REPLAY_FACT, passages)
            if _entity(item.groups["subject"], scope) == (scope, name)
        )
        return _separate(schedule, replay)
    if query := HANDLING_QUESTION.fullmatch(question):
        handling = _unique(
            item
            for item in _matching(HANDLING_FACT, passages)
            if _same_subject(item.groups["subject"], query["subject"])
            and _terms(item.groups["topic"]) == _terms(query["topic"])
        )
        return [handling.claim] if handling else []
    if query := PROVIDERS_QUESTION.fullmatch(question):
        left_scope, _ = _entity(query["left"])
        matches = [
            item
            for item in _matching(PROVIDER_FACT, passages)
            if _terms(query["topic"]) <= _terms(item.groups["topic"])
            and _entity(item.groups["subject"])[0]
            and _entity(item.groups["subject"])[0]
            == _entity(item.groups["provider"])[0]
        ]
        left = _unique(
            item
            for item in matches
            if _same_subject(item.groups["subject"], query["left"])
        )
        right = _unique(
            item
            for item in matches
            if _entity(item.groups["subject"]) == _entity(query["right"], left_scope)
        )
        return _separate(left, right)
    if query := REHEARSAL_QUESTION.fullmatch(question):
        topic = _terms(query["topic"])
        pairs = []
        dependencies = list(_matching(REHEARSAL_DEPENDENCY, passages))
        for rehearsal in _matching(REHEARSAL_FACT, passages):
            details = _terms(rehearsal.groups["details"])
            if not topic or not topic <= details:
                continue
            for dependency in dependencies:
                fact = dependency.groups
                scope = fact["scope"].casefold()
                if (
                    _entity(rehearsal.groups["subject"])
                    == _entity(fact["subject"], scope)
                    and _entity(fact["provider"])[0] == scope
                    and _same_subject(
                        fact["provider"].casefold().removesuffix(" api"),
                        query["provider"].casefold().removesuffix(" api"),
                    )
                    and topic <= _terms(fact["output"])
                    and len(details & _terms(fact["resource"])) >= 2
                    and rehearsal.document_id != dependency.document_id
                ):
                    pairs.append((rehearsal.claim, dependency.claim))
        distinct = {tuple(claim.text for claim in pair): pair for pair in pairs}
        return list(next(iter(distinct.values()))) if len(distinct) == 1 else []
    return None


def _abstention_reason(
    settings: Settings, principal: Principal, question: str
) -> str | None:
    if alias := ALIAS_QUESTION.fullmatch(question):
        environments = {
            entity["environment"]
            for entity in snapshot(settings, principal).entities.values()
            if entity["environment"]
            and alias["alias"].casefold()
            in {name.casefold() for name in entity["aliases"]}
        }
        if len(environments) > 1:
            return "scope_required"
        return "insufficient_evidence"
    if prop := PROPERTY_QUESTION.fullmatch(question):
        label = words(prop["label"])
        scope, _ = _entity(prop["label"])
        now = datetime.now(UTC)
        rows = [
            row
            for row in visible_claims(settings, principal)
            if row["property"]
            and row["environment"] == scope
            and (row["effective_from"] is None or row["effective_from"] <= now)
            and (row["effective_to"] is None or now < row["effective_to"])
        ]
        fresh = {
            passage.id: passage
            for passage in resolve(
                settings,
                principal,
                list(dict.fromkeys(row["chunk_id"] for row in rows)),
            )
        }
        values = defaultdict(set)
        for row in rows:
            passage = fresh.get(row["chunk_id"])
            if passage is None:
                continue
            subject, separator, _ = passage.quote.casefold().partition(" is ")
            if separator and words(subject) == label:
                group = row["subject_entity_id"], row["property"]
                values[group].add(row["value"])
        if any(len(group) > 1 for group in values.values()):
            return "conflicting_evidence"
    return None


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
    question = " ".join(question.split())
    if reason := _abstention_reason(settings, principal, question):
        return _abstain(reason, start)

    ids = ranked_ids(settings, principal, question, MAX_CANDIDATES)
    passages = resolve(settings, principal, ids)
    claims = supported_claims(question, passages)
    if claims and (result := validated_answer(settings, principal, claims, start)):
        return result
    return _abstain("insufficient_evidence", start)


def supported_claims(question: str, passages: list[Passage]) -> list[Claim]:
    claims = _procedure_claims(question, passages)
    if claims is not None:
        return claims
    if impact := IMPACT_QUESTION.fullmatch(question):
        return _impact_claims(impact, passages)
    return _direct_claims(question, passages)


def resolve_claim_evidence(
    settings: Settings, principal: Principal, claims: list[Claim]
) -> dict[UUID, Passage] | None:
    ids = list(dict.fromkeys(claim.passage_id for claim in claims))
    current = {passage.id: passage for passage in resolve(settings, principal, ids)}
    if not all(
        claim.passage_id in current
        and current[claim.passage_id].quote[claim.start : claim.end] == claim.text
        for claim in claims
    ):
        return None
    return current


def validated_answer(
    settings: Settings,
    principal: Principal,
    claims: list[Claim],
    start: float,
    *,
    context: list[Claim] | None = None,
) -> dict | None:
    selected = list(dict.fromkeys(claims))
    ids = list(dict.fromkeys(claim.passage_id for claim in selected))
    checks = selected if context is None else context
    fresh = resolve_claim_evidence(settings, principal, checks)
    if fresh is None:
        return None
    return {
        "status": "answered",
        "claims": [
            {"text": claim.text, "evidence_ids": [f"ev_{claim.passage_id.hex}"]}
            for claim in selected
        ],
        "evidence": [fresh[chunk_id].evidence() for chunk_id in ids],
        "duration_ms": _duration(start),
    }


def _abstain(reason: str, start: float) -> dict:
    return {
        "status": "abstained",
        "reason": reason,
        "message": ABSTAIN_MESSAGE,
        "duration_ms": _duration(start),
    }
