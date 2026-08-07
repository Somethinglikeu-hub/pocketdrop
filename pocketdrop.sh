#!/usr/bin/env bash
#
# pocketdrop.sh — PocketDrop manager: start / stop / restart / status / logs.
#
#   ./pocketdrop.sh              start in the foreground (default)
#   ./pocketdrop.sh start        start as a background daemon (survives terminal close)
#   ./pocketdrop.sh stop         stop the daemon
#   ./pocketdrop.sh restart      restart the daemon
#   ./pocketdrop.sh status       is it running? print URL
#   ./pocketdrop.sh logs         tail the daemon log
#
# Any extra flags (--port, --pin, --data) are forwarded to the server, e.g.:
#   ./pocketdrop.sh start --pin 4321 --port 8088
#
# Works on Termux (Android), macOS and Linux.
#
set -euo pipefail

cd "$(dirname "$0")"

PIDFILE=".pocketdrop.pid"
LOGFILE=".pocketdrop.log"
DEFAULT_PIN="${POCKETDROP_PIN:-2468}"

# ---- locate python -----------------------------------------------------
if [[ -x ".venv/bin/python" ]]; then
  PY=".venv/bin/python"
elif command -v python3 >/dev/null 2>&1; then
  PY="python3"
else
  PY="python"
fi

PYTHON="$(command -v "$PY" 2>/dev/null || echo "")"
if [[ -z "$PYTHON" ]]; then
  echo "❌ Python not found. On Termux run:  pkg install python"
  exit 1
fi

# ---- ensure dependencies ----------------------------------------------
if ! "$PYTHON" -c "import flask, qrcode" >/dev/null 2>&1; then
  echo "📦 Installing Python dependencies (first run)..."
  "$PYTHON" -m pip install --upgrade pip >/dev/null
  "$PYTHON" -m pip install -r requirements.txt
fi

# ---- helpers -----------------------------------------------------------
tail_small() {
  # Portable "last N lines" that avoids `tail`, which hangs when reading from
  # a pipe under some (uutils) coreutils builds.
  local FILE="$1" N="${2:-40}"
  awk -v n="$N" '{ a[NR]=$0 } END { s=(NR-n+1<1?1:NR-n+1); for(i=s;i<=NR;i++) print a[i] }' "$FILE"
}

is_running() {
  [[ -f "$PIDFILE" ]] && kill -0 "$(cat "$PIDFILE")" 2>/dev/null
}

cmd="$1"
if [[ -n "${cmd:-}" && "$cmd" != -* ]]; then
  shift
fi

case "${cmd:-run}" in
  start)
    if is_running; then
      echo "PocketDrop is already running (pid $(cat "$PIDFILE")). Restart it first with: ./pocketdrop.sh restart"
      exit 0
    fi
    nohup "$PYTHON" run.py "$@" >"$LOGFILE" 2>&1 &
    echo $! > "$PIDFILE"
    sleep 1
    if is_running; then
      echo "✅ PocketDrop started in the background (pid $(cat "$PIDFILE"))."
      echo "   Logs: $LOGFILE   ·   Stop: ./pocketdrop.sh stop"
    else
      echo "⚠️  PocketDrop failed to start — check the log:"; tail_small "$LOGFILE" 20 || true
      rm -f "$PIDFILE"
      exit 1
    fi
    ;;
  stop)
    if is_running; then
      kill "$(cat "$PIDFILE")" 2>/dev/null || true
      # give it a moment, then force if needed
      for _ in 1 2 3 4 5; do
        if ! is_running; then break; fi
        sleep 1
      done
      if is_running; then
        kill -9 "$(cat "$PIDFILE")" 2>/dev/null || true
      fi
      rm -f "$PIDFILE"
      echo "🛑 PocketDrop stopped."
    else
      rm -f "$PIDFILE"
      echo "PocketDrop is not running."
    fi
    ;;
  restart)
    "$0" stop
    exec "$0" start "$@"
    ;;
  status)
    if is_running; then
      PORT="8080"
      if [[ -f "$LOGFILE" ]]; then
        PORT="$(grep -oE 'http://127\.0\.0\.1:[0-9]+' "$LOGFILE" | sed 's/.*://' | awk 'END{print}')"
        [[ -z "$PORT" ]] && PORT="8080"
      fi
      IP="$(hostname -I 2>/dev/null | tr ' ' '\n' | awk '/^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$/ { print $1; exit }')"
      [[ -z "$IP" ]] && IP="127.0.0.1"
      echo "✅ PocketDrop is running (pid $(cat "$PIDFILE"))."
      echo "   LAN URL: http://$IP:$PORT"
      echo "   Or on this machine: http://localhost:$PORT"
      echo "   Stop: ./pocketdrop.sh stop   ·   Logs: ./pocketdrop.sh logs"
    else
      echo "❌ PocketDrop is not running. Start it with: ./pocketdrop.sh start"
    fi
    ;;
  logs)
    if [[ -f "$LOGFILE" ]]; then
      tail_small "$LOGFILE" 40
    else
      echo "No log yet — start with ./pocketdrop.sh start"
    fi
    ;;
  run|*)
    # foreground — forwards all flags to run.py
    exec "$PYTHON" run.py "$@"
    ;;
esac
