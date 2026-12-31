# Source this. All runtime state (VM, images, models) lives under CODEFORGE_HOME.
export CODEFORGE_HOME="${CODEFORGE_HOME:-$HOME/.codeforge}"
export COLIMA_HOME="$CODEFORGE_HOME/colima"
export DOCKER_CONFIG="$CODEFORGE_HOME/docker"
export DOCKER_HOST="unix://$COLIMA_HOME/codeforge/docker.sock"
export OLLAMA_MODELS="$CODEFORGE_HOME/models"
export OLLAMA_HOST="127.0.0.1:11434"
export OLLAMA_NUM_PARALLEL="${OLLAMA_NUM_PARALLEL:-4}"
