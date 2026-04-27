"""Structured data models for the humanities writing pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class SourceRecord:
    title: str
    authors: tuple[str, ...] = ()
    year: str = ""
    venue: str = ""
    doi: str = ""
    url: str = ""
    file_path: str = ""
    language: str = ""
    source_type: str = "local"
    cite_key: str = ""
    abstract: str = ""
    keywords: tuple[str, ...] = ()
    extraction_status: str = "metadata_excerpt"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EvidenceCard:
    card_id: str
    cite_key: str
    excerpt: str
    locator: str = ""
    related_topic: str = ""
    argument_hint: str = ""
    source_title: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ArgumentNode:
    node_id: str
    claim: str
    evidence_refs: tuple[str, ...] = ()
    citation_keys: tuple[str, ...] = ()
    risk: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class HumanitiesPaperSpec:
    title: str = ""
    abstract: str = ""
    keywords: tuple[str, ...] = ()
    introduction: str = ""
    literature_review: str = ""
    theory_frame: str = ""
    body_sections: tuple[str, ...] = field(default_factory=tuple)
    conclusion: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
