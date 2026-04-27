"""Runner for the humanities writing pipeline."""

from __future__ import annotations

import json
import os
import tempfile
import time as _time
from datetime import datetime, timezone
from pathlib import Path

from researchclaw.config import RCConfig
from researchclaw.humanities.executor import HumanitiesStageResult, execute_stage
from researchclaw.humanities.stages import (
    STAGE_SEQUENCE,
    HumanitiesStage,
    HumanitiesStageStatus,
)


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read_checkpoint(run_dir: Path) -> HumanitiesStage | None:
    cp_path = run_dir / "checkpoint.json"
    if not cp_path.exists():
        return None
    try:
        data = json.loads(cp_path.read_text(encoding="utf-8"))
        last_num = data.get("last_completed_stage")
        for i, stage in enumerate(STAGE_SEQUENCE):
            if int(stage) == int(last_num):
                return STAGE_SEQUENCE[i + 1] if i + 1 < len(STAGE_SEQUENCE) else None
    except (json.JSONDecodeError, TypeError, ValueError):
        return None
    return None


def _write_checkpoint(run_dir: Path, stage: HumanitiesStage, run_id: str) -> None:
    checkpoint = {
        "pipeline": "humanities",
        "last_completed_stage": int(stage),
        "last_completed_name": stage.name,
        "run_id": run_id,
        "timestamp": _utcnow_iso(),
    }
    fd, tmp_path = tempfile.mkstemp(dir=run_dir, suffix=".tmp", prefix="checkpoint_")
    try:
        with open(fd, "w", encoding="utf-8") as handle:
            handle.write(json.dumps(checkpoint, ensure_ascii=False, indent=2))
        Path(tmp_path).replace(run_dir / "checkpoint.json")
    except BaseException:
        try:
            os.close(fd)
        except OSError:
            pass
        Path(tmp_path).unlink(missing_ok=True)
        raise


def _write_heartbeat(run_dir: Path, stage: HumanitiesStage, run_id: str) -> None:
    heartbeat = {
        "pipeline": "humanities",
        "pid": os.getpid(),
        "last_stage": int(stage),
        "last_stage_name": stage.name,
        "run_id": run_id,
        "timestamp": _utcnow_iso(),
    }
    (run_dir / "heartbeat.json").write_text(
        json.dumps(heartbeat, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def execute_pipeline(
    *,
    run_dir: Path,
    run_id: str,
    config: RCConfig,
    from_stage: HumanitiesStage = HumanitiesStage.TOPIC_INIT,
) -> list[HumanitiesStageResult]:
    results: list[HumanitiesStageResult] = []
    started = False
    total = len(STAGE_SEQUENCE)

    for stage in STAGE_SEQUENCE:
        if stage == from_stage:
            started = True
        if not started:
            continue

        prefix = f"[{run_id}] Humanities Stage {int(stage):02d}/{total}"
        print(f"{prefix} {stage.name} - running...")
        t0 = _time.monotonic()
        result = execute_stage(stage, run_dir=run_dir, run_id=run_id, config=config)
        elapsed = _time.monotonic() - t0
        results.append(result)
        if result.status == HumanitiesStageStatus.DONE:
            _write_checkpoint(run_dir, stage, run_id)
            arts = ", ".join(result.artifacts) if result.artifacts else "none"
            print(f"{prefix} {stage.name} - done ({elapsed:.1f}s) -> {arts}")
        else:
            print(f"{prefix} {stage.name} - FAILED ({elapsed:.1f}s) - {result.error}")
            break
        _write_heartbeat(run_dir, stage, run_id)

    summary = {
        "pipeline": "humanities",
        "run_id": run_id,
        "stages_executed": len(results),
        "stages_done": sum(1 for r in results if r.status == HumanitiesStageStatus.DONE),
        "stages_failed": sum(1 for r in results if r.status == HumanitiesStageStatus.FAILED),
        "from_stage": int(from_stage),
        "final_stage": int(results[-1].stage) if results else int(from_stage),
        "final_status": results[-1].status.value if results else "no_stages",
        "generated": _utcnow_iso(),
    }
    (run_dir / "pipeline_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return results
