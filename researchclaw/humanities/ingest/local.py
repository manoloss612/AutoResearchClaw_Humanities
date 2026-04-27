"""Best-effort local source ingestion for humanities writing.

The first version intentionally uses stdlib-only parsing. Binary PDF and XLSX
files are represented as metadata-only records unless optional project
dependencies add richer extraction later.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
from pathlib import Path
from typing import Iterable

from researchclaw.humanities.models import EvidenceCard, SourceRecord


_TITLE_KEYS = ("title", "题名", "标题", "文献题名")
_AUTHOR_KEYS = ("author", "authors", "作者")
_YEAR_KEYS = ("year", "年份", "出版年")
_VENUE_KEYS = ("venue", "journal", "container-title", "出处", "期刊", "来源")
_ABSTRACT_KEYS = ("abstract", "摘要")
_KEYWORD_KEYS = ("keywords", "关键词")
_EXCERPT_KEYS = ("excerpt", "quote", "摘录", "引文", "备注", "note", "notes")


def ingest_local_sources(paths: Iterable[str]) -> tuple[list[SourceRecord], list[EvidenceCard]]:
    records: list[SourceRecord] = []
    evidence: list[EvidenceCard] = []
    for raw in paths:
        path = Path(raw).expanduser()
        if path.is_dir():
            child_records, child_evidence = ingest_local_sources(
                str(p) for p in sorted(path.iterdir()) if p.is_file()
            )
            records.extend(child_records)
            evidence.extend(child_evidence)
            continue
        if not path.exists():
            records.append(
                SourceRecord(
                    title=path.name,
                    file_path=str(path),
                    source_type="missing_local_file",
                    cite_key=_cite_key(path.stem),
                    extraction_status="missing",
                )
            )
            continue
        suffix = path.suffix.lower()
        if suffix in {".csv", ".tsv"}:
            rows = _read_delimited(path, delimiter="\t" if suffix == ".tsv" else ",")
            _append_rows(rows, path, records, evidence)
        elif suffix in {".bib"}:
            _append_bibtex(path, records, evidence)
        elif suffix in {".ris", ".enw"}:
            _append_ris(path, records, evidence)
        elif suffix in {".json", ".csljson"}:
            _append_json(path, records, evidence)
        elif suffix in {".txt", ".md"}:
            record = SourceRecord(
                title=path.stem,
                file_path=str(path),
                source_type="primary_text",
                cite_key=_cite_key(path.stem),
                extraction_status="text_excerpt",
            )
            records.append(record)
            text = _safe_read_text(path)
            if text:
                evidence.append(
                    EvidenceCard(
                        card_id=_card_id(record.cite_key, 1),
                        cite_key=record.cite_key,
                        excerpt=_first_excerpt(text),
                        locator="text:1",
                        related_topic="一手文本",
                        argument_hint="可作为文本细读或概念分析证据。",
                        source_title=record.title,
                    )
                )
        elif suffix == ".pdf":
            text = _safe_read_text(path)
            status = "text_excerpt" if text else "metadata_only"
            record = SourceRecord(
                title=path.stem,
                file_path=str(path),
                source_type="pdf",
                cite_key=_cite_key(path.stem),
                extraction_status=status,
            )
            records.append(record)
            if text:
                evidence.append(
                    EvidenceCard(
                        card_id=_card_id(record.cite_key, 1),
                        cite_key=record.cite_key,
                        excerpt=_first_excerpt(text),
                        locator="pdf:unknown-page",
                        related_topic="PDF 摘录",
                        argument_hint="PDF 文本可用于论证，页码需人工复核。",
                        source_title=record.title,
                    )
                )
        else:
            records.append(
                SourceRecord(
                    title=path.stem,
                    file_path=str(path),
                    source_type="local_file",
                    cite_key=_cite_key(path.stem),
                    extraction_status="metadata_only",
                )
            )
    return records, evidence


def _read_delimited(path: Path, *, delimiter: str) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle, delimiter=delimiter)]


def _append_rows(
    rows: list[dict[str, str]],
    path: Path,
    records: list[SourceRecord],
    evidence: list[EvidenceCard],
) -> None:
    for idx, row in enumerate(rows, start=1):
        record = _record_from_mapping(row, fallback_title=f"{path.stem}-{idx}", path=path)
        records.append(record)
        excerpt = _first_value(row, _EXCERPT_KEYS) or record.abstract
        if excerpt:
            evidence.append(
                EvidenceCard(
                    card_id=_card_id(record.cite_key, idx),
                    cite_key=record.cite_key,
                    excerpt=excerpt.strip(),
                    locator=str(row.get("page") or row.get("页码") or f"row:{idx}"),
                    related_topic=str(row.get("topic") or row.get("主题") or ""),
                    argument_hint=str(row.get("argument") or row.get("论证提示") or ""),
                    source_title=record.title,
                )
            )


def _append_bibtex(
    path: Path,
    records: list[SourceRecord],
    evidence: list[EvidenceCard],
) -> None:
    text = _safe_read_text(path)
    for match in re.finditer(r"@\w+\s*\{\s*([^,]+),(.*?)(?=\n@\w+\s*\{|\Z)", text, re.S):
        cite_key = match.group(1).strip()
        body = match.group(2)
        fields = {
            key.lower(): value.strip().strip("{}\"")
            for key, value in re.findall(r"(\w+)\s*=\s*[{\"\'](.*?)[}\"'],?", body, re.S)
        }
        title = fields.get("title") or cite_key
        records.append(
            SourceRecord(
                title=_clean_space(title),
                authors=tuple(_split_authors(fields.get("author", ""))),
                year=fields.get("year", ""),
                venue=fields.get("journal") or fields.get("booktitle", ""),
                doi=fields.get("doi", ""),
                url=fields.get("url", ""),
                file_path=str(path),
                source_type="bibtex",
                cite_key=cite_key,
                abstract=fields.get("abstract", ""),
                keywords=tuple(_split_keywords(fields.get("keywords", ""))),
            )
        )


def _append_ris(path: Path, records: list[SourceRecord], evidence: list[EvidenceCard]) -> None:
    entries = _safe_read_text(path).split("\nER  -")
    for idx, entry in enumerate(entries, start=1):
        if not entry.strip():
            continue
        fields: dict[str, list[str]] = {}
        for line in entry.splitlines():
            if len(line) >= 6 and line[2:6] == "  - ":
                fields.setdefault(line[:2], []).append(line[6:].strip())
        title = (fields.get("TI") or fields.get("T1") or [f"{path.stem}-{idx}"])[0]
        authors = tuple(fields.get("AU") or ())
        year = (fields.get("PY") or fields.get("Y1") or [""])[0][:4]
        cite_key = _cite_key(f"{authors[0] if authors else title}-{year}")
        records.append(
            SourceRecord(
                title=title,
                authors=authors,
                year=year,
                venue=(fields.get("JO") or fields.get("JF") or [""])[0],
                doi=(fields.get("DO") or [""])[0],
                url=(fields.get("UR") or [""])[0],
                file_path=str(path),
                source_type="ris",
                cite_key=cite_key,
                abstract=(fields.get("AB") or [""])[0],
            )
        )


def _append_json(path: Path, records: list[SourceRecord], evidence: list[EvidenceCard]) -> None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        records.append(
            SourceRecord(
                title=path.stem,
                file_path=str(path),
                source_type="json",
                cite_key=_cite_key(path.stem),
                extraction_status="metadata_only",
            )
        )
        return
    items = data if isinstance(data, list) else data.get("items", [data]) if isinstance(data, dict) else []
    for idx, item in enumerate(items, start=1):
        if isinstance(item, dict):
            records.append(_record_from_mapping(item, fallback_title=f"{path.stem}-{idx}", path=path))


def _record_from_mapping(row: dict[str, object], *, fallback_title: str, path: Path) -> SourceRecord:
    title = str(_first_value(row, _TITLE_KEYS) or fallback_title)
    authors_raw = str(_first_value(row, _AUTHOR_KEYS) or "")
    year = str(_first_value(row, _YEAR_KEYS) or "")
    cite_key = str(row.get("cite_key") or row.get("id") or _cite_key(f"{authors_raw}-{year}-{title}"))
    return SourceRecord(
        title=title,
        authors=tuple(_split_authors(authors_raw)),
        year=year,
        venue=str(_first_value(row, _VENUE_KEYS) or ""),
        doi=str(row.get("doi") or row.get("DOI") or ""),
        url=str(row.get("url") or row.get("URL") or ""),
        file_path=str(path),
        language=str(row.get("language") or row.get("语言") or ""),
        source_type=path.suffix.lower().lstrip(".") or "local",
        cite_key=cite_key,
        abstract=str(_first_value(row, _ABSTRACT_KEYS) or ""),
        keywords=tuple(_split_keywords(str(_first_value(row, _KEYWORD_KEYS) or ""))),
    )


def _first_value(row: dict[str, object], keys: tuple[str, ...]) -> object:
    lowered = {str(k).lower(): v for k, v in row.items()}
    for key in keys:
        if key in row and row[key]:
            return row[key]
        if key.lower() in lowered and lowered[key.lower()]:
            return lowered[key.lower()]
    return ""


def _safe_read_text(path: Path) -> str:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return path.read_text(encoding=encoding, errors="ignore")
        except OSError:
            return ""
        except UnicodeError:
            continue
    return ""


def _first_excerpt(text: str, limit: int = 500) -> str:
    cleaned = _clean_space(text)
    return cleaned[:limit]


def _clean_space(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _split_authors(raw: str) -> list[str]:
    if not raw:
        return []
    return [p.strip() for p in re.split(r"\s+and\s+|[;；、,，]", raw) if p.strip()]


def _split_keywords(raw: str) -> list[str]:
    if not raw:
        return []
    return [p.strip() for p in re.split(r"[;；、,，]", raw) if p.strip()]


def _cite_key(raw: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff]+", "_", raw).strip("_").lower()
    if cleaned:
        return cleaned[:48]
    return hashlib.sha1(raw.encode("utf-8", errors="ignore")).hexdigest()[:12]


def _card_id(cite_key: str, idx: int) -> str:
    return f"{cite_key}-e{idx:03d}"
