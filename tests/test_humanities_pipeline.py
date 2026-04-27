import json
from pathlib import Path

from researchclaw.config import RCConfig
from researchclaw.humanities.runner import execute_pipeline, read_checkpoint
from researchclaw.humanities.stages import HumanitiesStage


def _config(tmp_path: Path) -> RCConfig:
    data = {
        "research_mode": "humanities",
        "project": {"name": "demo", "mode": "full-auto"},
        "research": {"topic": "《等待戈多》的二元结构", "domains": ["literature"]},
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
            "local_sources": {"paths": [], "extract_level": "metadata_excerpt"},
        },
    }
    return RCConfig.from_dict(data, project_root=tmp_path, check_paths=False)


def test_humanities_pipeline_runs_all_stages_with_fallback_llm(
    tmp_path: Path,
    monkeypatch,
) -> None:
    from researchclaw.humanities import executor as humanities_executor

    monkeypatch.setattr(
        humanities_executor,
        "_llm_text",
        lambda _config, _stage_name, fallback, **_kwargs: fallback,
    )
    run_dir = tmp_path / "run"
    run_dir.mkdir()

    results = execute_pipeline(
        run_dir=run_dir,
        run_id="rc-test",
        config=_config(tmp_path),
        from_stage=HumanitiesStage.TOPIC_INIT,
    )

    assert len(results) == 17
    assert all(r.status.value == "done" for r in results)
    assert (run_dir / "stage-15" / "peer_reviews.md").exists()
    assert (run_dir / "stage-16" / "rebuttal.md").exists()
    assert (run_dir / "stage-17" / "paper_final.md").exists()
    assert (run_dir / "stage-17" / "references_gbt7714.md").exists()
    assert read_checkpoint(run_dir) is None


def test_humanities_resume_checkpoint_returns_next_stage(tmp_path: Path) -> None:
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "checkpoint.json").write_text(
        json.dumps(
            {
                "last_completed_stage": int(HumanitiesStage.ARGUMENT_BLUEPRINT),
                "last_completed_name": "ARGUMENT_BLUEPRINT",
            }
        ),
        encoding="utf-8",
    )

    assert read_checkpoint(run_dir) == HumanitiesStage.CLOSE_READING
