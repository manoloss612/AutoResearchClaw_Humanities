from researchclaw.humanities.quality import review_argument_quality


def test_argument_quality_flags_missing_citations_and_weak_nodes() -> None:
    review = review_argument_quality(
        draft_text="这一判断显然成立。另见 \\cite{missing_key}。",
        argument_map={
            "argument_nodes": [
                {"node_id": "A1", "claim": "缺少证据", "evidence_refs": []}
            ]
        },
        evidence_cards=[
            {"card_id": "card-1", "cite_key": "real_key", "excerpt": "文本证据"}
        ],
    )

    assert review["verdict"] == "revise"
    assert review["citation_issues"][0]["cite_key"] == "missing_key"
    assert review["weak_evidence_nodes"][0]["node_id"] == "A1"
    assert review["unsupported_claims"]
