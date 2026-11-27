import pytest
from sqlalchemy.exc import IntegrityError
from app.models.db_models import Job, Candidate, CandidateSkill, Application


def test_job_model_creation(db_session):
    job = Job(
        title="Software Engineer",
        description="Looking for an experienced software engineer.",
        required_skills=["Python", "FastAPI", "PostgreSQL"],
    )
    db_session.add(job)
    db_session.commit()
    db_session.refresh(job)

    assert job.id is not None
    assert job.title == "Software Engineer"
    assert "Python" in job.required_skills
    assert job.created_at is not None


def test_candidate_and_candidate_skills(db_session):
    candidate = Candidate(
        name="Alex Smith",
        email="alex@example.com",
        resume_path="/uploads/alex_resume.pdf",
        extracted_text="Experienced in Python and Docker...",
    )
    db_session.add(candidate)
    db_session.commit()
    db_session.refresh(candidate)

    skill1 = CandidateSkill(candidate_id=candidate.id, skill_name="Python")
    skill2 = CandidateSkill(candidate_id=candidate.id, skill_name="Docker")
    db_session.add_all([skill1, skill2])
    db_session.commit()
    db_session.refresh(candidate)

    assert candidate.id is not None
    assert len(candidate.skills) == 2
    assert {s.skill_name for s in candidate.skills} == {"Python", "Docker"}


def test_application_and_unique_constraint(db_session):
    # Setup job and candidate
    job = Job(
        title="DevOps Engineer",
        description="Kubernetes and CI/CD specialist needed.",
        required_skills=["Kubernetes", "Docker", "Terraform"],
    )
    candidate = Candidate(
        name="Maria Garcia",
        email="maria@example.com",
    )
    db_session.add_all([job, candidate])
    db_session.commit()

    # First application succeeds
    app1 = Application(
        job_id=job.id,
        candidate_id=candidate.id,
        skill_score=85.0,
        similarity_score=90.0,
        final_score=87.0,
        status="SCREENED",
    )
    db_session.add(app1)
    db_session.commit()
    db_session.refresh(app1)

    assert app1.id is not None
    assert app1.final_score == 87.0
    assert app1.job.title == "DevOps Engineer"
    assert app1.candidate.name == "Maria Garcia"

    # Second duplicate application to the same job must raise IntegrityError
    app_duplicate = Application(
        job_id=job.id,
        candidate_id=candidate.id,
        status="APPLIED",
    )
    db_session.add(app_duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()
