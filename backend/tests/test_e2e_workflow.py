"""
Phase 7 End-to-End Workflow & Reliability Tests.

Covers:
1. Java Developer job creation.
2. Multi-file upload of 3 synthetic PDF resumes with distinct skill sets.
3. Verification of PDF text extraction and technical skill extraction.
4. Verification of ChromaDB embedding storage and retrieval.
5. Verification of automatic score calculation and candidate ranking order.
6. Candidate detail inspection (score breakdown, skills, parsed text, no server path disclosure).
7. Shortlisting top candidate and preserving recruiter decision across score recalculation & job update.
8. Duplicate upload rejection without orphan PDF files on disk.
9. Malformed files, empty/blank PDFs, nonexistent job/application IDs, and no public static exposure of uploads.
10. Foreign key cascade integrity on job deletion & stale vector pruning on reindex.
"""
from pathlib import Path
import pymupdf
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.db_models import Application, Candidate, CandidateSkill
from app.services.vector_service import vector_service


def make_pdf(text: str = "") -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((50, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def test_full_java_developer_e2e_workflow(client: TestClient, db_session: Session):
    # 1. Create a Java Developer job
    job_payload = {
        "title": "Senior Java Developer",
        "description": (
            "We are hiring a Senior Java Developer to design microservices using "
            "Java, Spring Boot, PostgreSQL, Docker, Git, and REST APIs."
        ),
        "required_skills": ["Java", "Spring Boot", "PostgreSQL", "Docker", "REST API", "Git"],
    }
    job_res = client.post("/api/jobs", json=job_payload)
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]

    # 2. Upload 3 synthetic PDF resumes with distinct skill profiles
    strong_java_pdf = make_pdf(
        "Elena Rostova\n"
        "elena.rostova@example.com\n"
        "Senior Java Backend Engineer with 7 years building microservices in Java and Spring Boot.\n"
        "Expertise in PostgreSQL, Docker, Git, and designing high-throughput REST APIs."
    )
    mid_java_pdf = make_pdf(
        "Marcus Vance\n"
        "marcus.vance@example.com\n"
        "Software Developer with 3 years of experience in Java, SQL, PostgreSQL, and Git.\n"
        "Built internal web tools and worked on database queries."
    )
    non_java_pdf = make_pdf(
        "Priya Nair\n"
        "priya.nair@example.com\n"
        "Frontend Engineer specializing in React, TypeScript, and JavaScript.\n"
        "Experienced with Python scripts and UI design systems."
    )

    upload_res = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[
            ("files", ("elena_java.pdf", strong_java_pdf, "application/pdf")),
            ("files", ("marcus_java.pdf", mid_java_pdf, "application/pdf")),
            ("files", ("priya_frontend.pdf", non_java_pdf, "application/pdf")),
        ],
    )
    assert upload_res.status_code == 200
    upload_data = upload_res.json()
    assert upload_data["total_received"] == 3
    assert upload_data["successful_count"] == 3
    assert upload_data["failed_count"] == 0

    results_by_file = {r["filename"]: r for r in upload_data["results"]}
    elena_id = results_by_file["elena_java.pdf"]["candidate_id"]
    marcus_id = results_by_file["marcus_java.pdf"]["candidate_id"]
    priya_id = results_by_file["priya_frontend.pdf"]["candidate_id"]
    elena_app_id = results_by_file["elena_java.pdf"]["application_id"]

    # 3. Verify PDF text extraction & skill extraction in DB
    elena_skills = {
        s.skill_name
        for s in db_session.query(CandidateSkill).filter(CandidateSkill.candidate_id == elena_id).all()
    }
    assert {"Java", "Spring Boot", "PostgreSQL", "Docker", "Git"}.issubset(elena_skills)

    priya_skills = {
        s.skill_name
        for s in db_session.query(CandidateSkill).filter(CandidateSkill.candidate_id == priya_id).all()
    }
    assert "Java" not in priya_skills  # Word boundary check: JavaScript must not trigger Java
    assert "JavaScript" in priya_skills and "React" in priya_skills

    # 4. Verify embeddings are stored in ChromaDB and retrievable
    for cid in (elena_id, marcus_id, priya_id):
        emb = vector_service.get_candidate_embedding(cid)
        assert emb is not None
        assert len(emb) == 384

    # 5. Verify automatic score calculation and candidate ranking order
    rankings_res = client.get(f"/api/jobs/{job_id}/candidates")
    assert rankings_res.status_code == 200
    rankings = rankings_res.json()
    assert rankings["total"] == 3

    items = rankings["items"]
    assert items[0]["candidate_id"] == elena_id
    assert items[1]["candidate_id"] == marcus_id
    assert items[2]["candidate_id"] == priya_id

    # Elena should have 100% skill score and highest final score
    assert items[0]["skill_score"] == 100.0
    assert items[0]["final_score"] > items[1]["final_score"] > items[2]["final_score"]
    assert items[0]["semantic_score"] > 0.0

    # Verify full server filesystem path is NEVER leaked in rankings
    for item in items:
        assert "\\" not in item["resume_path"]
        assert "/" not in item["resume_path"]
        assert item["resume_path"].endswith(".pdf")

    # 6. Open candidate detail page API and inspect score breakdown
    detail_res = client.get(f"/api/applications/{elena_app_id}")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert detail["candidate_name"] == "Elena Rostova"
    assert detail["skill_score"] == 100.0
    assert detail["final_score"] == items[0]["final_score"]
    assert detail["missing_skills"] == []
    assert "Spring Boot" in detail["matched_skills"]
    assert "Senior Java Backend Engineer" in detail["extracted_text"]
    assert "\\" not in detail["resume_path"] and "/" not in detail["resume_path"]

    # 7. Shortlist top candidate and verify status update
    patch_res = client.patch(
        f"/api/applications/{elena_app_id}/status",
        json={"status": "SHORTLISTED"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["status"] == "SHORTLISTED"

    # Recalculate scores -> shortlisted decision must be preserved
    recalc_res = client.post(f"/api/jobs/{job_id}/match")
    assert recalc_res.status_code == 200
    shortlisted_only = client.get(f"/api/jobs/{job_id}/candidates?status=SHORTLISTED").json()
    assert shortlisted_only["total"] == 1
    assert shortlisted_only["items"][0]["application_id"] == elena_app_id

    # 8. Updating job requirements invalidates stale scores while keeping SHORTLISTED status
    update_res = client.put(
        f"/api/jobs/{job_id}",
        json={"required_skills": ["Java", "Spring Boot", "Kubernetes"]},
    )
    assert update_res.status_code == 200
    refreshed = client.get(f"/api/jobs/{job_id}/candidates").json()
    elena_refreshed = next(i for i in refreshed["items"] if i["candidate_id"] == elena_id)
    assert elena_refreshed["status"] == "SHORTLISTED"
    assert elena_refreshed["skill_score"] < 100.0  # Kubernetes is missing
    assert "Kubernetes" in elena_refreshed["missing_skills"]

    # 9. Duplicate upload rejection must NOT leave orphan PDF file on disk
    files_before = set(settings.UPLOAD_DIR.iterdir())
    dup_res = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[("files", ("elena_duplicate.pdf", strong_java_pdf, "application/pdf"))],
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["failed_count"] == 1
    assert "Duplicate application" in dup_res.json()["results"][0]["message"]
    files_after = set(settings.UPLOAD_DIR.iterdir())
    assert files_before == files_after, "Rejected duplicate upload left an orphan file on disk"

    # 10. Deleting job cascades to applications (no broken foreign keys)
    del_res = client.delete(f"/api/jobs/{job_id}")
    assert del_res.status_code == 200
    remaining_apps = db_session.query(Application).filter(Application.job_id == job_id).count()
    assert remaining_apps == 0


def test_security_and_error_handling(client: TestClient, db_session: Session):
    # 1. Invalid job IDs return clean 404
    assert client.get("/api/jobs/999999").status_code == 404
    assert client.get("/api/jobs/999999/candidates").status_code == 404
    assert client.post("/api/jobs/999999/match").status_code == 404
    assert client.get("/api/applications/999999").status_code == 404
    assert client.patch("/api/applications/999999/status", json={"status": "SHORTLISTED"}).status_code == 404

    # 2. Uploaded resumes directory is NOT publicly exposed via static routes
    assert client.get("/uploads/resume_test.pdf").status_code == 404
    assert client.get("/api/uploads/resume_test.pdf").status_code == 404

    # 3. Malformed, empty, and blank PDFs are rejected cleanly in a single batch
    job_id = client.post(
        "/api/jobs",
        json={
            "title": "QA Engineer",
            "description": "Automated testing and quality assurance role.",
            "required_skills": ["Python"],
        },
    ).json()["id"]

    malformed_pdf = b"%PDF-1.4\nCORRUPTED_GARBAGE_BYTES"
    empty_pdf = b""
    blank_pdf = make_pdf("")
    non_pdf = b"hello world"

    res = client.post(
        f"/api/jobs/{job_id}/resumes",
        files=[
            ("files", ("corrupt.pdf", malformed_pdf, "application/pdf")),
            ("files", ("empty.pdf", empty_pdf, "application/pdf")),
            ("files", ("blank.pdf", blank_pdf, "application/pdf")),
            ("files", ("script.exe", non_pdf, "application/octet-stream")),
        ],
    )
    assert res.status_code == 200
    data = res.json()
    assert data["successful_count"] == 0
    assert data["failed_count"] == 4
    # Ensure no files were saved to disk for rejected uploads
    assert list(settings.UPLOAD_DIR.iterdir()) == []

    # 4. Stale vector pruning during reindex
    vector_service.upsert_candidate_resume(
        candidate_id=888888,
        text="Stale candidate resume that no longer exists in DB.",
    )
    assert vector_service.get_candidate_embedding(888888) is not None
    reindex_res = client.post("/api/reindex")
    assert reindex_res.status_code == 200
    assert vector_service.get_candidate_embedding(888888) is None
