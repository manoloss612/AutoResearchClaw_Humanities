from pathlib import Path

from researchclaw.config import RCConfig, validate_config


def _humanities_config() -> dict[str, object]:
    return {
        "research_mode": "humanities",
        "project": {"name": "humanities-demo", "mode": "full-auto"},
        "research": {"topic": "翻译中的主体性问题", "domains": ["translation"]},
        "runtime": {"timezone": "Asia/Shanghai"},
        "notifications": {"channel": "console"},
        "knowledge_base": {"backend": "markdown", "root": "docs/kb"},
        "openclaw_bridge": {},
        "llm": {
            "provider": "openai-compatible",
            "base_url": "http://127.0.0.1:9/v1",
            "api_key_env": "TEST_KEY",
        },
        "humanities": {
            "language": "zh-CN",
            "disciplines": ["literature", "philosophy", "translation"],
            "citation_style": "gbt7714",
            "paper_type": "research_article",
            "primary_text_policy": "user_first_with_open_fallback",
            "local_sources": {"paths": ["materials/a.bib"], "extract_level": "metadata_excerpt"},
            "database_adapters": {"cnki": True, "jstor": True},
        },
    }


def test_humanities_config_loads_without_experiment_section(tmp_path: Path) -> None:
    cfg = RCConfig.from_dict(_humanities_config(), project_root=tmp_path, check_paths=False)

    assert cfg.research_mode == "humanities"
    assert cfg.humanities.language == "zh-CN"
    assert cfg.humanities.citation_style == "gbt7714"
    assert cfg.humanities.local_sources.paths == ("materials/a.bib",)
    assert cfg.humanities.database_adapters.cnki is True


def test_humanities_mode_does_not_validate_legacy_experiment_fields(tmp_path: Path) -> None:
    data = _humanities_config()
    data["experiment"] = {"mode": "not-a-real-mode", "metric_direction": "sideways"}

    result = validate_config(data, project_root=tmp_path, check_paths=False)

    assert result.ok is True


def test_legacy_stem_still_validates_experiment_fields(tmp_path: Path) -> None:
    data = _humanities_config()
    data["research_mode"] = "legacy_stem"
    data["experiment"] = {"mode": "not-a-real-mode"}

    result = validate_config(data, project_root=tmp_path, check_paths=False)

    assert result.ok is False
    assert "Invalid experiment.mode: not-a-real-mode" in result.errors
