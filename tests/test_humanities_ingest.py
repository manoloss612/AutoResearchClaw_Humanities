from pathlib import Path

from researchclaw.humanities.ingest import ingest_local_sources


def test_ingest_bibtex_preserves_cite_key(tmp_path: Path) -> None:
    bib = tmp_path / "refs.bib"
    bib.write_text(
        """@article{meyer2020,
  title={The Problem of Interpretation},
  author={Meyer, Michel},
  year={2020},
  journal={Theory Journal},
  abstract={A paper about interpretation.}
}
""",
        encoding="utf-8",
    )

    records, evidence = ingest_local_sources([str(bib)])

    assert evidence == []
    assert len(records) == 1
    assert records[0].cite_key == "meyer2020"
    assert records[0].title == "The Problem of Interpretation"


def test_ingest_csv_creates_record_and_evidence_card(tmp_path: Path) -> None:
    csv_path = tmp_path / "notes.csv"
    csv_path.write_text(
        "title,author,year,excerpt,page\n"
        "文本研究,张三,2024,这是一个可引用摘录,12\n",
        encoding="utf-8",
    )

    records, evidence = ingest_local_sources([str(csv_path)])

    assert records[0].title == "文本研究"
    assert records[0].authors == ("张三",)
    assert evidence[0].excerpt == "这是一个可引用摘录"
    assert evidence[0].locator == "12"


def test_ingest_pdf_degrades_to_metadata_only(tmp_path: Path) -> None:
    pdf = tmp_path / "scan.pdf"
    pdf.write_bytes(b"%PDF-1.4\n\x00\x01")

    records, _ = ingest_local_sources([str(pdf)])

    assert records[0].title == "scan"
    assert records[0].source_type == "pdf"
    assert records[0].extraction_status in {"metadata_only", "text_excerpt"}
