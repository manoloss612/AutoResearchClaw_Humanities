"""I/O contracts for humanities pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass

from researchclaw.humanities.stages import HumanitiesStage


@dataclass(frozen=True)
class HumanitiesStageContract:
    stage: HumanitiesStage
    input_files: tuple[str, ...]
    output_files: tuple[str, ...]
    dod: str


CONTRACTS: dict[HumanitiesStage, HumanitiesStageContract] = {
    HumanitiesStage.TOPIC_INIT: HumanitiesStageContract(
        HumanitiesStage.TOPIC_INIT,
        (),
        ("goal.md",),
        "中文研究论文写作目标、范围和成功标准明确。",
    ),
    HumanitiesStage.RESEARCH_QUESTION: HumanitiesStageContract(
        HumanitiesStage.RESEARCH_QUESTION,
        ("goal.md",),
        ("research_question.md",),
        "形成研究问题与中心论点雏形。",
    ),
    HumanitiesStage.MATERIAL_INTAKE: HumanitiesStageContract(
        HumanitiesStage.MATERIAL_INTAKE,
        ("research_question.md",),
        ("materials.jsonl",),
        "摄取本地一手文本、译本、语料或概念材料。",
    ),
    HumanitiesStage.LITERATURE_STRATEGY: HumanitiesStageContract(
        HumanitiesStage.LITERATURE_STRATEGY,
        ("research_question.md",),
        ("literature_strategy.json",),
        "生成围绕主题、概念、作者、作品和理论流派的检索策略。",
    ),
    HumanitiesStage.LITERATURE_COLLECT: HumanitiesStageContract(
        HumanitiesStage.LITERATURE_COLLECT,
        ("literature_strategy.json", "materials.jsonl"),
        ("sources.jsonl",),
        "汇总开放来源和本地资料为文献记录。",
    ),
    HumanitiesStage.LITERATURE_SCREEN: HumanitiesStageContract(
        HumanitiesStage.LITERATURE_SCREEN,
        ("sources.jsonl",),
        ("shortlist.jsonl",),
        "筛选相关、权威且可用于论证的文献。",
    ),
    HumanitiesStage.EVIDENCE_EXTRACT: HumanitiesStageContract(
        HumanitiesStage.EVIDENCE_EXTRACT,
        ("shortlist.jsonl", "materials.jsonl"),
        ("evidence_cards.jsonl",),
        "生成含摘录、位置和论证提示的证据卡。",
    ),
    HumanitiesStage.LITERATURE_REVIEW: HumanitiesStageContract(
        HumanitiesStage.LITERATURE_REVIEW,
        ("evidence_cards.jsonl",),
        ("literature_review.md",),
        "形成研究史和问题谱系综述。",
    ),
    HumanitiesStage.THEORY_FRAME: HumanitiesStageContract(
        HumanitiesStage.THEORY_FRAME,
        ("literature_review.md",),
        ("theory_frame.md",),
        "明确理论框架、核心概念和方法路径。",
    ),
    HumanitiesStage.ARGUMENT_BLUEPRINT: HumanitiesStageContract(
        HumanitiesStage.ARGUMENT_BLUEPRINT,
        ("theory_frame.md", "evidence_cards.jsonl"),
        ("argument_map.json",),
        "建立中心论点、分论点和证据映射。",
    ),
    HumanitiesStage.CLOSE_READING: HumanitiesStageContract(
        HumanitiesStage.CLOSE_READING,
        ("argument_map.json", "evidence_cards.jsonl"),
        ("close_reading.md",),
        "完成文本细读、概念分析或译本比较。",
    ),
    HumanitiesStage.PAPER_OUTLINE: HumanitiesStageContract(
        HumanitiesStage.PAPER_OUTLINE,
        ("argument_map.json", "close_reading.md"),
        ("paper_outline.md",),
        "生成中文研究论文详细大纲。",
    ),
    HumanitiesStage.PAPER_DRAFT: HumanitiesStageContract(
        HumanitiesStage.PAPER_DRAFT,
        ("paper_outline.md",),
        ("paper_draft.md",),
        "生成完整中文论文初稿。",
    ),
    HumanitiesStage.ARGUMENT_REVIEW: HumanitiesStageContract(
        HumanitiesStage.ARGUMENT_REVIEW,
        ("paper_draft.md", "argument_map.json", "evidence_cards.jsonl"),
        ("argument_review.json",),
        "检查论证、引用和文本证据质量。",
    ),
    HumanitiesStage.PEER_REVIEW: HumanitiesStageContract(
        HumanitiesStage.PEER_REVIEW,
        ("paper_draft.md", "argument_review.json"),
        ("peer_reviews.md",),
        "至少三位审稿人审核论文初稿并提出修改意见。",
    ),
    HumanitiesStage.REBUTTAL: HumanitiesStageContract(
        HumanitiesStage.REBUTTAL,
        ("paper_draft.md", "peer_reviews.md", "argument_review.json"),
        ("rebuttal.md", "paper_revised.md"),
        "根据审稿意见形成回应、修改策略和修订稿。",
    ),
    HumanitiesStage.PAPER_REVISION_EXPORT: HumanitiesStageContract(
        HumanitiesStage.PAPER_REVISION_EXPORT,
        ("paper_revised.md", "rebuttal.md"),
        ("paper_final.md", "references_gbt7714.md", "evidence_index.jsonl"),
        "形成可投稿论文终稿、GB/T 7714 参考文献和证据索引。",
    ),
}
