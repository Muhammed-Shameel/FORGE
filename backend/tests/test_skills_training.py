from __future__ import annotations

from fastapi.testclient import TestClient


def test_list_skills_training(client: TestClient) -> None:
    response = client.get("/api/skills-training")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 20
    # Check that skills have prerequisite_ids and spaced_repetition
    first_skill = data[0]
    assert "id" in first_skill
    assert "code" in first_skill
    assert "title" in first_skill
    assert "spaced_repetition" in first_skill


def test_list_due_skills(client: TestClient) -> None:
    response = client.get("/api/skills-training/due")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)


def test_review_skill_sm2(client: TestClient) -> None:
    # First get list of skills to get a valid ID
    list_res = client.get("/api/skills-training")
    skills = list_res.json()
    assert len(skills) > 0
    skill_id = skills[0]["id"]

    # Submit a review with quality 4 (good recall)
    review_res = client.post(f"/api/skills-training/{skill_id}/review", json={"quality": 4})
    assert review_res.status_code == 200
    rev_data = review_res.json()
    assert rev_data["skill_id"] == skill_id
    assert rev_data["repetitions"] == 1
    assert rev_data["interval_days"] >= 1
    assert "next_due_at" in rev_data
