"""Stage executors for the humanities writing pipeline."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from researchclaw.config import RCConfig
from researchclaw.humanities.contracts import CONTRACTS
from researchclaw.humanities.ingest import ingest_local_sources
from researchclaw.humanities.models import ArgumentNode, EvidenceCard, SourceRecord
from researchclaw.humanities.quality import write_argument_review
from researchclaw.humanities.stages import HumanitiesStage, HumanitiesStageStatus
from researchclaw.prompts import PromptManager


@dataclass(frozen=True)
class HumanitiesStageResult:
    stage: HumanitiesStage
    status: HumanitiesStageStatus
    artifacts: tuple[str, ...]
    error: str | None = None


def execute_stage(
    stage: HumanitiesStage,
    *,
    run_dir: Path,
    run_id: str,
    config: RCConfig,
) -> HumanitiesStageResult:
    stage_dir = run_dir / f"stage-{int(stage):02d}"
    stage_dir.mkdir(parents=True, exist_ok=True)
    try:
        result = _EXECUTORS[stage](stage_dir, run_dir, run_id, config)
        _write_stage_meta(stage_dir, stage, run_id, result)
        return result
    except Exception as exc:  # noqa: BLE001
        result = HumanitiesStageResult(
            stage=stage,
            status=HumanitiesStageStatus.FAILED,
            artifacts=(),
            error=str(exc),
        )
        _write_stage_meta(stage_dir, stage, run_id, result)
        return result


def _utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _write_stage_meta(
    stage_dir: Path,
    stage: HumanitiesStage,
    run_id: str,
    result: HumanitiesStageResult,
) -> None:
    contract = CONTRACTS[stage]
    meta = {
        "stage_id": f"{int(stage):02d}-{stage.name.lower()}",
        "run_id": run_id,
        "status": result.status.value,
        "output_artifacts": list(result.artifacts),
        "contract_outputs": list(contract.output_files),
        "error": result.error,
        "ts": _utcnow_iso(),
    }
    (stage_dir / "decision.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _prompt_manager(config: RCConfig) -> PromptManager:
    custom = config.prompts.custom_file
    if custom:
        return PromptManager(custom)
    default = Path(__file__).resolve().parents[2] / "prompts.humanities.zh-CN.yaml"
    return PromptManager(default if default.exists() else None)


def _llm_text(config: RCConfig, stage_name: str, fallback: str, **kwargs: Any) -> str:
    pm = _prompt_manager(config)
    if not pm.has_stage(stage_name):
        return fallback
    prompt = pm.for_stage(stage_name, **kwargs)
    try:
        from researchclaw.llm import create_llm_client

        client = create_llm_client(config)
        response = client.chat(
            [{"role": "user", "content": prompt.user}],
            system=prompt.system,
            max_tokens=prompt.max_tokens,
            json_mode=prompt.json_mode,
        )
        content = getattr(response, "content", "")
        return content.strip() or fallback
    except Exception:  # noqa: BLE001
        return fallback


def _read_prior(run_dir: Path, filename: str) -> str:
    for stage_dir in sorted(run_dir.glob("stage-*"), reverse=True):
        candidate = stage_dir / filename
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8")
    return ""


def _read_jsonl(run_dir: Path, filename: str) -> list[dict[str, Any]]:
    text = _read_prior(run_dir, filename)
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        if line.strip():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(item, dict):
                rows.append(item)
    return rows


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.write_text(
        "\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + ("\n" if rows else ""),
        encoding="utf-8",
    )


def _disciplines(config: RCConfig) -> str:
    return "、".join(config.humanities.disciplines)


def _topic_init(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    fallback = (
        f"# 研究目标\n\n题目：{config.research.topic}\n\n"
        f"学科范围：{_disciplines(config)}。\n\n"
        "目标：形成一篇中文人文社科研究论文，围绕明确问题展开论证，"
        "以一手文本和二手文献支撑判断。\n"
    )
    text = _llm_text(
        config,
        "topic_init",
        fallback,
        topic=config.research.topic,
        disciplines=_disciplines(config),
        project_name=config.project.name,
        quality_threshold=config.research.quality_threshold,
    )
    (stage_dir / "goal.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.TOPIC_INIT, HumanitiesStageStatus.DONE, ("goal.md",))


def _research_question(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    goal = _read_prior(run_dir, "goal.md")
    fallback = (
        "# 研究问题\n\n"
        f"核心问题：{config.research.topic} 如何通过文本、概念与研究史被重新阐释？\n\n"
        "中心论点雏形：本文将通过一手材料细读与二手文献对话，提出一个可论证的解释框架。\n"
    )
    text = _llm_text(config, "research_question", fallback, topic=config.research.topic, goal=goal)
    (stage_dir / "research_question.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.RESEARCH_QUESTION, HumanitiesStageStatus.DONE, ("research_question.md",))


def _material_intake(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    records, evidence = ingest_local_sources(config.humanities.local_sources.paths)
    if not records:
        records = [
            SourceRecord(
                title=config.research.topic,
                source_type="topic_placeholder",
                cite_key="primary_topic",
                extraction_status="metadata_only",
            )
        ]
    _write_jsonl(stage_dir / "materials.jsonl", [r.to_dict() for r in records])
    if evidence:
        _write_jsonl(stage_dir / "material_evidence.jsonl", [e.to_dict() for e in evidence])
        artifacts = ("materials.jsonl", "material_evidence.jsonl")
    else:
        artifacts = ("materials.jsonl",)
    return HumanitiesStageResult(HumanitiesStage.MATERIAL_INTAKE, HumanitiesStageStatus.DONE, artifacts)


def _literature_strategy(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    research_question = _read_prior(run_dir, "research_question.md")
    strategy = {
        "topic": config.research.topic,
        "language": config.humanities.language,
        "disciplines": list(config.humanities.disciplines),
        "query_groups": [
            {"name": "核心主题", "queries": [config.research.topic, f"{config.research.topic} 研究"]},
            {"name": "理论框架", "queries": [f"{config.research.topic} 理论", f"{config.research.topic} 概念"]},
            {"name": "文本与译本", "queries": [f"{config.research.topic} 文本细读", f"{config.research.topic} 翻译"]},
            {"name": "研究史", "queries": [f"{config.research.topic} 文献综述", f"{config.research.topic} 学术史"]},
        ],
        "database_adapters": config.humanities.database_adapters.__dict__,
        "research_question_excerpt": research_question[:1000],
    }
    (stage_dir / "literature_strategy.json").write_text(
        json.dumps(strategy, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return HumanitiesStageResult(HumanitiesStage.LITERATURE_STRATEGY, HumanitiesStageStatus.DONE, ("literature_strategy.json",))


def _literature_collect(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    materials = _read_jsonl(run_dir, "materials.jsonl")
    sources = list(materials)
    if config.humanities.browser_search.enabled:
        try:
            from researchclaw.humanities.browser_search import BrowserSearchAdapter

            adapter = BrowserSearchAdapter(config, base_dir=Path.cwd())
            sources.extend(record.to_dict() for record in adapter.collect_exports())
        except Exception:  # noqa: BLE001
            pass
    if config.web_search.enabled:
        try:
            from researchclaw.literature.search import search_papers

            for paper in search_papers(config.research.topic, limit=5, s2_api_key=config.llm.s2_api_key):
                sources.append(
                    {
                        "title": paper.title,
                        "authors": [a.name for a in paper.authors],
                        "year": str(paper.year or ""),
                        "venue": paper.venue,
                        "doi": paper.doi,
                        "url": paper.url,
                        "source_type": paper.source,
                        "cite_key": paper.paper_id.replace(":", "_")[:48],
                        "abstract": paper.abstract,
                        "extraction_status": "open_metadata",
                    }
                )
        except Exception:  # noqa: BLE001
            pass
    if not sources:
        sources.append(
            SourceRecord(
                title=config.research.topic,
                source_type="search_placeholder",
                cite_key="topic_literature",
                extraction_status="metadata_only",
            ).to_dict()
        )
    _write_jsonl(stage_dir / "sources.jsonl", sources)
    return HumanitiesStageResult(HumanitiesStage.LITERATURE_COLLECT, HumanitiesStageStatus.DONE, ("sources.jsonl",))


def _literature_screen(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    sources = _read_jsonl(run_dir, "sources.jsonl")
    shortlist: list[dict[str, Any]] = []
    topic_tokens = {t for t in config.research.topic.lower().split() if len(t) > 1}
    for row in sources:
        title = str(row.get("title", ""))
        abstract = str(row.get("abstract", ""))
        haystack = f"{title} {abstract}".lower()
        score = 0.7 if not topic_tokens else min(1.0, 0.55 + 0.15 * sum(t in haystack for t in topic_tokens))
        item = dict(row)
        item["relevance_score"] = round(score, 2)
        item["quality_score"] = 0.75 if row.get("doi") or row.get("venue") else 0.6
        item["keep_reason"] = "与主题或本地材料相关，可用于文献综述或论证支撑。"
        shortlist.append(item)
    _write_jsonl(stage_dir / "shortlist.jsonl", shortlist)
    return HumanitiesStageResult(HumanitiesStage.LITERATURE_SCREEN, HumanitiesStageStatus.DONE, ("shortlist.jsonl",))


def _evidence_extract(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    cards = _read_jsonl(run_dir, "material_evidence.jsonl")
    shortlist = _read_jsonl(run_dir, "shortlist.jsonl")
    next_idx = len(cards) + 1
    for idx, row in enumerate(shortlist, start=next_idx):
        cite_key = str(row.get("cite_key") or f"source_{idx}")
        excerpt = str(row.get("abstract") or row.get("title") or config.research.topic)
        cards.append(
            EvidenceCard(
                card_id=f"{cite_key}-e{idx:03d}",
                cite_key=cite_key,
                excerpt=excerpt[:600],
                locator=str(row.get("year") or ""),
                related_topic=config.research.topic,
                argument_hint="可用于研究史定位、概念界定或理论框架支撑。",
                source_title=str(row.get("title") or ""),
            ).to_dict()
        )
    _write_jsonl(stage_dir / "evidence_cards.jsonl", cards)
    return HumanitiesStageResult(HumanitiesStage.EVIDENCE_EXTRACT, HumanitiesStageStatus.DONE, ("evidence_cards.jsonl",))


def _literature_review(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    cards = _read_prior(run_dir, "evidence_cards.jsonl")
    fallback = (
        "# 文献综述\n\n"
        "现有研究可从核心文本研究、理论阐释和跨语际接受三个层面展开梳理。"
        "本文将在尊重既有研究史的基础上，寻找尚未充分说明的问题。\n"
    )
    text = _llm_text(config, "literature_review", fallback, topic=config.research.topic, evidence_cards=cards)
    (stage_dir / "literature_review.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.LITERATURE_REVIEW, HumanitiesStageStatus.DONE, ("literature_review.md",))


def _theory_frame(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    review = _read_prior(run_dir, "literature_review.md")
    fallback = (
        "# 理论框架\n\n"
        "本文以文本细读、概念辨析和研究史对话为基本方法，"
        "在文学、哲学与翻译学的交叉处建立分析框架。\n"
    )
    text = _llm_text(config, "theory_frame", fallback, topic=config.research.topic, literature_review=review)
    (stage_dir / "theory_frame.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.THEORY_FRAME, HumanitiesStageStatus.DONE, ("theory_frame.md",))


def _argument_blueprint(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    cards = _read_jsonl(run_dir, "evidence_cards.jsonl")
    card_ids = [str(c.get("card_id")) for c in cards[:3] if c.get("card_id")]
    nodes = [
        ArgumentNode(
            node_id="A1",
            claim=f"{config.research.topic} 的问题意识需要从研究史与文本证据的张力中展开。",
            evidence_refs=tuple(card_ids[:1]),
            citation_keys=tuple(str(c.get("cite_key")) for c in cards[:1] if c.get("cite_key")),
        ),
        ArgumentNode(
            node_id="A2",
            claim="理论框架应服务于文本或概念解释，而不是替代具体分析。",
            evidence_refs=tuple(card_ids[1:2]),
            citation_keys=tuple(str(c.get("cite_key")) for c in cards[1:2] if c.get("cite_key")),
        ),
    ]
    payload = {
        "central_claim": f"本文围绕“{config.research.topic}”提出一个以文本证据和理论辨析相互支撑的解释路径。",
        "argument_nodes": [n.to_dict() for n in nodes],
    }
    (stage_dir / "argument_map.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return HumanitiesStageResult(HumanitiesStage.ARGUMENT_BLUEPRINT, HumanitiesStageStatus.DONE, ("argument_map.json",))


def _close_reading(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    cards = _read_prior(run_dir, "evidence_cards.jsonl")
    argument_map = _read_prior(run_dir, "argument_map.json")
    fallback = (
        "# 细读与分析\n\n"
        "本节围绕证据卡中的关键摘录展开分析，说明文本细节、概念结构或译文差异"
        "如何支撑中心论点。\n"
    )
    text = _llm_text(
        config,
        "close_reading",
        fallback,
        topic=config.research.topic,
        evidence_cards=cards,
        argument_map=argument_map,
    )
    (stage_dir / "close_reading.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.CLOSE_READING, HumanitiesStageStatus.DONE, ("close_reading.md",))


def _paper_outline(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    argument_map = _read_prior(run_dir, "argument_map.json")
    close_reading = _read_prior(run_dir, "close_reading.md")
    fallback = (
        "# 论文大纲\n\n"
        "一、引言：提出问题与研究意义。\n\n"
        "二、文献综述：梳理研究史。\n\n"
        "三、理论框架：界定概念与方法。\n\n"
        "四、主体分析：展开文本细读、概念分析或译本比较。\n\n"
        "五、结论：回收论点并说明贡献。\n"
    )
    text = _llm_text(
        config,
        "paper_outline",
        fallback,
        topic=config.research.topic,
        argument_map=argument_map,
        close_reading=close_reading,
    )
    (stage_dir / "paper_outline.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.PAPER_OUTLINE, HumanitiesStageStatus.DONE, ("paper_outline.md",))


def _paper_draft(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    outline = _read_prior(run_dir, "paper_outline.md")
    review = _read_prior(run_dir, "literature_review.md")
    theory = _read_prior(run_dir, "theory_frame.md")
    close = _read_prior(run_dir, "close_reading.md")
    fallback = (
        f"# {config.research.topic}\n\n"
        "## 摘要\n\n本文围绕既定研究主题展开中文人文社科论文写作。\n\n"
        "## 关键词\n\n文本细读；理论框架；论证；引用\n\n"
        "## 引言\n\n本文提出研究问题并说明其学术意义。\n\n"
        f"## 文献综述\n\n{review}\n\n"
        f"## 理论框架\n\n{theory}\n\n"
        f"## 主体分析\n\n{close}\n\n"
        "## 结论\n\n本文回收中心论点，并指出后续研究空间。\n"
    )
    text = _llm_text(
        config,
        "paper_draft",
        fallback,
        topic=config.research.topic,
        outline=outline,
        literature_review=review,
        theory_frame=theory,
        close_reading=close,
    )
    (stage_dir / "paper_draft.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.PAPER_DRAFT, HumanitiesStageStatus.DONE, ("paper_draft.md",))


def _argument_review(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    draft = _read_prior(run_dir, "paper_draft.md")
    argument_raw = _read_prior(run_dir, "argument_map.json")
    argument_map = json.loads(argument_raw) if argument_raw else {}
    cards = _read_jsonl(run_dir, "evidence_cards.jsonl")
    write_argument_review(
        stage_dir / "argument_review.json",
        draft_text=draft,
        argument_map=argument_map,
        evidence_cards=cards,
    )
    return HumanitiesStageResult(HumanitiesStage.ARGUMENT_REVIEW, HumanitiesStageStatus.DONE, ("argument_review.json",))


def _peer_review(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    draft = _read_prior(run_dir, "paper_draft.md")
    argument_review = _read_prior(run_dir, "argument_review.json")
    fallback = (
        "# Peer Review\n\n"
        "## Reviewer 1: Argument Structure\n\n"
        "- Overall: The draft has a clear topic, but the central claim and section-level claims need a stronger progression.\n"
        "- Required revisions: State the central claim at the end of the introduction and make each body section explain how it advances that claim.\n\n"
        "## Reviewer 2: Literature and Theory\n\n"
        "- Overall: The literature review is usable, but it should distinguish research history, theoretical resources, and the paper's own position more clearly.\n"
        "- Required revisions: Define key concepts and explain why the chosen theoretical frame fits the research object.\n\n"
        "## Reviewer 3: Textual Evidence and Style\n\n"
        "- Overall: The analysis needs more checkable textual evidence and more precise citation placement.\n"
        "- Required revisions: Add verifiable excerpts or source locations for major interpretive claims and soften unsupported absolute claims.\n"
    )
    text = _llm_text(
        config,
        "peer_review",
        fallback,
        topic=config.research.topic,
        draft=draft,
        argument_review=argument_review,
    )
    (stage_dir / "peer_reviews.md").write_text(text, encoding="utf-8")
    return HumanitiesStageResult(HumanitiesStage.PEER_REVIEW, HumanitiesStageStatus.DONE, ("peer_reviews.md",))


def _rebuttal(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    draft = _read_prior(run_dir, "paper_draft.md")
    peer_reviews = _read_prior(run_dir, "peer_reviews.md")
    argument_review = _read_prior(run_dir, "argument_review.json")
    fallback_rebuttal = (
        "# Rebuttal and Revision Memo\n\n"
        "## Response to Reviewer 1\n\n"
        "We accept the request to strengthen the argument structure. The revision will clarify the central claim in the introduction and make each body section's function explicit.\n\n"
        "## Response to Reviewer 2\n\n"
        "We accept the request to sharpen the theoretical frame. The revision will define core concepts and explain their fit with the primary materials.\n\n"
        "## Response to Reviewer 3\n\n"
        "We accept the request to improve textual evidence. The revision will add checkable excerpts or mark locations that require manual page verification.\n"
    )
    rebuttal = _llm_text(
        config,
        "rebuttal",
        fallback_rebuttal,
        topic=config.research.topic,
        draft=draft,
        peer_reviews=peer_reviews,
        argument_review=argument_review,
    )
    fallback_revised = (
        f"{draft}\n\n"
        "<!-- Revised according to peer review; page numbers and final citation locations still require manual verification where marked. -->\n\n"
        f"<!-- Rebuttal summary:\n{rebuttal[:1200]}\n-->\n"
    )
    revised = _llm_text(
        config,
        "paper_rebuttal_revision",
        fallback_revised,
        topic=config.research.topic,
        draft=draft,
        peer_reviews=peer_reviews,
        rebuttal=rebuttal,
        argument_review=argument_review,
    )
    (stage_dir / "rebuttal.md").write_text(rebuttal, encoding="utf-8")
    (stage_dir / "paper_revised.md").write_text(revised, encoding="utf-8")
    return HumanitiesStageResult(
        HumanitiesStage.REBUTTAL,
        HumanitiesStageStatus.DONE,
        ("rebuttal.md", "paper_revised.md"),
    )


def _paper_revision_export(stage_dir: Path, run_dir: Path, run_id: str, config: RCConfig) -> HumanitiesStageResult:
    draft = _read_prior(run_dir, "paper_draft.md")
    revised = _read_prior(run_dir, "paper_revised.md") or draft
    rebuttal = _read_prior(run_dir, "rebuttal.md")
    review = _read_prior(run_dir, "argument_review.json")
    cards = _read_jsonl(run_dir, "evidence_cards.jsonl")
    fallback = f"{draft}\n\n<!-- 论证质检摘要 -->\n\n{review}\n"
    fallback = (
        f"{revised}\n\n"
        "<!-- Final submission version prepared after peer review and rebuttal revision. -->\n\n"
        f"<!-- Rebuttal summary:\n{rebuttal[:1200]}\n-->\n"
    )
    final = _llm_text(
        config,
        "paper_revision_export",
        fallback,
        draft=draft,
        revised=revised,
        rebuttal=rebuttal,
        argument_review=review,
    )
    (stage_dir / "paper_final.md").write_text(final, encoding="utf-8")
    references = _format_gbt7714(cards)
    (stage_dir / "references_gbt7714.md").write_text(references, encoding="utf-8")
    _write_jsonl(stage_dir / "evidence_index.jsonl", cards)
    return HumanitiesStageResult(
        HumanitiesStage.PAPER_REVISION_EXPORT,
        HumanitiesStageStatus.DONE,
        ("paper_final.md", "references_gbt7714.md", "evidence_index.jsonl"),
    )


def _format_gbt7714(cards: list[dict[str, Any]]) -> str:
    seen: set[str] = set()
    lines: list[str] = ["# 参考文献\n"]
    idx = 1
    for card in cards:
        key = str(card.get("cite_key") or "")
        title = str(card.get("source_title") or key or "未命名文献")
        if not key or key in seen:
            continue
        seen.add(key)
        lines.append(f"[{idx}] {title}[文献].")
        idx += 1
    if idx == 1:
        lines.append("[1] 待补充文献[文献].")
    return "\n".join(lines) + "\n"


_Executor = Callable[[Path, Path, str, RCConfig], HumanitiesStageResult]

_EXECUTORS: dict[HumanitiesStage, _Executor] = {
    HumanitiesStage.TOPIC_INIT: _topic_init,
    HumanitiesStage.RESEARCH_QUESTION: _research_question,
    HumanitiesStage.MATERIAL_INTAKE: _material_intake,
    HumanitiesStage.LITERATURE_STRATEGY: _literature_strategy,
    HumanitiesStage.LITERATURE_COLLECT: _literature_collect,
    HumanitiesStage.LITERATURE_SCREEN: _literature_screen,
    HumanitiesStage.EVIDENCE_EXTRACT: _evidence_extract,
    HumanitiesStage.LITERATURE_REVIEW: _literature_review,
    HumanitiesStage.THEORY_FRAME: _theory_frame,
    HumanitiesStage.ARGUMENT_BLUEPRINT: _argument_blueprint,
    HumanitiesStage.CLOSE_READING: _close_reading,
    HumanitiesStage.PAPER_OUTLINE: _paper_outline,
    HumanitiesStage.PAPER_DRAFT: _paper_draft,
    HumanitiesStage.ARGUMENT_REVIEW: _argument_review,
    HumanitiesStage.PEER_REVIEW: _peer_review,
    HumanitiesStage.REBUTTAL: _rebuttal,
    HumanitiesStage.PAPER_REVISION_EXPORT: _paper_revision_export,
}
