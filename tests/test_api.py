import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import website.app as web


@pytest.fixture()
def client(monkeypatch):
    calls = []

    def fake_chat(message, history=None, last_intent=None, report=None):
        calls.append({"message": message, "history": history, "last_intent": last_intent, "report": report})
        return {"response": f"echo: {message}", "intent": "report" if report else "general"}

    monkeypatch.setattr(web, "chat", fake_chat)
    c = TestClient(web.app)
    c.calls = calls
    return c


def register_and_login(client, name):
    client.post("/api/register", json={"username": name, "email": f"{name}@x.io", "password": "secret123"})
    return client.post("/api/login", json={"username": name, "password": "secret123"}).json()["token"]


def test_guest_chat_is_not_stored_under_a_real_user(client):
    token = register_and_login(client, "alice")
    client.post("/api/chat", json={"message": "guest private question"})
    history = client.get("/api/history", params={"token": token}).json()["history"]
    assert all("guest private question" not in h["message"] for h in history)


def test_guest_history_from_browser_is_used(client):
    client.post("/api/chat", json={"message": "tell me more",
                                   "history": [{"message": "what is asthma", "response": "Asthma is...",
                                                "intent": "research"}]})
    call = client.calls[-1]
    assert call["history"][0]["message"] == "what is asthma"
    assert call["last_intent"] == "research"


def test_logged_in_history_and_intent_saved(client):
    token = register_and_login(client, "bob")
    r = client.post("/api/chat", json={"message": "hello", "token": token}).json()
    assert r["status"] == "ok"
    history = client.get("/api/history", params={"token": token}).json()["history"]
    assert history[-1]["message"] == "hello" and history[-1]["intent"] == "general"


def test_upload_reaches_report_agent_and_path_is_safe(client):
    token = register_and_login(client, "carol")
    files = {"file": ("../../evil name.txt", b"Glucose Fasting 130 mg/dL", "text/plain")}
    r = client.post("/api/chat-upload", data={"message": "is this normal?", "token": token}, files=files).json()
    assert r["intent"] == "report"
    report = client.calls[-1]["report"]
    assert report["vitals"]["glucose"] == "130 mg/dL"

    stored = list(Path(os.environ["UPLOAD_DIR"]).rglob("*evil_name.txt"))
    assert stored and all(Path(os.environ["UPLOAD_DIR"]) in p.parents for p in stored)

    # A follow-up question about the report gets it as context again
    client.post("/api/chat", json={"message": "which values are abnormal in my report?", "token": token})
    assert client.calls[-1]["report"]["vitals"]["glucose"] == "130 mg/dL"


def test_guest_upload_is_not_kept(client):
    files = {"file": ("labs.txt", b"Hemoglobin 10.1 g/dL", "text/plain")}
    r = client.post("/api/chat-upload", data={"message": ""}, files=files).json()
    assert r["status"] == "ok"
    assert not list((Path(os.environ["UPLOAD_DIR"]) / "guest").glob("*"))


def test_unsupported_upload_rejected(client):
    files = {"file": ("script.exe", b"MZ....", "application/octet-stream")}
    r = client.post("/api/chat-upload", data={"message": "hi"}, files=files)
    assert r.status_code == 400


def test_protected_endpoints_require_login(client):
    assert client.get("/api/history", params={"token": "bad"}).status_code == 401
    assert client.get("/api/reports", params={"token": "bad"}).status_code == 401


def test_home_page_renders(client):
    r = client.get("/")
    assert r.status_code == 200 and "script.js?v=" in r.text
