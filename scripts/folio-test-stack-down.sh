#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
STATE_DIR="$REPO_ROOT/.folio-test"
HOME_DIR="$STATE_DIR/home"
ENV_FILE="$STATE_DIR/test-stack.env"
VOLUME_MARKER="$STATE_DIR/owned-volumes"

fail() {
    echo "error: $*" >&2
    exit 1
}

our_stack_running() {
    local misc_dir="$HOME_DIR/.eureka/misc"
    if command -v cygpath >/dev/null 2>&1; then
        misc_dir="$(cygpath -w "$misc_dir")"
    fi
    docker ps \
        --filter "label=com.docker.compose.project=eureka" \
        --filter "label=com.docker.compose.project.working_dir=$misc_dir" \
        --format '{{.Names}}' | grep -q .
}

volumes=false
for arg in "$@"; do
    case "$arg" in
        --volumes)
            volumes=true
            ;;
        *)
            fail "unknown argument: $arg (only --volumes is supported)"
            ;;
    esac
done

if ! our_stack_running; then
    echo "No FOLIO test stack is running."
    exit 0
fi

if [[ -z "${FOLIO_EUREKA_CLI:-}" ]]; then
    fail "FOLIO_EUREKA_CLI is not set"
fi
if [[ ! -x "$FOLIO_EUREKA_CLI" ]]; then
    fail "FOLIO_EUREKA_CLI is not executable: $FOLIO_EUREKA_CLI"
fi

if [[ "$volumes" == true ]]; then
    HOME="$HOME_DIR" "$FOLIO_EUREKA_CLI" -p combined undeployApplication
    rm -f "$ENV_FILE" "$STATE_DIR/modules.resolved.json" "$VOLUME_MARKER"
else
    HOME="$HOME_DIR" "$FOLIO_EUREKA_CLI" -p combined undeployApplication -k
fi
