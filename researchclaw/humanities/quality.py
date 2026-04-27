"""Argument, citation, and textual-evidence quality checks."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any


def review_argument_quality(
    *,
    draft_text: str,
    argument_map: dict[str, Any],
    evidence_cards: list[dict[str, Any]],
) -> dict[str, Any]:
    cite_keys = {
        str(card.get("cite_key"))
        for card in evidence_cards
        if card.get("cite_key")
    }
    cited = _extract_citation_keys(draft_text)
    missing_citations = sorted(k for k in cited if k not in cite_keys)

    nodes = argument_map.get("argument_nodes", [])
    weak_nodes: list[dict[str, str]] = []
    if isinstance(nodes, list):
        card_ids = {str(card.get("card_id")) for card in evidence_cards}
        for node in nodes:
            if not isinstance(node, dict):
                continue
            refs = [str(r) for r in node.get("evidence_refs", [])]
            if not refs or not any(ref in card_ids for ref in refs):
                weak_nodes.append(
                    {
                        "node_id": str(node.get("node_id", "")),
                        "claim": str(node.get("claim", "")),
                        "reason": "缺少可追溯的文本证据卡。",
                    }
                )

    unsupported_claims = _find_unsupported_claims(draft_text)
    penalty = len(missing_citations) * 1.0 + len(weak_nodes) * 1.2 + len(unsupported_claims) * 0.6
    score = max(1.0, round(10.0 - penalty, 1))
    verdict = "pass" if score >= 7.0 and not missing_citations else "revise"
    return {
        "score_1_to_10": score,
        "verdict": verdict,
        "unsupported_claims": unsupported_claims,
        "weak_evidence_nodes": weak_nodes,
        "citation_issues": [
            {"cite_key": key, "issue": "正文引用键未出现在证据卡或文献记录中。"}
            for key in missing_citations
        ],
        "revision_actions": _revision_actions(missing_citations, weak_nodes, unsupported_claims),
    }


def write_argument_review(
    path: Path,
    *,
    draft_text: str,
    argument_map: dict[str, Any],
    evidence_cards: list[dict[str, Any]],
) -> dict[str, Any]:
    review = review_argument_quality(
        draft_text=draft_text,
        argument_map=argument_map,
        evidence_cards=evidence_cards,
    )
    path.write_text(json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8")
    return review


def _extract_citation_keys(text: str) -> set[str]:
    keys: set[str] = set()
    for match in re.finditer(r"\\cite\{([^}]+)\}", text):
        keys.update(k.strip() for k in match.group(1).split(",") if k.strip())
    for match in re.finditer(r"\[([A-Za-z0-9_\-:]+)\]", text):
        keys.add(match.group(1))
    return keys


def _find_unsupported_claims(text: str) -> list[str]:
    flags = ("显然", "无疑", "必然", "充分证明", "完全表明", "决定性地")
    claims: list[str] = []
    for sentence in re.split(r"(?<=[。！？.!?])", text):
        stripped = sentence.strip()
        if any(flag in stripped for flag in flags) and "\\cite{" not in stripped and "[" not in stripped:
            claims.append(stripped[:180])
    return claims[:20]


def _revision_actions(
    missing_citations: list[str],
    weak_nodes: list[dict[str, str]],
    unsupported_claims: list[str],
) -> list[str]:
    actions: list[str] = []
    if missing_citations:
        actions.append("补齐或移除正文中不存在于文献库的引用键。")
    if weak_nodes:
        actions.append("为缺少证据的分论点补充文本摘录、页码或二手文献依据。")
    if unsupported_claims:
        actions.append("弱化或补证绝对化判断，避免无证据断言。")
    if not actions:
        actions.append("保持当前论证结构，进入最终润色和格式整理。")
    return actions
