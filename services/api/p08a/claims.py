import re
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from p06.extract import Entity, system

DATE = r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December) (?P<day>\d{1,2}), (?P<year>\d{4}) UTC"
DATE_WITHOUT_UTC = r"(?P<month>January|February|March|April|May|June|July|August|September|October|November|December) (?P<day>\d{1,2}), (?P<year>\d{4})"
SENTENCES = re.compile(r"[^.!?\n][^.!?\n]*[.!?]")
CLAIM_PATTERNS = (
    (
        re.compile(
            r"The (?P<environment>production|staging|sandbox) legacy session token lifetime is (?P<value>\d+ (?:seconds?|minutes?|hours?|days?))\.",
            re.IGNORECASE,
        ),
        "Auth API",
        "legacy_token_lifetime",
    ),
    (
        re.compile(
            r"The (?P<environment>production|staging|sandbox) (?P<subject>[A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,5}) checkout retry window is (?P<value>\d+ (?:seconds?|minutes?|hours?))\.",
            re.IGNORECASE,
        ),
        None,
        "checkout_retry_window",
    ),
    (
        re.compile(
            r"The (?P<environment>production|staging|sandbox) refund submission window is (?P<value>\d+ (?:seconds?|minutes?|hours?|days?))\.",
            re.IGNORECASE,
        ),
        "Refund Policy",
        "submission_window",
    ),
    (
        re.compile(
            r"The (?P<environment>production|staging|sandbox) (?P<subject>[A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,5}) refresh interval is (?P<value>\d+ (?:seconds?|minutes?|hours?))\.",
            re.IGNORECASE,
        ),
        None,
        "refresh_interval",
    ),
    (
        re.compile(
            r"(?P<environment>production|staging|sandbox) (?P<subject>[A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,5}) permits (?P<value>\d+) invoice lookups per batch\.",
            re.IGNORECASE,
        ),
        None,
        "batch_lookup_cap",
    ),
    (
        re.compile(
            rf"(?P<environment>Production|Staging|Sandbox) refunds require (?P<value>one|two|three|\d+) approvers? through {DATE}\.",
            re.IGNORECASE,
        ),
        "Refund Policy",
        "required_approvers",
    ),
    (
        re.compile(
            rf"(?P<environment>Production|Staging|Sandbox) refunds require (?P<value>one|two|three|\d+) approvers? from {DATE}\.",
            re.IGNORECASE,
        ),
        "Refund Policy",
        "required_approvers",
    ),
    (
        re.compile(
            r"The (?P<environment>production|staging|sandbox) (?P<subject>[A-Z][\w&'-]*(?: [A-Z][\w&'-]*){0,5}) queue holds an undelivered receipt for (?P<value>\d+ (?:seconds?|minutes?|hours?|days?))\.",
            re.IGNORECASE,
        ),
        None,
        "retention",
    ),
)
FRESHNESS = re.compile(
    rf"Review this (?P<subject>[\w &'-]+?) by {DATE_WITHOUT_UTC} at (?P<hour>\d{{1,2}}):(?P<minute>\d{{2}}) UTC\.",
    re.IGNORECASE,
)
MONTHS = {
    name.lower(): number
    for number, name in enumerate(
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        start=1,
    )
}


@dataclass(frozen=True)
class Claim:
    start: int
    end: int
    subject_entity_id: str
    property: str | None
    value: str | None
    environment: str | None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    review_due_at: datetime | None = None


def canonical_claim_subject(subject: str, property_name: str, environment: str) -> str:
    # Versions indexed before Auth API became the canonical subject store Auth.
    if (
        property_name == "legacy_token_lifetime"
        and subject == system(f"{environment} Auth").id
    ):
        return system(f"{environment} Auth API").id
    return subject


def parsed_date(match: re.Match[str]) -> datetime:
    return datetime(
        int(match["year"]),
        MONTHS[match["month"].lower()],
        int(match["day"]),
        tzinfo=UTC,
    )


def extract_claims(text: str) -> list[Claim]:
    claims = []
    for sentence in SENTENCES.finditer(text):
        raw = sentence.group().strip()
        if len(raw) > 1200:
            continue
        start = (
            sentence.start() + len(sentence.group()) - len(sentence.group().lstrip())
        )
        end = start + len(raw)
        for pattern, fixed_subject, property_name in CLAIM_PATTERNS:
            match = pattern.fullmatch(raw)
            if not match:
                continue
            environment = match["environment"].lower()
            subject_name = fixed_subject or match.groupdict().get("subject")
            if subject_name is None:
                continue
            entity = system(f"{environment} {subject_name}")
            effective_from = effective_to = None
            if property_name == "required_approvers":
                try:
                    date = parsed_date(match)
                except (KeyError, ValueError):
                    break
                if "through" in raw.casefold():
                    effective_to = date + timedelta(days=1)
                else:
                    effective_from = date
            claims.append(
                Claim(
                    start,
                    end,
                    entity.id,
                    property_name,
                    " ".join(match["value"].casefold().split()),
                    environment,
                    effective_from,
                    effective_to,
                )
            )
            break
        else:
            due = FRESHNESS.fullmatch(raw)
            if due:
                try:
                    due_at = parsed_date(due).replace(
                        hour=int(due["hour"]), minute=int(due["minute"])
                    )
                except (KeyError, ValueError):
                    continue
                subject = " ".join(due["subject"].split()).title()
                # This stable synthetic document entity makes the dated source
                # discoverable without treating its title as a claim value.
                entity = Entity(subject, "document", None)
                claims.append(
                    Claim(start, end, entity.id, None, None, None, review_due_at=due_at)
                )
    return claims
