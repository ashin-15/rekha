import re
from dataclasses import dataclass
from uuid import NAMESPACE_URL, uuid5

ENVIRONMENT = r"(?i:production|staging|sandbox)"
NAME = r"[A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,11}"
SCOPED = rf"{ENVIRONMENT} {NAME}"
LABEL = rf"(?:{SCOPED}|{NAME})"
SENTENCES = re.compile(r"[^.!?\n][^.!?]*[.!?]")
OWNER = re.compile(rf"(?m)^- \*\*Owner\*\* - (?P<owner>{NAME}) \([^)\n]+\)$")
ALIASES = re.compile(
    rf"(?m)^Support notes use the alias (?P<alias>{NAME}) for both "
    rf"(?P<left>{SCOPED}) and (?P<right>{SCOPED}); the environment distinguishes them\.$"
)
RULES = [
    (
        "depends_on",
        "accepted",
        rf"(?P<left>{LABEL}) depends on (?P<right>{SCOPED})(?: (?:for|to) .+)?",
    ),
    (
        "depends_on",
        "accepted",
        (
            rf"(?:(?:In (?P<scope>{ENVIRONMENT}), the|During checkout rehearsals, the) )?"
            rf"(?P<left>{LABEL}) service requests .+? (?:directly )?from the "
            rf"(?P<right>{SCOPED})(?: before .+)?"
        ),
    ),
    (
        "depends_on",
        "accepted",
        (
            rf"When .+? in the (?P<left>{SCOPED}), the console gets .+? from the "
            rf"(?P<right>{SCOPED}) service"
        ),
    ),
    (
        "depends_on",
        "open",
        (
            rf"The proposed (?P<left>{SCOPED}) (?:[a-z]+ )+would depend on "
            rf"(?P<right>{SCOPED}) if approved"
        ),
    ),
    (
        "depends_on",
        "rejected",
        (
            rf"The rejected design would have made (?P<left>{SCOPED}) depend on "
            rf"(?P<right>{SCOPED})(?: for .+)?"
        ),
    ),
    ("owned_by", "accepted", rf"(?P<right>{NAME}) owns (?P<left>{SCOPED})"),
    ("maintained_by", "accepted", rf"(?P<right>{NAME}) maintains (?P<left>{SCOPED})"),
    (
        "part_of",
        "accepted",
        rf"(?P<left>{SCOPED}) is part of the (?P<right>{NAME}) project",
    ),
    (
        "documents",
        "accepted",
        rf"(?:The )?(?P<left>{NAME}) documents the (?P<right>{SCOPED})",
    ),
]
PATTERNS = [
    (relation, status, re.compile(pattern)) for relation, status, pattern in RULES
]


@dataclass(frozen=True)
class Entity:
    name: str
    kind: str
    environment: str | None

    @property
    def id(self) -> str:
        identity = (
            f"aignite:entity:{self.kind}:{self.environment}:{self.name.casefold()}"
        )
        return f"ent_{uuid5(NAMESPACE_URL, identity).hex}"

    def payload(self) -> dict:
        return {
            "id": self.id,
            "name": f"{self.environment.title()} {self.name}"
            if self.environment
            else self.name,
            "kind": self.kind,
            "environment": self.environment,
            "aliases": [],
        }


@dataclass(frozen=True)
class Assertion:
    start: int
    end: int
    source: Entity
    relation: str
    target: Entity
    environment: str
    status: str


def system(label: str, default_scope: str | None = None) -> Entity:
    prefix, _, rest = label.partition(" ")
    environment = prefix.lower()
    if environment in {"production", "staging", "sandbox"}:
        return Entity(rest, "system", environment)
    return Entity(label, "system", default_scope)


def without_code(text: str) -> str:
    lines = []
    fence = None
    for line in text.splitlines(keepends=True):
        stripped = line.lstrip()
        marker = stripped[:3]
        if marker in {"```", "~~~"}:
            if fence is None or marker == fence:
                fence = None if fence else marker
            lines.append(" " * len(line.rstrip("\n")) + "\n" * line.endswith("\n"))
        elif fence:
            lines.append(" " * len(line.rstrip("\n")) + "\n" * line.endswith("\n"))
        else:
            lines.append(line)
    return "".join(lines)


def extract(text: str) -> list[Assertion]:
    assertions = []
    local_systems = set()
    # Normalize whitespace for parsing only. Keep offsets in canonical text.
    offset = 0
    paragraphs = []
    for line in text.splitlines(keepends=True):
        if line[0].isalpha():
            if not paragraphs or paragraphs[-1][1] != offset:
                paragraphs.append((offset, offset + len(line)))
            else:
                start, _ = paragraphs[-1]
                paragraphs[-1] = (start, offset + len(line))
        offset += len(line)

    for start, end in paragraphs:
        for sentence in SENTENCES.finditer(text, start, end):
            raw = sentence.group().strip()
            if len(raw) > 1200 or not raw.endswith("."):
                continue
            normalized = " ".join(raw[:-1].split())
            for relation, status, pattern in PATTERNS:
                if not (match := pattern.fullmatch(normalized)):
                    continue
                left, right = match["left"], match["right"]
                hint = (match.groupdict().get("scope") or "").lower() or None
                source = (
                    Entity(left, "document", None)
                    if relation == "documents"
                    else system(left, hint)
                )
                if hint and source.environment != hint:
                    break
                match relation:
                    case "owned_by" | "maintained_by":
                        target = Entity(right, "team", None)
                    case "part_of":
                        target = Entity(right, "project", None)
                    case _:
                        target = system(right)

                scope = source.environment or target.environment
                if scope is None or (
                    source.environment
                    and target.environment
                    and source.environment != target.environment
                ):
                    break

                # An unqualified dependency subject needs an explicit scope in
                # the sentence. Never infer it from the target's environment.
                if relation == "depends_on" and source.environment is None:
                    break
                if source.id == target.id:
                    break

                quote_start = (
                    sentence.start()
                    + len(sentence.group())
                    - len(sentence.group().lstrip())
                )
                assertions.append(
                    Assertion(
                        quote_start,
                        quote_start + len(raw),
                        source,
                        relation,
                        target,
                        scope,
                        status,
                    )
                )
                role_is_explicit = relation == "depends_on" and (
                    " service requests " in normalized or normalized.startswith("When ")
                )
                if role_is_explicit and status == "accepted":
                    local_systems.add(source)
                break

    owners = list(OWNER.finditer(text))
    if len(local_systems) == 1 and len(owners) == 1:
        source = next(iter(local_systems))
        owner = owners[0]
        if source.environment is not None:
            assertions.append(
                Assertion(
                    owner.start(),
                    owner.end(),
                    source,
                    "owned_by",
                    Entity(owner["owner"], "team", None),
                    source.environment,
                    "accepted",
                )
            )
    return assertions
