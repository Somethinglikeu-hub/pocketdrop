"""Flask application factory and routes for PocketDrop."""

import io
import os
import secrets

from flask import (
    Flask,
    abort,
    jsonify,
    render_template,
    request,
    send_file,
    session,
)

from .auth import AttemptLimiter, check_pin, generate_pin
from .net import base_url, get_lan_ip
from .storage import Storage

MAX_UPLOAD_MB = 200
MAX_CLIPBOARD_CHARS = 500_000


def create_app(config=None):
    config = config or {}
    # Resolve data dir to an absolute path early so relative values like
    # "./data" don't end up resolved against Flask's package root by send_file().
    data_dir = os.path.abspath(config.get("data_dir", os.environ.get("POCKETDROP_DATA", "./data")))
    # run.py passes pin=None when --pin is missing, so fall through on empty values.
    pin = config.get("pin") or os.environ.get("POCKETDROP_PIN") or generate_pin()
    secret_key = config.get("secret_key", os.environ.get("POCKETDROP_SECRET", secrets.token_hex(16)))

    app = Flask(__name__)
    app.secret_key = secret_key
    app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
    app.config["POCKETDROP_PIN"] = str(pin)
    app.config["POCKETDROP_HOST"] = config.get("host", get_lan_ip())
    app.config["POCKETDROP_PORT"] = config.get("port", int(os.environ.get("POCKETDROP_PORT", "8080")))

    storage = Storage(data_dir)
    storage_ref = {"storage": storage}  # dict so tests can swap storage if needed
    limiter = AttemptLimiter()

    def is_authed():
        return session.get("authed") is True

    # -- auth -------------------------------------------------------------
    @app.get("/")
    def index():
        if not is_authed():
            return render_template("login.html")
        return render_template("index.html")

    @app.post("/login")
    def login():
        pin = request.form.get("pin", "")
        wants_json = "json" in request.headers.get("Accept", "")
        address = request.remote_addr or ""
        wait = limiter.retry_after(address)
        if wait:
            headers = {"Retry-After": str(wait)}
            if wants_json:
                return jsonify(ok=False, error="too_many_attempts"), 429, headers
            message = f"Too many wrong PINs. Try again in {wait} seconds."
            return render_template("login.html", error=message), 429, headers
        if check_pin(pin, app.config["POCKETDROP_PIN"]):
            limiter.reset(address)
            session["authed"] = True
            if wants_json:
                return jsonify(ok=True)
            return "", 204
        limiter.record_failure(address)
        if wants_json:
            return jsonify(ok=False, error="wrong_pin"), 401
        return render_template("login.html", error="Wrong PIN"), 401

    @app.post("/logout")
    def logout():
        session.pop("authed", None)
        return "", 204

    # -- status -----------------------------------------------------------
    @app.get("/api/status")
    def status():
        if not is_authed():
            abort(401)
        return jsonify({
            "url": base_url(app.config["POCKETDROP_HOST"], app.config["POCKETDROP_PORT"]),
            "host": app.config["POCKETDROP_HOST"],
            "port": app.config["POCKETDROP_PORT"],
            "version": "1.0.0",
            "pin": app.config["POCKETDROP_PIN"],
            "count": len(storage_ref["storage"].list_files()),
        })

    # -- clipboard --------------------------------------------------------
    @app.get("/api/clipboard")
    def get_clipboard():
        if not is_authed():
            abort(401)
        return jsonify({"text": storage_ref["storage"].get_clipboard()})

    @app.put("/api/clipboard")
    def put_clipboard():
        if not is_authed():
            abort(401)
        data = request.get_json(silent=True) or {}
        text = str(data.get("text", ""))
        if len(text) > MAX_CLIPBOARD_CHARS:
            abort(413, "clipboard too large")
        storage_ref["storage"].set_clipboard(text)
        return jsonify({"ok": True})

    # -- files ------------------------------------------------------------
    @app.get("/api/files")
    def list_files():
        if not is_authed():
            abort(401)
        return jsonify({"files": storage_ref["storage"].list_files()})

    @app.post("/api/upload")
    def upload():
        if not is_authed():
            abort(401)
        if "file" not in request.files:
            abort(400, "no file in request")
        up = request.files["file"]
        try:
            name = storage_ref["storage"].save_upload(up.filename or "unnamed", up.stream)
        except ValueError:
            abort(400, "invalid filename")
        return jsonify({"ok": True, "name": name}), 201

    @app.get("/api/files/<path:filename>")
    def download(filename):
        if not is_authed():
            abort(401)
        path = storage_ref["storage"].path_for(filename)
        if not path:
            abort(404)
        return send_file(path, as_attachment=True, download_name=os.path.basename(filename))

    @app.delete("/api/files/<path:filename>")
    def delete(filename):
        if not is_authed():
            abort(401)
        if storage_ref["storage"].delete(filename):
            return jsonify({"ok": True})
        abort(404)

    # -- QR ---------------------------------------------------------------
    @app.get("/qr.png")
    def qr():
        if not is_authed():
            abort(401)
        host = app.config["POCKETDROP_HOST"]
        port = app.config["POCKETDROP_PORT"]
        url = f"{base_url(host, port)}?pin={app.config['POCKETDROP_PIN']}"
        try:
            import qrcode
            img = qrcode.make(url)
        except ImportError:  # pragma: no cover - qrcode is a core dependency
            abort(500, "qrcode not installed")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        buf.seek(0)
        return send_file(buf, mimetype="image/png")

    # -- errors -----------------------------------------------------------
    @app.errorhandler(401)
    def unauthorized(_e):
        return jsonify(error="unauthorized"), 401

    @app.errorhandler(403)
    def forbidden(_e):
        return jsonify(error="forbidden"), 403

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify(error="not_found"), 404

    @app.errorhandler(413)
    def too_large(_e):
        return jsonify(error="too_large"), 413

    @app.errorhandler(400)
    def bad_request(_e):
        return jsonify(error="bad_request"), 400

    @app.errorhandler(500)
    def internal(_e):
        return jsonify(error="internal_error"), 500

    return app
