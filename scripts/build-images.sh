#!/bin/bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
source "$here/env.sh"
for name in ${@:-python node php postgres shell}; do
  echo "== $name"; docker build -q -t "codeforge/$name:1" "$here/../docker/$name"
done
