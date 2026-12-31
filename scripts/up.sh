#!/bin/bash
# Start the sandbox VM and a local Ollama server (no login items, no brew services).
set -euo pipefail
source "$(dirname "$0")/env.sh"
mkdir -p "$COLIMA_HOME" "$DOCKER_CONFIG" "$OLLAMA_MODELS"
[ -f "$DOCKER_CONFIG/config.json" ] || printf '{"cliPluginsExtraDirs":["%s/lib/docker/cli-plugins"]}\n' "$(brew --prefix)" > "$DOCKER_CONFIG/config.json"
colima status codeforge >/dev/null 2>&1 || colima start codeforge --runtime docker --vm-type vz \
  --cpu "${CODEFORGE_CPUS:-8}" --memory "${CODEFORGE_MEMORY_GB:-16}" --disk 80 --mount none
if ! curl -sf "http://$OLLAMA_HOST/api/version" >/dev/null; then
  nohup ollama serve >"$CODEFORGE_HOME/ollama.log" 2>&1 &
  echo $! > "$CODEFORGE_HOME/ollama.pid"
fi
echo "up"
