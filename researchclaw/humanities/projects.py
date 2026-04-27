"""Per-paper humanities project workspace scaffolding."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml


_MATERIAL_DIRS = (
    "primary_texts",
    "pdfs",
    "bibtex",
    "ris",
    "notes",
    "browser_exports",
)


def create_humanities_project(
    *,
    root: str | Path,
    slug: str,
    topic: str,
    force: bool = False,
) -> Path:
    """Create an isolated workspace for one humanities paper."""
    safe_slug = _slugify(slug)
    project_dir = Path(root) / "projects" / safe_slug
    if project_dir.exists() and not force and (project_dir / "config.yaml").exists():
        raise FileExistsError(f"Project already exists: {project_dir}")

    materials_dir = project_dir / "materials"
    for dirname in _MATERIAL_DIRS:
        (materials_dir / dirname).mkdir(parents=True, exist_ok=True)
    (project_dir / "artifacts").mkdir(parents=True, exist_ok=True)

    config = _project_config(topic)
    (project_dir / "config.yaml").write_text(
        yaml.dump(config, allow_unicode=True, sort_keys=False, width=120),
        encoding="utf-8",
    )
    (project_dir / "README.md").write_text(_readme(topic, safe_slug), encoding="utf-8")
    return project_dir


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^0-9A-Za-z._-]+", "-", value.strip()).strip("-").lower()
    return cleaned or "humanities-paper"


def _project_config(topic: str) -> dict[str, Any]:
    local_paths = [f"materials/{dirname}" for dirname in _MATERIAL_DIRS]
    return {
        "research_mode": "humanities",
        "project": {"name": "humanities-paper", "mode": "full-auto"},
        "research": {
            "topic": topic,
            "domains": ["literature", "philosophy", "translation"],
            "daily_paper_count": 10,
            "quality_threshold": 4.0,
        },
        "humanities": {
            "language": "zh-CN",
            "disciplines": ["literature", "philosophy", "translation"],
            "citation_style": "gbt7714",
            "paper_type": "research_article",
            "primary_text_policy": "user_first_with_open_fallback",
            "local_sources": {
                "paths": local_paths,
                "extract_level": "metadata_excerpt",
            },
            "database_adapters": {
                "cnki": False,
                "wanfang": False,
                "cqvip": False,
                "jstor": False,
                "project_muse": False,
            },
            "browser_search": {
                "enabled": False,
                "sources": ["google_scholar", "cnki", "wanfang", "jstor"],
                "download_pdfs": False,
                "export_citations": True,
                "max_results_per_source": 20,
                "output_dir": "materials/browser_exports",
            },
        },
        "runtime": {
            "timezone": "Asia/Shanghai",
            "max_parallel_tasks": 3,
            "approval_timeout_hours": 12,
            "retry_limit": 2,
        },
        "notifications": {"channel": "console"},
        "knowledge_base": {"backend": "markdown", "root": "docs/kb"},
        "openclaw_bridge": {},
        "llm": {
            "provider": "openai-compatible",
            "base_url": "https://api.openai.com/v1",
            "api_key_env": "OPENAI_API_KEY",
            "api_key": "",
            "primary_model": "gpt-4o",
            "fallback_models": ["gpt-4.1", "gpt-4o-mini"],
        },
        "web_search": {"enabled": True},
    }


def _readme(topic: str, slug: str) -> str:
    return (
        f"# {topic}\n\n"
        "This directory is an isolated ResearchClaw humanities paper project.\n\n"
        "Put paper-specific materials under `materials/`:\n\n"
        "- `primary_texts/`: primary texts, translations, excerpts\n"
        "- `pdfs/`: downloaded PDFs\n"
        "- `bibtex/`: BibTeX exports\n"
        "- `ris/`: RIS / EndNote exports\n"
        "- `notes/`: CSV/TSV notes and reading cards\n"
        "- `browser_exports/`: Browser Use search exports\n\n"
        "Run:\n\n"
        "```powershell\n"
        f"researchclaw run --config projects/{slug}/config.yaml "
        f"--output projects/{slug}/artifacts\n"
        "```\n"
    )
