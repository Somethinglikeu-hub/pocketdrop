# 🛬 PocketDrop

A lightweight LAN web app for sharing **files** and **clipboard text** between
your phones and computers — no internet required, no accounts, no cloud.

Run it on one device (a phone via **Termux**, or any PC) and let every other
gadget on the same Wi-Fi connect by **scanning a QR code** and typing a **PIN**.

![stack](https://img.shields.io/badge/stack-Flask%20·%20SQLite-free-4f8cff) <sup>actually file-folder based</sup>

---

## Features

- **QR connection** — scan to jump straight to the log-in URL (PIN pre-filled).
- **PIN protection** — everyone on the network needs the PIN. A random one is
  printed at start unless you choose it, and five wrong tries block a device for a minute.
- **Shared clipboard** — paste text once, pull it on any device.
- **File manager** — upload, download, list and delete files with sizes/times.
- **Mobile-first UI** — clean dark interface that works great on a phone.
- **Standalone** — pure Python + Flask, runs on Termux, macOS and Linux.

---

## Quick start (Termux on Android)

```bash
# 1. install Python (first time only)
pkg update && pkg install python

# 2. fetch the project
git clone https://github.com/YOUR_USER/pocketdrop.git
cd pocketdrop

# 3. run — everything else is automatic
./pocketdrop.sh --pin 2468
```

The script installs dependencies on first run, figures out your Wi-Fi IP, and
starts the server:

```
  PocketDrop is running
  On this device : http://localhost:8080
  On the network : http://192.168.1.50:8080
  PIN            : 2468
  Scan /qr.png from any device on the same Wi-Fi to connect.
```

Now, on any other phone or computer on the same Wi-Fi:

1. Open a browser and go to the network URL **or** scan the QR (`http://IP:PORT/qr.png`).
2. Enter the PIN.
3. Push/pull files, paste clipboard text. Done.

> ⚠️ Keep your phone screen awake while the app runs. To stop, press `Ctrl+C`.

---

## Quick start (any computer)

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python run.py --pin 2468
# or, without a venv:
./pocketdrop.sh --pin 2468
```

---

## Usage

Without `--pin` or `POCKETDROP_PIN`, every start prints a new random PIN. To keep
the same one:

```bash
./pocketdrop.sh --pin 4321 --port 9000
```

Environment variables work too (`POCKETDROP_PIN`, `POCKETDROP_PORT`,
`POCKETDROP_DATA`). Uploads and the clipboard live in `./data/`.

### Endpoints (all require the logged-in session cookie)

| Method | Path                          | Description                     |
|--------|-------------------------------|---------------------------------|
| GET    | `/`                           | App (login or main page)        |
| POST   | `/login`                      | Log in with PIN                 |
| POST   | `/logout`                     | Log out                         |
| GET    | `/qr.png`                     | QR code pointing at the URL     |
| GET    | `/api/status`                 | Host, port, PIN, file count     |
| GET/PUT| `/api/clipboard`              | Read / write shared clipboard   |
| GET    | `/api/files`                  | List uploaded files             |
| POST   | `/api/upload`                 | Upload a file (multipart)       |
| GET    | `/api/files/<name>`           | Download a file                 |
| DELETE | `/api/files/<name>`           | Delete a file                   |

---

## Tests

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest -q
```

Covers auth, PIN handling, clipboard round-trip, file upload/list/download/
delete, path-traversal sanitization, and QR generation.

---

## Security notes

- PocketDrop is for **trusted home/office networks only** (no TLS, plain HTTP).
- The PIN protects casual access but traffic is not encrypted — don't share
  secrets over it on untrusted Wi-Fi.
- Uploads are capped at 200 MB each; filenames are sanitized against
  directory traversal.

---

## Project layout

```
pocketdrop/
  pocketdrop/
    server.py     # Flask app + all routes
    storage.py    # uploads + clipboard storage
    auth.py       # constant-time PIN check
    net.py        # LAN IP + URL helpers
    static/       # style.css, app.js
    templates/    # login.html, index.html
  run.py          # CLI entrypoint
  pocketdrop.sh   # one-command starter (Termux/macOS/Linux)
  tests/          # pytest suite
  requirements*.txt
  README.md
```

---

## License

MIT — use it, fork it, share it.
