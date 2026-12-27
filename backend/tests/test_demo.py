"""The shared read-only sample account behind "Look around first"."""

from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Application, PasswordResetToken, Resume, User
from app.services.demo import DEMO_EMAIL


def _demo_headers(client):
    response = client.post("/api/auth/demo")
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_demo_signs_in_to_a_filled_sample_account(client):
    headers = _demo_headers(client)

    me = client.get("/api/auth/me", headers=headers).json()
    assert me["is_demo"] is True
    assert me["email"] == DEMO_EMAIL

    applications = client.get("/api/applications", headers=headers).json()
    assert {a["status"] for a in applications} == {
        "applied", "online_assessment", "interview", "offer", "rejected",
    }
    assert client.get("/api/resumes/active", headers=headers).json()["master_content"]
    assert client.get("/api/saved", headers=headers).json()
    history = client.get("/api/history", headers=headers).json()
    assert any(entry.get("documents") for entry in history)


def test_every_visitor_shares_one_account_without_duplicating_data(client, db):
    first = client.get("/api/auth/me", headers=_demo_headers(client)).json()
    second = client.get("/api/auth/me", headers=_demo_headers(client)).json()
    assert first["id"] == second["id"]

    assert db.scalar(select(User).where(User.email == DEMO_EMAIL)).is_demo
    count = len(db.scalars(select(Application).where(Application.user_id == first["id"])).all())
    assert count == 5


def test_demo_account_cannot_change_anything(client):
    headers = _demo_headers(client)
    application = client.get("/api/applications", headers=headers).json()[0]
    job_id = application["job"]["id"] if "job" in application else application["job_id"]

    refused = [
        client.patch("/api/profile", json={"name": "Someone else"}, headers=headers),
        client.patch(
            f"/api/applications/{application['id']}", json={"status": "withdrawn"}, headers=headers
        ),
        client.delete(f"/api/applications/{application['id']}", headers=headers),
        client.post(f"/api/jobs/{job_id}/match", headers=headers),
        client.post("/api/applications", json={"company": "X", "position": "Y"}, headers=headers),
    ]
    for response in refused:
        assert response.status_code == 403, response.text
        assert "Sign up" in response.json()["detail"]

    assert client.get("/api/auth/me", headers=headers).json()["name"] == "Jordan Lee"


def test_demo_account_has_no_password_reset(client, db):
    _demo_headers(client)
    response = client.post("/api/auth/forgot-password", json={"email": DEMO_EMAIL})
    assert response.status_code == 202

    user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    assert db.scalars(
        select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    ).all() == []


def test_stale_sample_data_is_rewritten(client, db):
    _demo_headers(client)
    user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
    resume = db.scalar(select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True)))
    resume.uploaded_at = datetime.now(timezone.utc) - timedelta(days=30)
    db.commit()
    old_id = resume.id

    _demo_headers(client)
    db.expire_all()
    fresh = db.scalar(select(Resume).where(Resume.user_id == user.id, Resume.is_active.is_(True)))
    assert fresh.id != old_id
    assert len(db.scalars(select(Application).where(Application.user_id == user.id)).all()) == 5


def test_demo_can_be_turned_off(client, monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "demo_enabled", False)
    assert client.post("/api/auth/demo").status_code == 404


def test_ordinary_accounts_can_still_write(client, auth):
    headers, _, _ = auth()
    response = client.patch("/api/profile", json={"name": "Renamed"}, headers=headers)
    assert response.status_code == 200
    assert client.get("/api/auth/me", headers=headers).json()["is_demo"] is False
