"""Tests for PocketDrop's HTTP API."""

import io
import os
import tempfile

import pytest

from pocketdrop.server import create_app


@pytest.fixture()
def app():
    tmp = tempfile.mkdtemp()
    app = create_app({
        "pin": "1234",
        "host": "192.168.1.50",
        "port": 8080,
        "data_dir": tmp,
    })
    app.config["TESTING"] = True
    yield app
    # clean up
    import shutil
    shutil.rmtree(tmp, ignore_errors=True)


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, pin="1234"):
    return client.post("/login", data={"pin": pin})


# ---- auth --------------------------------------------------------------

def test_root_redirects_to_login_when_unauthed(client):
    r = client.get("/")
    assert r.status_code == 200
    assert b"Sign in" in r.data


def test_wrong_pin_rejected(client):
    r = login(client, "9999")
    assert r.status_code == 401
    with client.session_transaction() as s:
        assert not s.get("authed")


def test_correct_pin_authenticates(client):
    r = login(client)
    assert r.status_code == 204
    with client.session_transaction() as s:
        assert s.get("authed") is True


def test_repeated_wrong_pins_are_blocked(client):
    for _ in range(5):
        assert login(client, "9999").status_code == 401
    r = login(client)  # even the right PIN has to wait now
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) > 0
    with client.session_transaction() as s:
        assert not s.get("authed")


def test_missing_pin_gives_a_random_one(tmp_path, monkeypatch):
    monkeypatch.delenv("POCKETDROP_PIN", raising=False)
    app = create_app({"pin": None, "data_dir": str(tmp_path)})
    pin = app.config["POCKETDROP_PIN"]
    assert len(pin) == 6 and pin.isdigit()
    assert login(app.test_client(), "None").status_code == 401


def test_pin_from_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("POCKETDROP_PIN", "7777")
    app = create_app({"pin": None, "data_dir": str(tmp_path)})
    assert app.config["POCKETDROP_PIN"] == "7777"


def test_authenticated_index(client):
    login(client)
    r = client.get("/")
    assert r.status_code == 200
    assert b"Shared clipboard" in r.data


def test_api_requires_auth(client):
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/files").status_code == 401
    assert client.get("/api/clipboard").status_code == 401
    assert client.post("/api/upload").status_code == 401


def test_logout_clears_session(client):
    login(client)
    assert client.post("/logout").status_code == 204
    assert client.get("/api/status").status_code == 401


# ---- clipboard ---------------------------------------------------------

def test_clipboard_roundtrip(client):
    login(client)
    r = client.put("/api/clipboard", json={"text": "hello world"})
    assert r.status_code == 200
    r = client.get("/api/clipboard")
    assert r.get_json()["text"] == "hello world"


def test_clipboard_supports_empty(client):
    login(client)
    client.put("/api/clipboard", json={"text": "abc"})
    client.put("/api/clipboard", json={"text": ""})
    assert client.get("/api/clipboard").get_json()["text"] == ""


# ---- files -------------------------------------------------------------

def test_file_upload_list_download_delete(client):
    login(client)
    # upload
    data = {"file": (io.BytesIO(b"fake-image-bytes"), "photo.png")}
    r = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert r.status_code == 201
    assert r.get_json()["name"] == "photo.png"

    # list
    files = client.get("/api/files").get_json()["files"]
    assert len(files) == 1
    assert files[0]["name"] == "photo.png"
    assert files[0]["size"] == len(b"fake-image-bytes")

    # download
    d = client.get("/api/files/photo.png")
    assert d.status_code == 200
    assert d.data == b"fake-image-bytes"

    # delete
    assert client.delete("/api/files/photo.png").status_code == 200
    assert client.get("/api/files").get_json()["files"] == []


def test_upload_sanitizes_path_traversal(client):
    login(client)
    data = {"file": (io.BytesIO(b"x"), "../../evil.txt")}
    r = client.post("/api/upload", data=data, content_type="multipart/form-data")
    assert r.status_code == 201
    assert r.get_json()["name"] == "evil.txt"
    # ensure not written outside upload dir
    files = client.get("/api/files").get_json()["files"]
    assert [f["name"] for f in files] == ["evil.txt"]


def test_download_missing_file_404(client):
    login(client)
    assert client.get("/api/files/nope.png").status_code == 404


def test_relative_data_dir_downloads(tmp_path, monkeypatch):
    """Regression: a RELATIVE data dir must still resolve upload+download to the
    same place (send_file resolves relative paths against the package root)."""
    monkeypatch.chdir(tmp_path)
    app = create_app({"pin": "1", "data_dir": "./data", "host": "h", "port": 1})
    app.config["TESTING"] = True
    c = app.test_client()
    c.post("/login", data={"pin": "1"})
    c.post("/api/upload", data={"file": (io.BytesIO(b"rel"), "a.txt")},
           content_type="multipart/form-data")
    d = c.get("/api/files/a.txt")
    assert d.status_code == 200
    assert d.data == b"rel"


# ---- status & qr -------------------------------------------------------

def test_status_reports_url_and_pin(client):
    login(client)
    s = client.get("/api/status").get_json()
    assert s["host"] == "192.168.1.50"
    assert s["port"] == 8080
    assert s["pin"] == "1234"
    assert s["url"] == "http://192.168.1.50:8080"


def test_qr_requires_auth(client):
    assert client.get("/qr.png").status_code == 401


def test_qr_returns_png(client):
    login(client)
    r = client.get("/qr.png")
    assert r.status_code == 200
    assert r.mimetype == "image/png"
    assert r.data[:8] == b"\x89PNG\r\n\x1a\n"  # PNG magic
