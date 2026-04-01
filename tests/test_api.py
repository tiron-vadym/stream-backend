from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app


@pytest.fixture()
def client(tmp_path):
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}", connect_args={"check_same_thread": False}, future=True
    )
    TestingSessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_user(client: TestClient, email: str, role: str, password: str = "secret123") -> dict:
    response = client.post(
        "/auth/register",
        json={
            "email": email,
            "name": email.split("@")[0],
            "password": password,
            "role": role,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def get_token(client: TestClient, email: str, password: str = "secret123") -> str:
    response = client.post(
        "/auth/login",
        data={"username": email, "password": password, "grant_type": "password"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def test_happy_path_lifecycle(client: TestClient):
    chief = register_user(client, "chief@test.com", "chief")
    m1 = register_user(client, "m1@test.com", "member")
    m2 = register_user(client, "m2@test.com", "member")

    chief_token = get_token(client, chief["email"])
    m1_token = get_token(client, m1["email"])
    m2_token = get_token(client, m2["email"])

    start_at = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    created = client.post(
        "/expeditions",
        json={"title": "Everest", "description": "Test", "start_at": start_at, "capacity": 3},
        headers=auth_headers(chief_token),
    )
    assert created.status_code == 201, created.text
    expedition_id = created.json()["id"]

    invite1 = client.post(
        f"/expeditions/{expedition_id}/invite",
        json={"user_id": m1["id"]},
        headers=auth_headers(chief_token),
    )
    assert invite1.status_code == 201
    invite2 = client.post(
        f"/expeditions/{expedition_id}/invite",
        json={"user_id": m2["id"]},
        headers=auth_headers(chief_token),
    )
    assert invite2.status_code == 201

    c1 = client.post(f"/expeditions/{expedition_id}/confirm", headers=auth_headers(m1_token))
    assert c1.status_code == 200
    c2 = client.post(f"/expeditions/{expedition_id}/confirm", headers=auth_headers(m2_token))
    assert c2.status_code == 200

    ready = client.post(
        f"/expeditions/{expedition_id}/status",
        json={"status": "ready"},
        headers=auth_headers(chief_token),
    )
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready"

    active = client.post(
        f"/expeditions/{expedition_id}/status",
        json={"status": "active"},
        headers=auth_headers(chief_token),
    )
    assert active.status_code == 200, active.text
    assert active.json()["status"] == "active"

    finished = client.post(
        f"/expeditions/{expedition_id}/status",
        json={"status": "finished"},
        headers=auth_headers(chief_token),
    )
    assert finished.status_code == 200
    assert finished.json()["status"] == "finished"


def test_cannot_invite_same_member_twice(client: TestClient):
    chief = register_user(client, "chief2@test.com", "chief")
    member = register_user(client, "member2@test.com", "member")
    chief_token = get_token(client, chief["email"])

    start_at = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    expedition = client.post(
        "/expeditions",
        json={"title": "A", "description": None, "start_at": start_at, "capacity": 2},
        headers=auth_headers(chief_token),
    ).json()

    first = client.post(
        f"/expeditions/{expedition['id']}/invite",
        json={"user_id": member["id"]},
        headers=auth_headers(chief_token),
    )
    assert first.status_code == 201

    second = client.post(
        f"/expeditions/{expedition['id']}/invite",
        json={"user_id": member["id"]},
        headers=auth_headers(chief_token),
    )
    assert second.status_code == 400


def test_member_conflict_for_active_expedition(client: TestClient):
    chief1 = register_user(client, "chief3@test.com", "chief")
    chief2 = register_user(client, "chief4@test.com", "chief")
    m1 = register_user(client, "mc1@test.com", "member")
    m2 = register_user(client, "mc2@test.com", "member")
    m3 = register_user(client, "mc3@test.com", "member")

    c1_token = get_token(client, chief1["email"])
    c2_token = get_token(client, chief2["email"])
    m1_token = get_token(client, m1["email"])
    m2_token = get_token(client, m2["email"])
    m3_token = get_token(client, m3["email"])

    start_at = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()

    exp1 = client.post(
        "/expeditions",
        json={"title": "E1", "description": None, "start_at": start_at, "capacity": 2},
        headers=auth_headers(c1_token),
    ).json()
    exp2 = client.post(
        "/expeditions",
        json={"title": "E2", "description": None, "start_at": start_at, "capacity": 2},
        headers=auth_headers(c2_token),
    ).json()

    for exp_id, member_id, chief_token in [
        (exp1["id"], m1["id"], c1_token),
        (exp1["id"], m2["id"], c1_token),
        (exp2["id"], m1["id"], c2_token),
        (exp2["id"], m3["id"], c2_token),
    ]:
        response = client.post(
            f"/expeditions/{exp_id}/invite",
            json={"user_id": member_id},
            headers=auth_headers(chief_token),
        )
        assert response.status_code == 201

    assert client.post(f"/expeditions/{exp1['id']}/confirm", headers=auth_headers(m1_token)).status_code == 200
    assert client.post(f"/expeditions/{exp1['id']}/confirm", headers=auth_headers(m2_token)).status_code == 200
    assert client.post(f"/expeditions/{exp2['id']}/confirm", headers=auth_headers(m1_token)).status_code == 200
    assert client.post(f"/expeditions/{exp2['id']}/confirm", headers=auth_headers(m3_token)).status_code == 200

    assert (
        client.post(
            f"/expeditions/{exp1['id']}/status",
            json={"status": "ready"},
            headers=auth_headers(c1_token),
        ).status_code
        == 200
    )
    assert (
        client.post(
            f"/expeditions/{exp1['id']}/status",
            json={"status": "active"},
            headers=auth_headers(c1_token),
        ).status_code
        == 200
    )

    assert (
        client.post(
            f"/expeditions/{exp2['id']}/status",
            json={"status": "ready"},
            headers=auth_headers(c2_token),
        ).status_code
        == 200
    )
    conflict = client.post(
        f"/expeditions/{exp2['id']}/status",
        json={"status": "active"},
        headers=auth_headers(c2_token),
    )
    assert conflict.status_code == 400


def test_websocket_receives_invite_event(client: TestClient):
    chief = register_user(client, "chiefws@test.com", "chief")
    member = register_user(client, "memberws@test.com", "member")
    chief_token = get_token(client, chief["email"])
    member_token = get_token(client, member["email"])

    start_at = (datetime.now(timezone.utc) - timedelta(minutes=5)).isoformat()
    expedition = client.post(
        "/expeditions",
        json={"title": "WS", "description": None, "start_at": start_at, "capacity": 3},
        headers=auth_headers(chief_token),
    ).json()

    with client.websocket_connect(f"/ws/expeditions?token={member_token}") as websocket:
        invited = client.post(
            f"/expeditions/{expedition['id']}/invite",
            json={"user_id": member["id"]},
            headers=auth_headers(chief_token),
        )
        assert invited.status_code == 201

        message = websocket.receive_json()
        assert message["event"] == "member_invited"
        assert message["expedition_id"] == expedition["id"]
        assert message["data"]["user_id"] == member["id"]
