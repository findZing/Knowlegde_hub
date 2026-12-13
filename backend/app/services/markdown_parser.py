"""Markdown parser for ID-backed wiki-links and footnote citations."""

import re
from dataclasses import dataclass
from uuid import UUID

# Matches [[article:<uuid>|Optional Label]] or [[source:<uuid>|Optional Label]]
_WIKILINK_RE = re.compile(
    r"\[\[(article|source):([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})(?:\|([^\]]+))?\]\]"
)

# Matches Markdown footnote definitions: [^key]: body text
_FOOTNOTE_DEF_RE = re.compile(r"^\[\^([A-Za-z0-9_-]+)\]:\s*(.+)$", re.MULTILINE)


@dataclass(slots=True)
class ParsedLinkRef:
    """Single parsed link reference extracted from Markdown."""

    target_type: str  # 'article' | 'source'
    target_id: UUID
    display_label: str
    link_kind: str  # 'wikilink' | 'footnote'
    footnote_key: str | None = None


@dataclass(slots=True)
class ParsedFootnoteDef:
    """Parsed footnote definition line with optional linked source ID."""

    key: str
    raw_text: str
    source_id: UUID | None = None


def parse_markdown_references(
    markdown_text: str,
) -> tuple[list[ParsedLinkRef], list[ParsedFootnoteDef]]:
    """Extract wiki-links, footnote definitions, and linked source citations from Markdown.

    Args:
        markdown_text: Raw Markdown body of an article.

    Returns:
        tuple[list[ParsedLinkRef], list[ParsedFootnoteDef]]: Deduplicated link references
        and parsed footnote definitions.
    """
    footnotes: list[ParsedFootnoteDef] = []
    line_to_fn_key: dict[int, str] = {}

    for match in _FOOTNOTE_DEF_RE.finditer(markdown_text):
        key = match.group(1)
        body = match.group(2).strip()
        line_idx = markdown_text[: match.start()].count("\n")
        line_to_fn_key[line_idx] = key

        linked_source_id: UUID | None = None
        inner = _WIKILINK_RE.search(body)
        if inner and inner.group(1).lower() == "source":
            linked_source_id = UUID(inner.group(2))

        footnotes.append(ParsedFootnoteDef(key=key, raw_text=body, source_id=linked_source_id))

    refs: list[ParsedLinkRef] = []
    seen: set[tuple[str, UUID, str, str | None]] = set()

    for match in _WIKILINK_RE.finditer(markdown_text):
        target_type = match.group(1).lower()
        target_uuid = UUID(match.group(2))
        label = (match.group(3) or str(target_uuid)).strip()[:300]
        line_idx = markdown_text[: match.start()].count("\n")
        fn_key = line_to_fn_key.get(line_idx)
        link_kind = "footnote" if fn_key is not None else "wikilink"

        dedup_key = (target_type, target_uuid, link_kind, fn_key)
        if dedup_key in seen:
            continue
        seen.add(dedup_key)
        refs.append(
            ParsedLinkRef(
                target_type=target_type,
                target_id=target_uuid,
                display_label=label,
                link_kind=link_kind,
                footnote_key=fn_key,
            )
        )

    return refs, footnotes
