import json
import re
from bisect import bisect_left
from dataclasses import dataclass
from itertools import islice
from uuid import NAMESPACE_URL, uuid5

import yaml
from yaml.events import AliasEvent
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

FORMAT = "backstage_yaml"
MAX_DESCRIPTORS = 50
MAX_DEPTH = 64
STRING_TAG = "tag:yaml.org,2002:str"
CATALOG = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
NAME = r"[a-z0-9]+(?:[-_.][a-z0-9]+)*"
REF = re.compile(rf"(?:(?P<kind>{NAME}):)?(?:(?P<namespace>{NAME})/)?(?P<name>{NAME})")
ENVIRONMENTS = {"production", "staging", "sandbox"}
KINDS = {"component": "system", "api": "system", "group": "team"}
SUBSTITUTIONS = {"$text", "$json", "$yaml"}


class InvalidSnapshot(ValueError):
    pass


class InvalidYaml(ValueError):
    pass


class InlineLoader(yaml.SafeLoader):
    def __init__(self, stream):
        super().__init__(stream)
        self.depth = 0

    def compose_node(self, parent, index):
        event = self.peek_event()
        if (
            isinstance(event, AliasEvent)
            or getattr(event, "tag", None) is not None
            or self.depth >= MAX_DEPTH
        ):
            raise InvalidSnapshot
        self.depth += 1
        try:
            return super().compose_node(parent, index)
        finally:
            self.depth -= 1

    def compose_mapping_node(self, anchor):
        node = super().compose_mapping_node(anchor)
        keys = set()
        for key, _ in node.value:
            if (
                not isinstance(key, ScalarNode)
                or key.value in keys
                or key.value == "<<"
                or key.value in SUBSTITUTIONS
            ):
                raise InvalidSnapshot
            keys.add(key.value)
        return node


@dataclass(frozen=True)
class EntityRef:
    kind: str
    namespace: str
    name: str

    def entity(self, catalog: str, environment: str) -> dict:
        identity = json.dumps(
            [
                "aignite:backstage",
                catalog,
                self.kind,
                self.namespace,
                self.name,
                environment,
            ],
            separators=(",", ":"),
        )
        return {
            "id": f"ent_{uuid5(NAMESPACE_URL, identity).hex}",
            "name": f"{self.kind}:{self.namespace}/{self.name}",
            "kind": KINDS[self.kind],
            "environment": environment,
            "aliases": [],
        }


@dataclass(frozen=True)
class CatalogAssertion:
    source: EntityRef
    target: EntityRef
    relation: str
    field_path: str
    start_char: int
    end_char: int
    start_line: int
    end_line: int


@dataclass(frozen=True)
class Snapshot:
    catalog: str
    environment: str
    entities: dict[EntityRef, dict]
    name_spans: dict[EntityRef, tuple[int, int]]
    assertions: list[CatalogAssertion]
    related_work: list[CatalogAssertion]

    @property
    def source_key(self) -> str:
        return f"{self.catalog}:{self.environment}"


def mapping(node) -> dict:
    if not isinstance(node, MappingNode):
        raise InvalidSnapshot
    return {key.value: value for key, value in node.value}


def string(node) -> str:
    if not isinstance(node, ScalarNode) or node.tag != STRING_TAG:
        raise InvalidSnapshot
    return node.value


def name(node) -> str:
    value = string(node)
    if not value.isascii() or len(value) > 63 or not re.fullmatch(NAME, value.lower()):
        raise InvalidSnapshot
    return value.lower()


def reference(node, namespace: str, default_kind: str | None = None) -> EntityRef:
    value = string(node)
    if len(value) > 191 or not value.isascii():
        raise InvalidSnapshot
    match = REF.fullmatch(value.lower())
    if not match or any(len(part) > 63 for part in match.groups() if part):
        raise InvalidSnapshot
    kind = match["kind"] or default_kind
    if kind is None:
        raise InvalidSnapshot
    return EntityRef(kind, match["namespace"] or namespace, match["name"])


def assertion(source, target, relation, field_path, node, newlines):
    start, end = node.start_mark.index, node.end_mark.index
    return CatalogAssertion(
        source,
        target,
        relation,
        field_path,
        start,
        end,
        bisect_left(newlines, start) + 1,
        bisect_left(newlines, end) + 1,
    )


def parse(text: str) -> Snapshot:
    stream = yaml.compose_all(text, Loader=InlineLoader)
    try:
        documents = list(islice(stream, MAX_DESCRIPTORS + 2))
    except yaml.YAMLError as exc:
        raise InvalidYaml from exc
    finally:
        stream.close()
    if not documents or len(documents) > MAX_DESCRIPTORS + 1:
        raise InvalidSnapshot
    header = mapping(documents[0])
    if header.keys() != {"version", "catalog", "environment"}:
        raise InvalidSnapshot
    catalog = string(header["catalog"])
    environment = string(header["environment"])
    if (
        string(header["version"]) != "1"
        or not CATALOG.fullmatch(catalog)
        or environment not in ENVIRONMENTS
    ):
        raise InvalidSnapshot

    # Evidence lines are relative to canonical source text. The YAML parser
    # also counts Unicode separators, so use its offsets with our line breaks.
    newlines = [offset for offset, character in enumerate(text) if character == "\n"]
    entities = {}
    name_spans = {}
    assertions = []
    related_work = []
    for index, document in enumerate(documents[1:], start=1):
        fields = mapping(document)
        kind = name(fields.get("kind"))
        if (
            string(fields.get("apiVersion")) != "backstage.io/v1alpha1"
            or kind not in KINDS
        ):
            raise InvalidSnapshot
        metadata = mapping(fields.get("metadata"))
        namespace = (
            name(metadata["namespace"]) if "namespace" in metadata else "default"
        )
        source = EntityRef(kind, namespace, name(metadata.get("name")))
        if source in entities:
            raise InvalidSnapshot
        entities[source] = source.entity(catalog, environment)
        marker = metadata["name"]
        name_spans[source] = (marker.start_mark.index, marker.end_mark.index)
        spec = mapping(fields.get("spec"))
        if kind in {"component", "api"} and "owner" in spec:
            node = spec["owner"]
            target = reference(node, namespace, "group")
            if target.kind == "group":
                assertions.append(
                    assertion(
                        source,
                        target,
                        "owned_by",
                        f"/{index}/spec/owner",
                        node,
                        newlines,
                    )
                )
        if kind == "component" and "dependsOn" in spec:
            dependencies = spec["dependsOn"]
            if not isinstance(dependencies, SequenceNode):
                raise InvalidSnapshot
            for position, node in enumerate(dependencies.value):
                target = reference(node, namespace)
                if target.kind in {"component", "api"}:
                    assertions.append(
                        assertion(
                            source,
                            target,
                            "depends_on",
                            f"/{index}/spec/dependsOn/{position}",
                            node,
                            newlines,
                        )
                    )

        if kind == "component":
            for field, relation in (
                ("consumesApis", "consumes_api"),
                ("providesApis", "provides_api"),
            ):
                references = spec.get(field)
                if not isinstance(references, SequenceNode):
                    continue
                for position, node in enumerate(references.value):
                    try:
                        target = reference(node, namespace, "api")
                    except InvalidSnapshot:
                        continue
                    if target.kind == "api":
                        related_work.append(
                            assertion(
                                source,
                                target,
                                relation,
                                f"/{index}/spec/{field}/{position}",
                                node,
                                newlines,
                            )
                        )

    return Snapshot(
        catalog,
        environment,
        entities,
        name_spans,
        [item for item in assertions if item.target in entities],
        [item for item in related_work if item.target in entities],
    )
