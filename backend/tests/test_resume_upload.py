import io
import pytest
import pymupdf
from fastapi.testclient import TestClient

from app.core.config import settings


def create_pdf_bytes(text: str = "") -> bytes:
    """Helper to generate in-memory valid PDF bytes with optional text using PyMuPDF."""
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((50, 72), text, fontsize=12)
    pdf_bytes = doc.tobytes()
    doc.close()
    return pdf_bytes


def test_upload_valid_single_pdf(client: TestClient):
    # 1. Create a job first
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "Software Engineer",
            "description": "Looking for a Python/FastAPI engineer with experience.",
            "required_skills": ["Python", "FastAPI"],
        },
    )
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    # 2. Generate valid resume PDF with candidate name and email
    resume_text = (
        "Alice Johnson\n"
        "alice.johnson@example.com\n"
        "Software Engineer with 4 years of experience building scalable backend APIs in Python and FastAPI."
    )
    pdf_bytes = create_pdf_bytes(resume_text)

    # 3. Upload file
    response = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("alice_resume.pdf", pdf_bytes, "application/pdf"))],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["job_id"] == job_id
    assert data["total_received"] == 1
    assert data["successful_count"] == 1
    assert data["failed_count"] == 0
    assert len(data["results"]) == 1

    item = data["results"][0]
    assert item["status"] == "success"
    assert item["candidate_name"] == "Alice Johnson"
    assert item["candidate_email"] == "alice.johnson@example.com"
    assert item["application_id"] is not None
    assert item["text_length"] > 0


def test_upload_invalid_file_extension(client: TestClient):
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "Data Analyst",
            "description": "SQL and Tableau expert needed.",
            "required_skills": ["SQL"],
        },
    )
    job_id = job_res.json()["id"]

    response = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("document.txt", b"plain text content", "text/plain"))],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["successful_count"] == 0
    assert data["failed_count"] == 1
    assert "Invalid file extension" in data["results"][0]["message"]


def test_upload_invalid_pdf_content(client: TestClient):
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "Data Analyst",
            "description": "SQL and Tableau expert needed.",
            "required_skills": ["SQL"],
        },
    )
    job_id = job_res.json()["id"]

    # File named .pdf but containing corrupted / non-pdf binary
    fake_pdf = b"NOT_A_REAL_PDF_HEADER_12345678"
    response = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("fake.pdf", fake_pdf, "application/pdf"))],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["successful_count"] == 0
    assert data["failed_count"] == 1
    assert "missing PDF magic header" in data["results"][0]["message"]


def test_upload_empty_or_scanned_pdf(client: TestClient):
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "Systems Architect",
            "description": "Cloud infrastructure architect with Kubernetes experience.",
            "required_skills": ["AWS", "Kubernetes"],
        },
    )
    job_id = job_res.json()["id"]

    # 1. Zero-byte file
    res1 = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("zero.pdf", b"", "application/pdf"))],
    )
    assert res1.status_code == 200
    assert res1.json()["results"][0]["status"] == "failed"
    assert "empty" in res1.json()["results"][0]["message"].lower()

    # 2. Valid PDF structure but containing no readable text (e.g. blank or scanned)
    blank_pdf = create_pdf_bytes("")  # Blank page
    res2 = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("blank_scan.pdf", blank_pdf, "application/pdf"))],
    )
    assert res2.status_code == 200
    assert res2.json()["results"][0]["status"] == "failed"
    assert "no readable text" in res2.json()["results"][0]["message"].lower()
    assert "OCR are not supported" in res2.json()["results"][0]["message"]


def test_upload_oversized_pdf(client: TestClient, monkeypatch):
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "DevOps Engineer",
            "description": "CI/CD and Linux administration.",
            "required_skills": ["Docker", "Linux"],
        },
    )
    job_id = job_res.json()["id"]

    # Set file size limit to tiny 1KB for testing
    monkeypatch.setattr(settings, "MAX_FILE_SIZE_MB", 0.001)  # ~1000 bytes

    oversized_bytes = b"%PDF-" + b"x" * 2000
    response = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("huge.pdf", oversized_bytes, "application/pdf"))],
    )
    assert response.status_code == 200
    assert response.json()["results"][0]["status"] == "failed"
    assert "exceeds maximum allowed size" in response.json()["results"][0]["message"].lower()


def test_upload_to_nonexistent_job(client: TestClient):
    pdf_bytes = create_pdf_bytes("Bob Smith\nbob@example.com\nDeveloper")
    response = client.post(
        "/api/jobs/999999/resumes",
        files=[("files", ("bob.pdf", pdf_bytes, "application/pdf"))],
    )
    assert response.status_code == 404
    assert "Job with ID 999999 not found" in response.json()["detail"]


def test_multiple_uploads_partial_failure(client: TestClient):
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "Frontend Lead",
            "description": "React and TypeScript lead.",
            "required_skills": ["React", "TypeScript"],
        },
    )
    job_id = job_res.json()["id"]

    # File 1: Valid PDF
    pdf1 = create_pdf_bytes("Charlie Brown\ncharlie@example.com\nReact Developer")
    # File 2: Corrupted/invalid file
    pdf2 = b"not a pdf content"
    # File 3: Another valid PDF
    pdf3 = create_pdf_bytes("Diana Prince\ndiana@example.com\nTypeScript Specialist")

    response = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[
            ("files", ("charlie.pdf", pdf1, "application/pdf")),
            ("files", ("corrupted.pdf", pdf2, "application/pdf")),
            ("files", ("diana.pdf", pdf3, "application/pdf")),
        ],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["total_received"] == 3
    assert data["successful_count"] == 2
    assert data["failed_count"] == 1

    results = data["results"]
    assert results[0]["filename"] == "charlie.pdf"
    assert results[0]["status"] == "success"

    assert results[1]["filename"] == "corrupted.pdf"
    assert results[1]["status"] == "failed"

    assert results[2]["filename"] == "diana.pdf"
    assert results[2]["status"] == "success"


def test_duplicate_upload_rejection(client: TestClient):
    job_res = client.post(
        "/api/jobs",
        json={
            "title": "Backend Lead",
            "description": "Python and PostgreSQL lead.",
            "required_skills": ["Python"],
        },
    )
    job_id = job_res.json()["id"]

    pdf_bytes = create_pdf_bytes("Evan Wright\nevan@example.com\nBackend Lead with 7 years experience")

    # First upload succeeds
    res1 = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("evan.pdf", pdf_bytes, "application/pdf"))],
    )
    assert res1.status_code == 200
    assert res1.json()["successful_count"] == 1

    # Second upload for the same candidate to the same job fails with duplicate message
    res2 = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("evan_v2.pdf", pdf_bytes, "application/pdf"))],
    )
    assert res2.status_code == 200
    assert res2.json()["failed_count"] == 1
    assert "Duplicate application" in res2.json()["results"][0]["message"]
