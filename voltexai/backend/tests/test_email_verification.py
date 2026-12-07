"""Sign-up with required email verification, resend, verify-then-login, and the
per-client throttle behind a proxy."""
import uuid
from types import SimpleNamespace

import pytest

from backend.config import settings
from backend.middleware import rate_limit
from backend.services import email_service


@pytest.fixture
def outbox(monkeypatch):
    sent = []

    def fake_verify(email, name, token):
        sent.append(("verify", email, token))
        return True

    monkeypatch.setattr(email_service, "send_verification_email", fake_verify)
    monkeypatch.setattr(email_service, "send_welcome_email",
                        lambda email, name: sent.append(("welcome", email, None)) or True)
    return sent


@pytest.fixture
def required(monkeypatch):
    monkeypatch.setattr(settings, "REQUIRE_EMAIL_VERIFICATION", "true")


def _email():
    return f"v_{uuid.uuid4().hex[:8]}@example.com"


def _signup(client, email, password="Passw0rd!x"):
    return client.post("/api/auth/register", json={"email": email, "password": password,
                                                   "full_name": "Ver Ify"})


def test_auto_mode_follows_email_provider(monkeypatch):
    monkeypatch.setattr(settings, "REQUIRE_EMAIL_VERIFICATION", "auto")
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "console")
    assert settings.verification_required is False
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "resend")
    monkeypatch.setattr(settings, "RESEND_API_KEY", "")
    assert settings.verification_required is False         # can't send: never lock users out
    monkeypatch.setattr(settings, "RESEND_API_KEY", "re_test")
    assert settings.verification_required is True
    monkeypatch.setattr(settings, "EMAIL_PROVIDER", "smtp")
    monkeypatch.setattr(settings, "SMTP_HOST", "smtp.gmail.com")
    monkeypatch.setattr(settings, "SMTP_USER", "")
    assert settings.verification_required is False
    monkeypatch.setattr(settings, "SMTP_USER", "me@gmail.com")
    monkeypatch.setattr(settings, "SMTP_PASSWORD", "app-password")
    assert settings.verification_required is True
    monkeypatch.setattr(settings, "REQUIRE_EMAIL_VERIFICATION", "false")
    assert settings.verification_required is False


def test_signup_without_verification_logs_in(client, outbox):
    r = _signup(client, _email())
    assert r.status_code == 201
    body = r.json()
    assert body["access_token"] and body["verification_required"] is False
    assert [k for k, *_ in outbox] == ["verify", "welcome"]


def test_signup_requires_email_then_verify_logs_in(client, outbox, required):
    email = _email()
    r = _signup(client, email)
    assert r.status_code == 201
    body = r.json()
    assert body["verification_required"] is True and body["access_token"] is None
    assert body["email"] == email and email in body["message"]
    assert [(k, e) for k, e, _ in outbox] == [("verify", email)]      # no welcome yet

    # login is refused until the email is confirmed, and a fresh link is sent
    blocked = client.post("/api/auth/login", json={"email": email, "password": "Passw0rd!x"})
    assert blocked.status_code == 403 and blocked.json()["code"] == "email_not_verified"
    assert len([1 for k, *_ in outbox if k == "verify"]) == 2

    token = outbox[-1][2]
    v = client.post("/api/auth/verify", json={"token": token})
    assert v.status_code == 200 and v.json()["access_token"]          # signed straight in
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {v.json()['access_token']}"})
    assert me.json()["is_verified"] is True
    assert ("welcome", email, None) in outbox

    ok = client.post("/api/auth/login", json={"email": email, "password": "Passw0rd!x"})
    assert ok.status_code == 200 and ok.json()["access_token"]


def test_wrong_password_never_reveals_verification_state(client, outbox, required):
    email = _email()
    _signup(client, email)
    bad = client.post("/api/auth/login", json={"email": email, "password": "wrong-password"})
    assert bad.status_code == 401


def test_resend_is_silent_about_unknown_emails(client, outbox, required):
    email = _email()
    _signup(client, email)
    before = len(outbox)
    r1 = client.post("/api/auth/resend-verification", json={"email": email})
    r2 = client.post("/api/auth/resend-verification", json={"email": _email()})
    assert r1.status_code == r2.status_code == 202 and r1.json() == r2.json()
    assert len(outbox) == before + 1


def test_bad_verify_token(client):
    assert client.post("/api/auth/verify", json={"token": "nope"}).status_code == 400


def test_client_ip_uses_proxy_appended_hop(monkeypatch):
    req = SimpleNamespace(headers={"x-forwarded-for": "6.6.6.6, 41.72.1.9"},
                          client=SimpleNamespace(host="10.0.0.1"))
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", True)
    assert rate_limit.client_ip(req) == "41.72.1.9"                   # spoofed first hop ignored
    monkeypatch.setattr(settings, "TRUST_PROXY_HEADERS", False)
    assert rate_limit.client_ip(req) == "10.0.0.1"
