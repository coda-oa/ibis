#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

"$SCRIPT_DIR/folio-test-stack-down.sh" --volumes
"$SCRIPT_DIR/folio-test-stack-up.sh"
