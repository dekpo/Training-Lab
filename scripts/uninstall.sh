#!/bin/bash
# Remove everything installed for this project. Dry run unless --yes.
# Keeps: your project files (code, datasets) and the pre-existing ~/.ollama folder.
set -uo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
root="$(dirname "$here")"
source "$here/env.sh"
apply=0; [ "${1:-}" = "--yes" ] && apply=1
run() { if [ $apply = 1 ]; then echo "+ $*"; "$@"; else echo "would run: $*"; fi; }

# Refuse to delete an unexpected directory.
case "$CODEFORGE_HOME" in */.codeforge) ;; *) echo "refusing: CODEFORGE_HOME=$CODEFORGE_HOME" >&2; exit 1;; esac

run "$here/down.sh"
command -v colima >/dev/null && run colima delete codeforge --data --force
formulae=()
while read -r f; do [ -n "$f" ] && brew list --formula "$f" >/dev/null 2>&1 && formulae+=("$f"); done < "$root/.install/brew-formulae.added"
# brew refuses to remove a formula that something else now depends on; that is intended.
[ ${#formulae[@]} -gt 0 ] && run brew uninstall "${formulae[@]}"
run rm -rf "$CODEFORGE_HOME"
# These caches did not exist before this project was set up.
run rm -rf "$HOME/Library/Caches/colima" "$HOME/Library/Caches/lima"
run rm -rf "$root/.venv"
[ $apply = 1 ] || echo "Dry run. Re-run with --yes to uninstall."
