from pathlib import Path

import yaml

from researchclaw.humanities.projects import create_humanities_project


def test_create_humanities_project_scaffolds_isolated_paper_workspace(tmp_path: Path) -> None:
    project_dir = create_humanities_project(
        root=tmp_path,
        slug="godot-binary-structure",
        topic="《等待戈多》的二元结构",
    )

    assert project_dir == tmp_path / "projects" / "godot-binary-structure"
    assert (project_dir / "config.yaml").exists()
    assert (project_dir / "materials" / "primary_texts").is_dir()
    assert (project_dir / "materials" / "pdfs").is_dir()
    assert (project_dir / "materials" / "bibtex").is_dir()
    assert (project_dir / "materials" / "ris").is_dir()
    assert (project_dir / "materials" / "notes").is_dir()
    assert (project_dir / "materials" / "browser_exports").is_dir()
    assert (project_dir / "artifacts").is_dir()

    data = yaml.safe_load((project_dir / "config.yaml").read_text(encoding="utf-8"))
    assert data["research_mode"] == "humanities"
    assert data["research"]["topic"] == "《等待戈多》的二元结构"
    assert data["humanities"]["local_sources"]["paths"] == [
        "materials/primary_texts",
        "materials/pdfs",
        "materials/bibtex",
        "materials/ris",
        "materials/notes",
        "materials/browser_exports",
    ]
    assert data["humanities"]["browser_search"]["output_dir"] == "materials/browser_exports"
