from fastapi.testclient import TestClient


def test_create_job_success(client: TestClient):
    payload = {
        "title": "Backend Developer",
        "description": "Looking for a Python developer proficient in FastAPI.",
        "required_skills": ["Python", "FastAPI", "PostgreSQL"],
    }
    response = client.post("/api/jobs", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Backend Developer"
    assert data["description"] == payload["description"]
    assert data["required_skills"] == ["Python", "FastAPI", "PostgreSQL"]
    assert "id" in data
    assert "created_at" in data
    assert data["application_count"] == 0


def test_create_job_invalid_input(client: TestClient):
    # Missing required title and description
    response = client.post("/api/jobs", json={})
    assert response.status_code == 422

    # Description too short (less than 10 chars)
    response2 = client.post(
        "/api/jobs",
        json={"title": "Dev", "description": "short"},
    )
    assert response2.status_code == 422

    # Empty whitespace title
    response3 = client.post(
        "/api/jobs",
        json={"title": "   ", "description": "Valid description with plenty of characters."},
    )
    assert response3.status_code == 422


def test_list_jobs(client: TestClient):
    # Create two jobs
    client.post(
        "/api/jobs",
        json={
            "title": "Job A",
            "description": "Job A description details here.",
            "required_skills": ["React"],
        },
    )
    client.post(
        "/api/jobs",
        json={
            "title": "Job B",
            "description": "Job B description details here.",
            "required_skills": ["Node.js"],
        },
    )

    response = client.get("/api/jobs")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 2


def test_get_job_by_id_success(client: TestClient):
    create_res = client.post(
        "/api/jobs",
        json={
            "title": "Frontend Engineer",
            "description": "Building interactive dashboards in React.",
            "required_skills": ["React", "TypeScript", "Vite"],
        },
    )
    job_id = create_res.json()["id"]

    response = client.get(f"/api/jobs/{job_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == job_id
    assert data["title"] == "Frontend Engineer"
    assert "React" in data["required_skills"]


def test_get_nonexistent_job_id(client: TestClient):
    response = client.get("/api/jobs/999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_update_job_success(client: TestClient):
    create_res = client.post(
        "/api/jobs",
        json={
            "title": "Junior Python Dev",
            "description": "Initial entry-level python role description.",
            "required_skills": ["Python"],
        },
    )
    job_id = create_res.json()["id"]

    # Update title and skills
    update_res = client.put(
        f"/api/jobs/{job_id}",
        json={
            "title": "Mid-level Python Dev",
            "required_skills": ["Python", "FastAPI", "Docker"],
        },
    )
    assert update_res.status_code == 200
    updated_data = update_res.json()
    assert updated_data["title"] == "Mid-level Python Dev"
    assert updated_data["description"] == "Initial entry-level python role description."
    assert updated_data["required_skills"] == ["Python", "FastAPI", "Docker"]

    # Verify persistence via GET
    get_res = client.get(f"/api/jobs/{job_id}")
    assert get_res.json()["title"] == "Mid-level Python Dev"


def test_update_job_invalid_input(client: TestClient):
    create_res = client.post(
        "/api/jobs",
        json={
            "title": "QA Engineer",
            "description": "Quality assurance and testing role description.",
            "required_skills": ["Pytest"],
        },
    )
    job_id = create_res.json()["id"]

    # Empty body
    res1 = client.put(f"/api/jobs/{job_id}", json={})
    assert res1.status_code == 400
    assert "at least one field" in res1.json()["detail"].lower()

    # Description too short
    res2 = client.put(f"/api/jobs/{job_id}", json={"description": "tiny"})
    assert res2.status_code == 422


def test_update_nonexistent_job_id(client: TestClient):
    response = client.put(
        "/api/jobs/999999",
        json={"title": "Nonexistent Title"},
    )
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_delete_job_success(client: TestClient):
    create_res = client.post(
        "/api/jobs",
        json={
            "title": "Temporary Role",
            "description": "This role will be deleted shortly in tests.",
            "required_skills": ["Git"],
        },
    )
    job_id = create_res.json()["id"]

    # Delete
    del_res = client.delete(f"/api/jobs/{job_id}")
    assert del_res.status_code == 200
    assert "deleted successfully" in del_res.json()["message"].lower()

    # Verify 404 on subsequent GET
    get_res = client.get(f"/api/jobs/{job_id}")
    assert get_res.status_code == 404


def test_delete_nonexistent_job_id(client: TestClient):
    response = client.delete("/api/jobs/999999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()
