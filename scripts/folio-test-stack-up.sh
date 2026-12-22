#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "$SCRIPT_DIR/.." && pwd)"
STATE_DIR="$REPO_ROOT/.folio-test"
HOME_DIR="$STATE_DIR/home"
CONFIG_FILE="$HOME_DIR/.eureka/config.combined.yaml"
ENV_FILE="$STATE_DIR/test-stack.env"
VOLUME_MARKER="$STATE_DIR/owned-volumes"

source "$REPO_ROOT/dockerfiles/folio-test/versions.env"

SIDECAR_VERSION="${FOLIO_TEST_SIDECAR_VERSION:-4.0.2}"
FOLIO_TEST_BASE_URL="${FOLIO_TEST_BASE_URL:-http://localhost:8000}"
FOLIO_TEST_TENANT="${FOLIO_TEST_TENANT:-diku}"
FOLIO_TEST_USERNAME="${FOLIO_TEST_USERNAME:-diku_admin}"
FOLIO_TEST_PASSWORD="${FOLIO_TEST_PASSWORD:-admin}"
FOLIO_TEST_WAIT_SECONDS="${FOLIO_TEST_WAIT_SECONDS:-900}"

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

port_in_use() {
    (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null
}

wait_for_kong() {
    local attempts=$((FOLIO_TEST_WAIT_SECONDS / 5))
    local attempt
    for ((attempt = 1; attempt <= attempts; attempt++)); do
        if curl -fsS --max-time 5 "http://localhost:8001/status" >/dev/null 2>&1; then
            return 0
        fi
        sleep 5
    done
    return 1
}

wait_for_login() {
    local attempts=$((FOLIO_TEST_WAIT_SECONDS / 5))
    local attempt
    local payload
    payload=$(printf '{"username":"%s","password":"%s"}' "$FOLIO_TEST_USERNAME" "$FOLIO_TEST_PASSWORD")
    for ((attempt = 1; attempt <= attempts; attempt++)); do
        if curl -sS --max-time 10 -o /dev/null -w '%{http_code}' \
            -X POST "$FOLIO_TEST_BASE_URL/authn/login" \
            -H "x-okapi-tenant: $FOLIO_TEST_TENANT" \
            -H "Content-Type: application/json" \
            -d "$payload" | grep -qE '^(200|201)$'; then
            return 0
        fi
        sleep 5
    done
    return 1
}

write_env_file() {
    {
        printf 'export FOLIO_TEST_BASE_URL=%q\n' "$FOLIO_TEST_BASE_URL"
        printf 'export FOLIO_TEST_TENANT=%q\n' "$FOLIO_TEST_TENANT"
        printf 'export FOLIO_TEST_USERNAME=%q\n' "$FOLIO_TEST_USERNAME"
        printf 'export FOLIO_TEST_PASSWORD=%q\n' "$FOLIO_TEST_PASSWORD"
    } >"$ENV_FILE"
    chmod 600 "$ENV_FILE"
    cat "$ENV_FILE"
}

if [[ -z "${FOLIO_EUREKA_CLI:-}" ]]; then
    fail "FOLIO_EUREKA_CLI is not set"
fi
if [[ ! -x "$FOLIO_EUREKA_CLI" ]]; then
    fail "FOLIO_EUREKA_CLI is not executable: $FOLIO_EUREKA_CLI"
fi

mkdir -p "$STATE_DIR" "$HOME_DIR"

if our_stack_running; then
    if ! wait_for_kong; then
        fail "test FOLIO stack is running but Kong did not become healthy"
    fi
    if ! wait_for_login; then
        fail "test FOLIO stack is running but tenant login failed"
    fi
    write_env_file
    exit 0
fi

for port in 8000 8001 5433 8080 8200 9092 9200; do
    if port_in_use "$port"; then
        fail "port $port is already in use; stop the developer FOLIO stack or use a dedicated Docker daemon/context"
    fi
done

if docker volume inspect eureka_postgres_data >/dev/null 2>&1 && [[ ! -f "$VOLUME_MARKER" ]]; then
    fail "FOLIO volumes already exist (eureka_postgres_data). Use a dedicated Docker daemon/context so the test stack cannot reuse developer data."
fi

if [[ ! -f "$CONFIG_FILE" ]]; then
    HOME="$HOME_DIR" "$FOLIO_EUREKA_CLI" -p combined listSystem >/dev/null 2>&1 \
        || fail "failed to initialize eureka-cli configuration"
fi
if [[ ! -f "$CONFIG_FILE" ]]; then
    fail "eureka-cli did not create $CONFIG_FILE"
fi

if grep -q 'refs/heads/snapshot/platform-descriptor.json' "$CONFIG_FILE"; then
    sed -i.bak \
        "s#refs/heads/snapshot/platform-descriptor.json#refs/tags/${FOLIO_PLATFORM_LSP_TAG}/platform-descriptor.json#" \
        "$CONFIG_FILE"
fi
if ! grep -q "refs/tags/${FOLIO_PLATFORM_LSP_TAG}/platform-descriptor.json" "$CONFIG_FILE"; then
    fail "config.combined.yaml does not reference the pinned platform-lsp tag ${FOLIO_PLATFORM_LSP_TAG}"
fi
if grep -q 'deploy-ui: true' "$CONFIG_FILE"; then
    sed -i.bak 's/deploy-ui: true/deploy-ui: false/' "$CONFIG_FILE"
fi
if ! grep -q 'deploy-ui: false' "$CONFIG_FILE"; then
    fail "config.combined.yaml does not disable the UI for the backend-only test stack"
fi
if grep -q '^  gateway-hostname:' "$CONFIG_FILE"; then
    sed -i.bak 's/^  gateway-hostname:.*/  gateway-hostname: localhost/' "$CONFIG_FILE"
elif grep -q '^application:' "$CONFIG_FILE"; then
    sed -i.bak '/^application:/a\  gateway-hostname: localhost' "$CONFIG_FILE"
else
    fail "config.combined.yaml has no application section"
fi
if grep -q '^sidecar-module:' "$CONFIG_FILE"; then
    if ! sed -n '/^sidecar-module:/,/^[^[:space:]]/p' "$CONFIG_FILE" | grep -q '^  version:'; then
        sed -i.bak "/^sidecar-module:/a\\  version: ${SIDECAR_VERSION}" "$CONFIG_FILE"
    fi
fi
COMPOSE_FILE="$HOME_DIR/.eureka/misc/docker-compose.yaml"
if [[ -f "$COMPOSE_FILE" ]] && grep -q '^  minio:$' "$COMPOSE_FILE"; then
    sed -i.bak '/^  minio:$/,/^  ftp-server:$/{/^  ftp-server:$/!d;}' "$COMPOSE_FILE"
fi
if [[ -f "$COMPOSE_FILE" ]] && grep -q '"5432:5432"' "$COMPOSE_FILE"; then
    sed -i.bak 's/"5432:5432"/"5433:5432"/' "$COMPOSE_FILE"
fi
if [[ -f "$COMPOSE_FILE" ]] && ! grep -q '"5433:5432"' "$COMPOSE_FILE"; then
    fail "could not map FOLIO PostgreSQL host port to 5433"
fi

HOME="$HOME_DIR" "$FOLIO_EUREKA_CLI" -p combined deployApplication

if ! wait_for_kong; then
    fail "Kong did not become healthy within ${FOLIO_TEST_WAIT_SECONDS}s"
fi
if ! wait_for_login; then
    fail "FOLIO tenant login did not succeed within ${FOLIO_TEST_WAIT_SECONDS}s"
fi

touch "$VOLUME_MARKER"
if [[ -f "$HOME_DIR/.eureka/modules.json" ]]; then
    cp "$HOME_DIR/.eureka/modules.json" "$STATE_DIR/modules.resolved.json"
fi

write_env_file
