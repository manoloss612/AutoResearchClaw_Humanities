"""Bridge between Browser Use exports and humanities literature collection.

The project runtime cannot drive the Codex in-app Browser Use plugin directly.
Instead, this adapter writes explicit browser-search tasks and ingests exported
JSON/JSONL/CSV results placed in the configured browser export directory.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from researchclaw.config import RCConfig
from researchclaw.humanities.browser_search.sources import build_search_tasks
from researchclaw.humanities.models import SourceRecord


class BrowserSearchAdapter:
    def __init__(self, config: RCConfig, *, base_dir: str | Path | None = None) -> None:
        self.config = config
        self.base_dir = Path(base_dir) if base_dir is not None else Path.cwd()

    @property
    def output_dir(self) -> Path:
        configured = Path(self.config.humanities.browser_search.output_dir).expanduser()
        if configured.is_absolute():
            return configured
        return self.base_dir / configured

    def prepare_tasks(self) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        tasks = build_search_tasks(
            self.config.research.topic,
            self.config.humanities.browser_search.sources,
            self.config.humanities.browser_search.max_results_per_source,
        )
        target = self.output_dir / "browser_search_tasks.json"
        target.write_text(json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    def collect_exports(self) -> list[SourceRecord]:
        if not self.config.humanities.browser_search.enabled:
            return []
        self.prepare_tasks()
        records: list[SourceRecord] = []
        for path in sorted(self.output_dir.glob("*")):
            if path.name == "browser_search_tasks.json":
                continue
            if path.suffix.lower() == ".jsonl":
                records.extend(self._read_jsonl(path))
            elif path.suffix.lower() == ".json":
                records.extend(self._read_json(path))
            elif path.suffix.lower() in {".csv", ".tsv"}:
                records.extend(self._read_delimited(path))
        return records

    def _read_jsonl(self, path: Path) -> list[SourceRecord]:
        records: list[SourceRecord] = []
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                records.append(self._record_from_mapping(item, path))
        return records

    def _read_json(self, path: Path) -> list[SourceRecord]:
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
        except json.JSONDecodeError:
            return []
        if isinstance(data, list):
            items = data
        elif isinstance(data, dict):
            items = data.get("results", data.get("items", [data]))
        else:
            items = []
        return [
            self._record_from_mapping(item, path)
            for item in items
            if isinstance(item, dict)
        ]

    def _read_delimited(self, path: Path) -> list[SourceRecord]:
        delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            return [
                self._record_from_mapping(dict(row), path)
                for row in csv.DictReader(handle, delimiter=delimiter)
            ]

    def _record_from_mapping(self, item: dict[str, Any], path: Path) -> SourceRecord:
        source = str(item.get("source") or item.get("database") or path.stem)
        title = str(item.get("title") or item.get("题名") or item.get("标题") or "Untitled browser result")
        authors_raw = item.get("authors") or item.get("author") or item.get("作者") or ()
        if isinstance(authors_raw, str):
            authors = tuple(a.strip() for a in authors_raw.replace("；", ";").split(";") if a.strip())
        elif isinstance(authors_raw, list):
            authors = tuple(str(a).strip() for a in authors_raw if str(a).strip())
        else:
            authors = ()
        cite_key = str(item.get("cite_key") or item.get("id") or _cite_key(title))
        return SourceRecord(
            title=title,
            authors=authors,
            year=str(item.get("year") or item.get("年份") or ""),
            venue=str(item.get("venue") or item.get("journal") or item.get("来源") or ""),
            doi=str(item.get("doi") or ""),
            url=str(item.get("url") or item.get("link") or ""),
            file_path=str(path),
            language=str(item.get("language") or item.get("语言") or ""),
            source_type=f"browser_{source}",
            cite_key=cite_key,
            abstract=str(item.get("abstract") or item.get("摘要") or ""),
            keywords=tuple(str(item.get("keywords") or item.get("关键词") or "").split(";"))
            if item.get("keywords") or item.get("关键词")
            else (),
            extraction_status="browser_export",
        )


def _cite_key(title: str) -> str:
    cleaned = "".join(ch.lower() if ch.isalnum() else "_" for ch in title).strip("_")
    return cleaned[:48] or "browser_result"
