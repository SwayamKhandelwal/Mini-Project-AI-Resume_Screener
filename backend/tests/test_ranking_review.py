import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.db_models import Job, Candidate, CandidateSkill, Application
from app.services.matching_service import matching_service


@pytest.fixture
def sample_job_and_candidates(db_session: Session):
    """
    Creates a job with required skills and multiple candidates with varied applications.
    """
    job = Job(
        title="Full Stack Cloud Engineer",
        description="Looking for an engineer proficient in Python, React, Docker, and AWS.",
        required_skills=["Python", "React", "Docker", "AWS"],
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    # Candidate 1: High match (4/4 skills)
    c1 = Candidate(
        name="Alice Walker",
        email="alice@example.com",
        resume_path="/uploads/alice.pdf",
        extracted_text="Experienced engineer with Python, React, Docker, and AWS expertise.",
    )
    # Candidate 2: Medium match (2/4 skills)
    c2 = Candidate(
        name="Bob Taylor",
        email="bob@example.com",
        resume_path="/uploads/bob.pdf",
        extracted_text="Developer with strong Python and Docker experience.",
    )
    # Candidate 3: Tied with Candidate 2 on scores
    c3 = Candidate(
        name="Charlie Clark",
        email="charlie@example.com",
        resume_path="/uploads/charlie.pdf",
        extracted_text="Developer with strong React and AWS experience.",
    )
    # Candidate 4: Low match (1/4 skills)
    c4 = Candidate(
        name="Diana Prince",
        email="diana@example.com",
        resume_path="/uploads/diana.pdf",
        extracted_text="Junior programmer familiar with Python.",
    )
    # Candidate 5: Zero match
    c5 = Candidate(
        name="Edward Norton",
        email="edward@example.com",
        resume_path="/uploads/edward.pdf",
        extracted_text="Digital marketer specializing in SEO.",
    )
    db_session.add_all([c1, c2, c3, c4, c5])
    db_session.commit()

    # Create applications
    # c1: skill 100, sim 80 -> final = 0.60*100 + 0.40*80 = 92.0
    app1 = Application(
        job_id=job.id,
        candidate_id=c1.id,
        skill_score=100.0,
        similarity_score=80.0,
        final_score=92.0,
        status="APPLIED",
    )
    # c2: skill 50, sim 60 -> final = 0.60*50 + 0.40*60 = 54.0
    app2 = Application(
        job_id=job.id,
        candidate_id=c2.id,
        skill_score=50.0,
        similarity_score=60.0,
        final_score=54.0,
        status="UNDER_REVIEW",
    )
    # c3: skill 50, sim 60 -> final = 54.0 (Tied with c2, but app3.id > app2.id)
    app3 = Application(
        job_id=job.id,
        candidate_id=c3.id,
        skill_score=50.0,
        similarity_score=60.0,
        final_score=54.0,
        status="SHORTLISTED",
    )
    # c4: skill 25, sim 40 -> final = 0.60*25 + 0.40*40 = 31.0
    app4 = Application(
        job_id=job.id,
        candidate_id=c4.id,
        skill_score=25.0,
        similarity_score=40.0,
        final_score=31.0,
        status="REJECTED",
    )
    # c5: skill 0, sim 10 -> final = 4.0
    app5 = Application(
        job_id=job.id,
        candidate_id=c5.id,
        skill_score=0.0,
        similarity_score=10.0,
        final_score=4.0,
        status="SCREENED",
    )
    db_session.add_all([app1, app2, app3, app4, app5])
    db_session.commit()

    # Seed candidate skills
    db_session.add_all([
        CandidateSkill(candidate_id=c1.id, skill_name="Python"),
        CandidateSkill(candidate_id=c1.id, skill_name="React"),
        CandidateSkill(candidate_id=c1.id, skill_name="Docker"),
        CandidateSkill(candidate_id=c1.id, skill_name="AWS"),
        CandidateSkill(candidate_id=c2.id, skill_name="Python"),
        CandidateSkill(candidate_id=c2.id, skill_name="Docker"),
        CandidateSkill(candidate_id=c3.id, skill_name="React"),
        CandidateSkill(candidate_id=c3.id, skill_name="AWS"),
        CandidateSkill(candidate_id=c4.id, skill_name="Python"),
    ])
    db_session.commit()

    return {
        "job": job,
        "candidates": [c1, c2, c3, c4, c5],
        "applications": [app1, app2, app3, app4, app5],
    }


# =========================================================================
# 1. Ranking & Stable Sorting Tests
# =========================================================================

def test_get_ranked_candidates_sorting(client: TestClient, sample_job_and_candidates):
    job = sample_job_and_candidates["job"]
    app2 = sample_job_and_candidates["applications"][1]
    app3 = sample_job_and_candidates["applications"][2]

    response = client.get(f"/api/jobs/{job.id}/candidates")
    assert response.status_code == 200
    data = response.json()

    assert data["job_id"] == job.id
    assert data["total"] == 5
    items = data["items"]

    # Rank 1: Alice Walker (final_score 92.0)
    assert items[0]["candidate_name"] == "Alice Walker"
    assert items[0]["final_score"] == 92.0
    assert items[0]["rank"] == 1

    # Stable sorting for equal scores: app2 and app3 both have final_score=54.0, skill=50.0, sim=60.0
    # app2 was created before app3 (app2.id < app3.id), so app2 is ranked 2, app3 is ranked 3
    assert items[1]["application_id"] == app2.id
    assert items[1]["rank"] == 2
    assert items[2]["application_id"] == app3.id
    assert items[2]["rank"] == 3

    # Rank 4: Diana Prince (final_score 31.0)
    assert items[3]["candidate_name"] == "Diana Prince"
    assert items[3]["rank"] == 4

    # Rank 5: Edward Norton (final_score 4.0)
    assert items[4]["candidate_name"] == "Edward Norton"
    assert items[4]["rank"] == 5


# =========================================================================
# 2. Filtering Tests
# =========================================================================

def test_filter_by_min_score(client: TestClient, sample_job_and_candidates):
    job = sample_job_and_candidates["job"]

    # Filter min_score = 50.0 (should match Alice: 92.0, Bob: 54.0, Charlie: 54.0)
    response = client.get(f"/api/jobs/{job.id}/candidates?min_score=50.0")
    assert response.status_code == 200
    data = response.json()

    assert data["total"] == 3
    for item in data["items"]:
        assert item["final_score"] >= 50.0

    # Filter min_score = 95.0 (should match none)
    res_high = client.get(f"/api/jobs/{job.id}/candidates?min_score=95.0")
    assert res_high.status_code == 200
    assert res_high.json()["total"] == 0
    assert len(res_high.json()["items"]) == 0


def test_filter_by_review_status(client: TestClient, sample_job_and_candidates):
    job = sample_job_and_candidates["job"]

    # Filter status = SHORTLISTED
    res_short = client.get(f"/api/jobs/{job.id}/candidates?status=SHORTLISTED")
    assert res_short.status_code == 200
    data = res_short.json()
    assert data["total"] == 1
    assert data["items"][0]["candidate_name"] == "Charlie Clark"
    assert data["items"][0]["review_status"] == "SHORTLISTED"

    # Filter status = UNDER_REVIEW
    res_review = client.get(f"/api/jobs/{job.id}/candidates?status=UNDER_REVIEW")
    assert res_review.status_code == 200
    assert res_review.json()["total"] == 1
    assert res_review.json()["items"][0]["candidate_name"] == "Bob Taylor"

    # Filter status = REJECTED
    res_rej = client.get(f"/api/jobs/{job.id}/candidates?status=REJECTED")
    assert res_rej.status_code == 200
    assert res_rej.json()["total"] == 1
    assert res_rej.json()["items"][0]["candidate_name"] == "Diana Prince"


def test_combined_min_score_and_status_filter(client: TestClient, sample_job_and_candidates):
    job = sample_job_and_candidates["job"]

    # Shortlisted candidates with min_score >= 50
    response = client.get(f"/api/jobs/{job.id}/candidates?min_score=50.0&status=SHORTLISTED")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["candidate_name"] == "Charlie Clark"

    # Shortlisted candidates with min_score >= 80 (Charlie is 54.0, so should be 0)
    res_empty = client.get(f"/api/jobs/{job.id}/candidates?min_score=80.0&status=SHORTLISTED")
    assert res_empty.status_code == 200
    assert res_empty.json()["total"] == 0


# =========================================================================
# 3. Pagination Tests
# =========================================================================

def test_pagination(client: TestClient, sample_job_and_candidates):
    job = sample_job_and_candidates["job"]

    # Page 1 with page_size=2
    res_p1 = client.get(f"/api/jobs/{job.id}/candidates?page=1&page_size=2")
    assert res_p1.status_code == 200
    d1 = res_p1.json()
    assert d1["total"] == 5
    assert d1["page"] == 1
    assert d1["page_size"] == 2
    assert d1["total_pages"] == 3
    assert len(d1["items"]) == 2
    assert d1["items"][0]["candidate_name"] == "Alice Walker"

    # Page 2 with page_size=2
    res_p2 = client.get(f"/api/jobs/{job.id}/candidates?page=2&page_size=2")
    assert res_p2.status_code == 200
    d2 = res_p2.json()
    assert d2["page"] == 2
    assert len(d2["items"]) == 2
    # Ensure page 2 items are distinct from page 1
    p1_ids = [item["candidate_id"] for item in d1["items"]]
    p2_ids = [item["candidate_id"] for item in d2["items"]]
    assert set(p1_ids).isdisjoint(set(p2_ids))

    # Page out of bounds
    res_p99 = client.get(f"/api/jobs/{job.id}/candidates?page=99&page_size=2")
    assert res_p99.status_code == 200
    assert len(res_p99.json()["items"]) == 0


def test_invalid_pagination_parameters(client: TestClient, sample_job_and_candidates):
    job = sample_job_and_candidates["job"]

    # Page 0 is invalid
    res_p0 = client.get(f"/api/jobs/{job.id}/candidates?page=0")
    assert res_p0.status_code == 422

    # Page size 0 is invalid
    res_s0 = client.get(f"/api/jobs/{job.id}/candidates?page_size=0")
    assert res_s0.status_code == 422

    # Page size > 100 is invalid
    res_s101 = client.get(f"/api/jobs/{job.id}/candidates?page_size=101")
    assert res_s101.status_code == 422


# =========================================================================
# 4. Empty Candidate List & Nonexistent Job
# =========================================================================

def test_empty_candidate_list(client: TestClient, db_session: Session):
    empty_job = Job(title="Empty Job", description="No applicants yet.", required_skills=["Rust"])
    db_session.add(empty_job)
    db_session.commit()
    db_session.refresh(empty_job)

    res = client.get(f"/api/jobs/{empty_job.id}/candidates")
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 0
    assert data["total_pages"] == 0
    assert data["items"] == []


def test_nonexistent_job_returns_404(client: TestClient):
    res = client.get("/api/jobs/99999/candidates")
    assert res.status_code == 404
    assert "not found" in res.json()["detail"].lower()


# =========================================================================
# 5. Application Detail API (`GET /api/applications/{application_id}`)
# =========================================================================

def test_get_application_detail(client: TestClient, sample_job_and_candidates):
    app = sample_job_and_candidates["applications"][0]

    response = client.get(f"/api/applications/{app.id}")
    assert response.status_code == 200
    data = response.json()

    assert data["application_id"] == app.id
    assert data["candidate_name"] == "Alice Walker"
    assert data["candidate_email"] == "alice@example.com"
    assert data["job_title"] == "Full Stack Cloud Engineer"
    assert "Python" in data["matched_skills"]
    assert "React" in data["matched_skills"]
    assert data["missing_skills"] == []
    assert data["final_score"] == 92.0
    assert data["skill_score"] == 100.0
    assert data["semantic_score"] == 80.0
    assert data["review_status"] == "APPLIED"


def test_get_nonexistent_application_detail(client: TestClient):
    response = client.get("/api/applications/99999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


# =========================================================================
# 6. Status Update API (`PATCH /api/applications/{application_id}/status`)
# =========================================================================

def test_update_application_status_flow(client: TestClient, sample_job_and_candidates, db_session: Session):
    app = sample_job_and_candidates["applications"][0]

    # Update to UNDER_REVIEW
    res_under = client.patch(
        f"/api/applications/{app.id}/status",
        json={"status": "UNDER_REVIEW"},
    )
    assert res_under.status_code == 200
    assert res_under.json()["status"] == "UNDER_REVIEW"
    assert res_under.json()["previous_status"] == "APPLIED"

    # Update to SHORTLISTED
    res_short = client.patch(
        f"/api/applications/{app.id}/status",
        json={"status": "SHORTLISTED"},
    )
    assert res_short.status_code == 200
    assert res_short.json()["status"] == "SHORTLISTED"
    assert res_short.json()["previous_status"] == "UNDER_REVIEW"

    # Update to REJECTED
    res_rej = client.patch(
        f"/api/applications/{app.id}/status",
        json={"status": "REJECTED"},
    )
    assert res_rej.status_code == 200
    assert res_rej.json()["status"] == "REJECTED"

    # Verify persisted in database
    db_session.refresh(app)
    assert app.status == "REJECTED"


def test_update_status_case_insensitivity(client: TestClient, sample_job_and_candidates):
    app = sample_job_and_candidates["applications"][0]

    # Test lowercase input normalized to uppercase
    res = client.patch(
        f"/api/applications/{app.id}/status",
        json={"status": "shortlisted"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "SHORTLISTED"


def test_update_status_invalid_value(client: TestClient, sample_job_and_candidates):
    app = sample_job_and_candidates["applications"][0]

    # Invalid status
    res = client.patch(
        f"/api/applications/{app.id}/status",
        json={"status": "AUTO_HIRED"},
    )
    assert res.status_code == 422


def test_update_status_nonexistent_application(client: TestClient):
    res = client.patch(
        "/api/applications/99999/status",
        json={"status": "SHORTLISTED"},
    )
    assert res.status_code == 404


# =========================================================================
# 7. Recruiter Control & Match Recalculation Resilience
# =========================================================================

def test_recalculate_preserves_recruiter_decisions(client: TestClient, sample_job_and_candidates, db_session: Session):
    job = sample_job_and_candidates["job"]
    app_shortlisted = sample_job_and_candidates["applications"][2]  # c3: SHORTLISTED
    app_rejected = sample_job_and_candidates["applications"][3]     # c4: REJECTED

    # Mock vector service for recalculation
    mock_vec = MagicMock()
    mock_vec.query_similarity_scores.return_value = {
        app_shortlisted.candidate_id: 85.0,
        app_rejected.candidate_id: 95.0,
    }
    mock_vec.upsert_candidate_resume.return_value = True

    with patch.object(matching_service, "vector_service", mock_vec):
        res = client.post(f"/api/jobs/{job.id}/match")
        assert res.status_code == 200

        # Recruiter decisions MUST NOT be reset to SCREENED
        db_session.refresh(app_shortlisted)
        assert app_shortlisted.status == "SHORTLISTED"

        db_session.refresh(app_rejected)
        assert app_rejected.status == "REJECTED"


# =========================================================================
# 8. Job Boundary Isolation Test
# =========================================================================

def test_job_candidate_isolation(client: TestClient, sample_job_and_candidates, db_session: Session):
    job1 = sample_job_and_candidates["job"]

    # Create Job 2 with its own candidate and application
    job2 = Job(title="DevOps Engineer", description="Docker Kubernetes CI/CD", required_skills=["Kubernetes"])
    db_session.add(job2)
    db_session.commit()
    db_session.refresh(job2)

    c_other = Candidate(name="Other Guy", email="other@job2.com", extracted_text="Kubernetes expert")
    db_session.add(c_other)
    db_session.commit()
    db_session.refresh(c_other)

    app_other = Application(job_id=job2.id, candidate_id=c_other.id, final_score=88.0, status="APPLIED")
    db_session.add(app_other)
    db_session.commit()

    # Job 1 candidates should not contain job 2 candidate
    res1 = client.get(f"/api/jobs/{job1.id}/candidates")
    names1 = [item["candidate_name"] for item in res1.json()["items"]]
    assert "Other Guy" not in names1

    # Job 2 candidates should only contain job 2 candidate
    res2 = client.get(f"/api/jobs/{job2.id}/candidates")
    assert res2.json()["total"] == 1
    assert res2.json()["items"][0]["candidate_name"] == "Other Guy"
