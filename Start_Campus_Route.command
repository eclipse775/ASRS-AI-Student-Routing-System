#!/bin/bash
cd "$(dirname "$0")" || exit 1
if ! command -v python3 >/dev/null; then
  echo 'Python 3.11 or newer is required.'
  read -r -p 'Press Enter to close.'
  exit 1
fi
if /usr/bin/curl --silent --fail --max-time 1 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
  echo 'Stop the previous Campus Route instance before starting this update.'
  read -r -p 'Press Enter to close.'
  exit 1
fi
python3 run.py --demo --ai local &
server_pid=$!
trap 'kill "$server_pid" 2>/dev/null || true' EXIT
trap 'exit 0' INT TERM
for i in {1..60}; do
  if ! kill -0 "$server_pid" 2>/dev/null; then break; fi
  if /usr/bin/curl --silent --fail --max-time 1 http://127.0.0.1:8000/api/health >/dev/null 2>&1; then
    /usr/bin/open http://127.0.0.1:8000
    break
  fi
  sleep 1
done
wait "$server_pid"
