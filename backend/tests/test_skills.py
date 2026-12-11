"""Automated tests for the NLP-based Skill Extraction Engine."""

from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings, get_settings
from backend.app.main import app
from backend.app.ml.skill_extractor import SkillExtractor


def _build_pdf_bytes(page_texts: list[str]) -> bytes:
    """Create an in-memory PDF with one page per entry in page_texts."""
    doc = pymupdf.open()
    try:
        for text in page_texts:
            page = doc.new_page()
            if text:
                page.insert_text((72, 72), text)
        return doc.tobytes()
    finally:
        doc.close()


@pytest.fixture()
def extractor() -> SkillExtractor:
    """Return a fresh SkillExtractor instance."""
    return SkillExtractor()


@pytest.fixture()
def test_client(tmp_path: Path):
    """Provide a TestClient configured with an isolated temporary upload directory."""
    upload_dir = tmp_path / "uploads"
    custom_settings = Settings(
        upload_dir=upload_dir,
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
    )
    app.dependency_overrides[get_settings] = lambda: custom_settings
    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()


def test_basic_technical_skill_extraction(extractor: SkillExtractor) -> None:
    """Verify basic technical skills are extracted with category and evidence."""
    skills = extractor.extract_from_text("Experienced in Python, FastAPI, and Docker.")
    by_name = {s.name: s for s in skills}

    assert set(by_name.keys()) == {"Python", "FastAPI", "Docker"}
    assert by_name["Python"].category == "Technical Skills"
    assert by_name["Python"].occurrences == 1
    assert by_name["Python"].matched_text == ["Python"]


def test_multiple_skills_in_one_sentence(extractor: SkillExtractor) -> None:
    """Verify multiple skills across categories in a single sentence."""
    text = (
        "Built NLP pipelines using Python, PyTorch, Scikit-learn, "
        "PostgreSQL, Redis, and AWS."
    )
    skills = extractor.extract_from_text(text)
    names = {s.name for s in skills}

    assert names == {
        "NLP",
        "Python",
        "PyTorch",
        "Scikit-learn",
        "PostgreSQL",
        "Redis",
        "AWS",
    }


def test_case_insensitive_matching(extractor: SkillExtractor) -> None:
    """Verify case-insensitive matching preserves canonical names."""
    skills = extractor.extract_from_text("python, FASTAPI, pytorch, aws, google cloud")
    names = {s.name for s in skills}
    assert names == {"Python", "FastAPI", "PyTorch", "AWS", "Google Cloud"}


def test_skill_aliases_normalized(extractor: SkillExtractor) -> None:
    """Verify common aliases normalize to canonical skill names."""
    text = (
        "Worked with k8s, postgres, sklearn, llm, genai, "
        "cpp, js, ts, reactjs, nodejs, and cicd."
    )
    skills = extractor.extract_from_text(text)
    by_name = {s.name: s for s in skills}

    assert set(by_name.keys()) == {
        "Kubernetes",
        "PostgreSQL",
        "Scikit-learn",
        "Large Language Models",
        "Generative AI",
        "C++",
        "JavaScript",
        "TypeScript",
        "React",
        "Node.js",
        "CI/CD",
    }
    assert by_name["Kubernetes"].matched_text == ["k8s"]
    assert by_name["PostgreSQL"].matched_text == ["postgres"]
    assert by_name["Scikit-learn"].matched_text == ["sklearn"]


def test_duplicate_prevention_and_occurrence_count(extractor: SkillExtractor) -> None:
    """Verify repeated skills and aliases collapse into one canonical entry."""
    text = "Python developer with python3 experience. Used PYTHON and Python 3 daily."
    skills = extractor.extract_from_text(text)

    assert len(skills) == 1
    assert skills[0].name == "Python"
    assert skills[0].occurrences == 4
    assert skills[0].matched_text == ["Python", "python3", "PYTHON", "Python 3"]


def test_false_positive_prevention(extractor: SkillExtractor) -> None:
    """Verify boundary-aware matching prevents substring false positives."""
    text = (
        "JavaScript developer using PostgreSQL and MySQL. "
        "Built digital, legitimate reactive systems. Please see my CV."
    )
    skills = extractor.extract_from_text(text)
    names = {s.name for s in skills}

    assert "JavaScript" in names
    assert "PostgreSQL" in names
    assert "MySQL" in names
    # False positives that must NOT appear:
    assert "Java" not in names
    assert "SQL" not in names
    assert "Git" not in names
    assert "React" not in names
    assert "Computer Vision" not in names


def test_professional_skill_extraction(extractor: SkillExtractor) -> None:
    """Verify professional/soft skills are extracted and categorized."""
    text = (
        "Strong communication skills, technical leadership, "
        "problem-solving, teamwork, and project management."
    )
    skills = extractor.extract_from_text(text)
    by_name = {s.name: s for s in skills}

    assert set(by_name.keys()) == {
        "Communication",
        "Leadership",
        "Problem Solving",
        "Teamwork",
        "Project Management",
    }
    assert all(s.category == "Professional Skills" for s in skills)


def test_empty_text_returns_no_skills(extractor: SkillExtractor) -> None:
    """Verify empty or whitespace-only text returns an empty list."""
    assert extractor.extract_from_text("") == []
    assert extractor.extract_from_text("   \n\t  ") == []


def test_text_without_recognized_skills(extractor: SkillExtractor) -> None:
    """Verify unrelated prose returns no false-positive skills."""
    text = "Enjoys hiking, photography, and reading historical novels on weekends."
    assert extractor.extract_from_text(text) == []


def test_page_number_tracking(extractor: SkillExtractor) -> None:
    """Verify 1-based page numbers are tracked accurately across pages."""
    pages = [
        (1, "Summary: Python and FastAPI engineer."),
        (2, "Experience: Deployed Docker and Kubernetes."),
        (3, "Projects: Built Python RAG pipelines."),
    ]
    skills = extractor.extract_from_pages(pages)
    by_name = {s.name: s for s in skills}

    assert by_name["Python"].pages == [1, 3]
    assert by_name["Python"].occurrences == 2
    assert by_name["FastAPI"].pages == [1]
    assert by_name["Docker"].pages == [2]
    assert by_name["Kubernetes"].pages == [2]
    assert by_name["RAG"].pages == [3]


def test_api_extract_skills_integration(test_client: TestClient) -> None:
    """Verify upload -> extract-skills endpoint flow returns structured evidence."""
    pdf_bytes = _build_pdf_bytes(
        [
            "Jane Doe - Backend & AI Engineer\nSkills: Python, FastAPI, PostgreSQL",
            "Experience: Built RAG and LLM systems with LangChain and Docker. Leadership.",
        ]
    )

    upload_resp = test_client.post(
        "/api/v1/resumes/upload",
        files={"file": ("jane_resume.pdf", pdf_bytes, "application/pdf")},
    )
    assert upload_resp.status_code == 200
    document_id = upload_resp.json()["document_id"]

    extract_resp = test_client.post(f"/api/v1/resumes/{document_id}/extract-skills")
    assert extract_resp.status_code == 200
    payload = extract_resp.json()

    assert payload["document_id"] == document_id
    assert payload["status"] == "completed"
    assert payload["total_skills"] == 8

    by_name = {s["name"]: s for s in payload["skills"]}
    assert by_name["Python"]["pages"] == [1]
    assert by_name["FastAPI"]["pages"] == [1]
    assert by_name["PostgreSQL"]["pages"] == [1]
    assert by_name["RAG"]["pages"] == [2]
    assert by_name["Large Language Models"]["pages"] == [2]
    assert by_name["LangChain"]["pages"] == [2]
    assert by_name["Docker"]["pages"] == [2]
    assert by_name["Leadership"]["pages"] == [2]

    assert "Technical Skills" in payload["categories"]
    assert "AI / Machine Learning" in payload["categories"]
    assert "Databases" in payload["categories"]
    assert "Professional Skills" in payload["categories"]


def test_api_extract_skills_not_found(test_client: TestClient) -> None:
    """Verify 404 is returned when document_id does not exist."""
    resp = test_client.post("/api/v1/resumes/nonexistent123/extract-skills")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()
