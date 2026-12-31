#!/bin/bash
# Stop only what up.sh started.
set -uo pipefail
source "$(dirname "$0")/env.sh"
colima stop codeforge 2>/dev/null
pidfile="$CODEFORGE_HOME/ollama.pid"
if [ -f "$pidfile" ]; then
  pid="$(cat "$pidfile")"
  ps -p "$pid" -o command= 2>/dev/null | grep -q "ollama serve" && kill "$pid"
  rm -f "$pidfile"
fi
echo "down"
