import json
from pathlib import Path

from researchclaw.config import RCConfig
from researchclaw.humanities.browser_search.adapter import BrowserSearchAdapter
from researchclaw.humanities.executor import execute_stage
from researchclaw.humanities.stages import HumanitiesStage


def _config(tmp_path: Path, exports_dir: Path) -> RCConfig:
    data = {
        "research_mode": "humanities",
        "project": {"name": "browser-demo", "mode": "full-auto"},
        "research": {"topic": "翻译主体性", "domains": ["translation"]},
        "runtime": {"timezone": "Asia/Shanghai"},
        "notifications": {"channel": "console"},
        "knowledge_base": {"backend": "markdown", "root": "docs/kb"},
        "openclaw_bridge": {},
        "llm": {
            "provider": "openai-compatible",
            "base_url": "http://127.0.0.1:9/v1",
            "api_key_env": "TEST_KEY",
        },
        "web_search": {"enabled": False},
        "humanities": {
            "browser_search": {
                "enabled": True,
                "sources": ["google_scholar", "cnki"],
                "max_results_per_source": 5,
                "output_dir": str(exports_dir),
            }
        },
    }
    return RCConfig.from_dict(data, project_root=tmp_path, check_paths=False)


def test_browser_search_adapter_reads_browser_export_jsonl(tmp_path: Path) -> None:
    exports_dir = tmp_path / "materials" / "browser_exports"
    exports_dir.mkdir(parents=True)
    (exports_dir / "results.jsonl").write_text(
        json.dumps(
            {
                "title": "翻译主体性研究",
                "authors": ["张三"],
                "year": "2024",
                "venue": "翻译研究",
                "url": "https://example.invalid/paper",
                "source": "cnki",
                "abstract": "关于翻译主体性的论文。",
                "cite_key": "zhang2024subjectivity",
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    records = BrowserSearchAdapter(_config(tmp_path, exports_dir)).collect_exports()

    assert len(records) == 1
    assert records[0].title == "翻译主体性研究"
    assert records[0].source_type == "browser_cnki"
    assert records[0].cite_key == "zhang2024subjectivity"


def test_literature_collect_includes_browser_exports(tmp_path: Path) -> None:
    exports_dir = tmp_path / "materials" / "browser_exports"
    exports_dir.mkdir(parents=True)
    (exports_dir / "results.jsonl").write_text(
        json.dumps({"title": "浏览器检索文献", "source": "google_scholar"}, ensure_ascii=False)
        + "\n",
        encoding="utf-8",
    )
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    stage3 = run_dir / "stage-03"
    stage3.mkdir()
    (stage3 / "materials.jsonl").write_text("", encoding="utf-8")

    result = execute_stage(
        HumanitiesStage.LITERATURE_COLLECT,
        run_dir=run_dir,
        run_id="browser-test",
        config=_config(tmp_path, exports_dir),
    )

    assert result.status.value == "done"
    sources = (run_dir / "stage-05" / "sources.jsonl").read_text(encoding="utf-8")
    assert "浏览器检索文献" in sources
    assert "browser_google_scholar" in sources
