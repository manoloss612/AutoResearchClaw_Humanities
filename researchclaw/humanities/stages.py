"""Stage definitions for the humanities writing pipeline."""

from __future__ import annotations

from enum import Enum, IntEnum


class HumanitiesStage(IntEnum):
    TOPIC_INIT = 1
    RESEARCH_QUESTION = 2
    MATERIAL_INTAKE = 3
    LITERATURE_STRATEGY = 4
    LITERATURE_COLLECT = 5
    LITERATURE_SCREEN = 6
    EVIDENCE_EXTRACT = 7
    LITERATURE_REVIEW = 8
    THEORY_FRAME = 9
    ARGUMENT_BLUEPRINT = 10
    CLOSE_READING = 11
    PAPER_OUTLINE = 12
    PAPER_DRAFT = 13
    ARGUMENT_REVIEW = 14
    PEER_REVIEW = 15
    REBUTTAL = 16
    PAPER_REVISION_EXPORT = 17


class HumanitiesStageStatus(str, Enum):
    DONE = "done"
    FAILED = "failed"


STAGE_SEQUENCE: tuple[HumanitiesStage, ...] = tuple(HumanitiesStage)

NEXT_STAGE: dict[HumanitiesStage, HumanitiesStage | None] = {
    stage: STAGE_SEQUENCE[idx + 1] if idx + 1 < len(STAGE_SEQUENCE) else None
    for idx, stage in enumerate(STAGE_SEQUENCE)
}
