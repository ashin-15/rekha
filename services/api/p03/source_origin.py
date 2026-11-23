from typing import Literal

type SourceOrigin = Literal[
    "markdown_upload",
    "text_upload",
    "ticket_import",
    "message_import",
    "catalog_import",
]

ORIGIN_BY_KIND: dict[str, SourceOrigin] = {
    "markdown": "markdown_upload",
    "text": "text_upload",
    "ticket": "ticket_import",
    "message": "message_import",
    "backstage_yaml": "catalog_import",
}
KIND_BY_ORIGIN = {origin: kind for kind, origin in ORIGIN_BY_KIND.items()}

# Uploads share a document family. Classify them by the active version's
# format, and classify exported records by their document family.
SOURCE_KIND_SQL = "CASE WHEN v.format = 'export_json' THEN d.family ELSE v.format END"
