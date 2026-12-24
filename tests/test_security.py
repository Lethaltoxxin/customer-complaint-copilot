"""Login, tokens, roles, and strange input."""
import secrets
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from copilot.api import create_user, security
from copilot.api.create_user import add_user
from test_api_helpers import PASSWORD, world  # noqa: F401

# Every route that needs a login, with a body that is otherwise fine.
PROTECTED = [
    ("GET", "/choices", None), ("GET", "/complaints", None), ("GET", "/complaints/1", None),
    ("POST", "/complaints/1/drafts", {}), ("POST", "/drafts/1/approve", {}),
    ("POST", "/drafts/1/reject", {"note": "no"}), ("GET", "/labeling", None),
    ("PUT", "/labels/1", {"topic": "other", "urgency": "low"}), ("GET", "/spikes", None), ("GET", "/metrics", None),
]


def make(claims, key=None, algorithm="HS256"):
    return jwt.encode(claims, security.app_secret() if key is None else key, algorithm=algorithm)


def soon(minutes=5):
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def test_the_list_of_protected_routes_is_complete(world):
    from copilot.api.main import app
    open_routes = {"/login", "/health", "/openapi.json", "/docs", "/docs/oauth2-redirect", "/redoc"}
    paths = {route.path for route in app.routes} - open_routes
    tested = {path.replace("/1", "/{id}") for _, path, _ in PROTECTED}
    assert {path.replace("{complaint_id}", "{id}").replace("{draft_id}", "{id}") for path in paths} == tested


@pytest.mark.parametrize("method, path, body", PROTECTED)
def test_no_token_or_a_bad_token_is_refused_everywhere(world, method, path, body):
    good = world.heads["agent"]["Authorization"]
    middle = len("Bearer ") + 30
    bad = {
        "none": {},
        "nonsense": {"Authorization": "Bearer abc"},
        "changed": {"Authorization": good[:middle] + ("A" if good[middle] != "A" else "B") + good[middle + 1:]},
        "run out": {"Authorization": f"Bearer {make({'sub': 'agent', 'exp': soon(-1)})}"},
        "other key": {"Authorization": f"Bearer {make({'sub': 'agent', 'exp': soon()}, secrets.token_hex(32))}"},
        "not signed": {"Authorization": f"Bearer {make({'sub': 'agent', 'exp': soon()}, '', 'none')}"},
        "no end time": {"Authorization": f"Bearer {make({'sub': 'agent'})}"},
        "unknown user": {"Authorization": f"Bearer {make({'sub': 'ghost', 'exp': soon()})}"},
        "role inside": {"Authorization": f"Bearer {make({'sub': 'ghost', 'role': 'manager', 'exp': soon()})}"},
    }
    for name, headers in bad.items():
        assert world.client.request(method, path, json=body, headers=headers).status_code == 401, name


def test_only_a_manager_sees_the_metrics_and_a_refusal_is_noted(world):
    assert world.client.get("/metrics", headers=world.heads["agent"]).status_code == 403
    assert world.client.get("/metrics", headers=world.heads["boss"]).status_code == 200
    assert world.sql("SELECT COUNT(*) FROM audit_log WHERE username = 'agent' AND action = 'refused'") == [(1,)]


def test_a_claimed_role_in_the_token_does_not_count(world):
    token = make({"sub": "agent", "role": "manager", "exp": soon()})
    assert world.client.get("/metrics", headers={"Authorization": f"Bearer {token}"}).status_code == 403


def test_a_removed_user_is_out_at_once(world):
    add_user(world.db, "leaver", PASSWORD, "agent")
    head = {"Authorization": f"Bearer {world.login('leaver').json()['token']}"}
    assert world.client.get("/spikes", headers=head).status_code == 200
    world.sql("UPDATE app_user SET is_active = FALSE WHERE username = 'leaver'")
    assert world.client.get("/spikes", headers=head).status_code == 401
    assert world.login("leaver").status_code == 401


def test_unknown_user_and_wrong_password_look_the_same(world):
    unknown, wrong = world.login("nobody", "x" * 12), world.login("agent2", "x" * 12)
    assert unknown.status_code == wrong.status_code == 401 and unknown.json() == wrong.json()
    assert world.login("agent2").status_code == 200  # and a good login clears the count
    assert world.sql("SELECT failed_logins FROM app_user WHERE username = 'agent2'") == [(0,)]


def test_five_wrong_tries_lock_the_account_and_time_opens_it(world):
    add_user(world.db, "clumsy", PASSWORD, "agent")
    for _ in range(security.MAX_FAILED):
        assert world.login("clumsy", "wrong").status_code == 401
    locked = world.login("clumsy")
    assert locked.status_code == 401 and locked.json()["detail"] == security.LOGIN_FAILED
    world.sql("UPDATE app_user SET locked_until = NOW() - INTERVAL 1 SECOND WHERE username = 'clumsy'")
    assert world.login("clumsy").status_code == 200


def test_wrong_tries_at_the_same_moment_are_all_counted(world):
    from concurrent.futures import ThreadPoolExecutor
    add_user(world.db, "target", PASSWORD, "agent")
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(lambda _: world.login("target", "wrong"), range(5)))
    assert world.login("target").status_code == 401


def test_the_password_is_never_stored_or_repeated(world):
    [(stored,)] = world.sql("SELECT password_hash FROM app_user WHERE username = 'agent'")
    assert stored.startswith("scrypt$") and PASSWORD not in stored
    answer = world.client.post("/login", json={"username": "agent", "password": {"secret": "hunter2"}})
    assert answer.status_code == 422 and "hunter2" not in answer.text
    assert security.hash_password("same") != security.hash_password("same")  # every hash has its own salt


@pytest.mark.parametrize("secret", ["", "short", "put-64-random-letters-and-digits-here"])
def test_the_api_does_not_start_with_a_weak_secret(monkeypatch, secret):
    from fastapi.testclient import TestClient
    from copilot.api.main import app
    monkeypatch.setenv("APP_SECRET", secret)
    with pytest.raises(RuntimeError, match="APP_SECRET"):
        with TestClient(app):
            pass


@pytest.mark.parametrize("name, password, role", [
    ("newbie", "tooshort", "agent"), ("newbie", "xx-newbie-xx-1", "agent"), ("newbie", "a" * 201, "agent"),
    ("New User", "a-long-password", "agent"), ("ab", "a-long-password", "agent"),
    ("newbie", "a-long-password", "admin"), ("agent", "a-long-password", "agent"),
])
def test_bad_new_users_are_refused(world, name, password, role):
    with pytest.raises(ValueError):
        add_user(world.db, name, password, role)
    world.db.rollback()


def test_create_user_asks_twice_and_never_takes_the_password_as_an_option(monkeypatch):
    answers = iter(["a-long-password", "another-password"])
    monkeypatch.setattr("sys.argv", ["create_user", "somebody"])
    monkeypatch.setattr(create_user.getpass, "getpass", lambda _: next(answers))
    monkeypatch.setattr(create_user, "connect", lambda: pytest.fail("nothing may be saved"))
    with pytest.raises(SystemExit, match="not the same"):
        create_user.main()


@pytest.mark.parametrize("evil", [
    "' OR '1'='1", "'; DROP TABLE app_user; --", "%", "_", "\\", "\" OR 1=1 --", "1) UNION SELECT password_hash --",
])
def test_sql_tricks_are_only_text(world, evil):
    assert world.login(evil, evil).status_code == 401
    head = world.heads["agent"]
    found = world.client.get("/complaints", params={"text": evil}, headers=head).json()["total"]
    wanted = world.sql("SELECT COUNT(*) FROM complaint_text WHERE LOCATE(%s, narrative) > 0", (evil,))[0][0]
    assert found == wanted < 6
    assert world.client.get("/complaints", params={"product": evil}, headers=head).json()["total"] == 0
    for name in ("status", "topic", "urgency"):
        assert world.client.get("/complaints", params={name: evil}, headers=head).status_code == 422
    assert world.client.get(f"/complaints/1 {evil}", headers=head).status_code in (404, 422)
    assert world.sql("SELECT COUNT(*) FROM app_user")[0][0] >= 3
