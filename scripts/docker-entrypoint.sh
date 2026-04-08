#!/bin/sh
set -e

usage() {
    cat <<EOF
Usage: docker-entrypoint.sh [COMMAND] [OPTIONS]

Docker entrypoint script for doppler-ssh-skill container.

COMMANDS:
    run         Run the SSH agent with Doppler secrets (default)
    validate    Run validation checks
    setup       Run initial setup
    shell       Start interactive shell

OPTIONS:
    -h, --help          Show this help message
    -v, --verbose       Enable verbose output
    -e, --env ENV       Environment (default: from DOPPLER_ENV or 'prod')

ENVIRONMENT VARIABLES:
    DOPPLER_PROJECT         Doppler project name
    DOPPLER_CONFIG          Doppler config name (default: secrets)
    DOPPLER_ENV             Environment name (default: prod)
    DOPPLER_TOKEN           Doppler service token
    SSH_AUTH_SOCK           SSH agent socket path

EXAMPLES:
    docker-entrypoint.sh run
    docker-entrypoint.sh validate
    docker-entrypoint.sh run -v
    docker-entrypoint.sh shell

EOF
    exit "${1:-0}"
}

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $*"
}

error() {
    echo "[ERROR] $*" >&2
    exit 1
}

check_deps() {
    log "Checking dependencies..."

    if ! command -v doppler >/dev/null 2>&1; then
        error "doppler CLI is required but not installed"
    fi

    if ! command -v ssh-agent >/dev/null 2>&1; then
        error "ssh-agent is required but not installed"
    fi

    if [ -z "$DOPPLER_TOKEN" ] && [ -z "$DOPPLER_SERVICE_TOKEN" ]; then
        if [ -z "$DOPPLER_PROJECT" ]; then
            error "DOPPLER_PROJECT or DOPPLER_TOKEN is required"
        fi
    fi

    log "Dependencies check passed"
}

setup_ssh_agent() {
    log "Setting up SSH agent..."

    if [ -n "$SSH_AUTH_SOCK" ]; then
        export SSH_AUTH_SOCK
        log "Using existing SSH_AUTH_SOCK: $SSH_AUTH_SOCK"
    else
        eval "$(ssh-agent -s)" >/dev/null 2>&1
        log "Started new SSH agent (PID: $SSH_AGENT_PID)"
    fi

    export SSH_AUTH_SOCK
    export SSH_AGENT_PID
}

load_doppler_secrets() {
    log "Loading Doppler secrets..."

    if [ -n "$DOPPLER_TOKEN" ]; then
        export DOPPLER_SERVICE_TOKEN="$DOPPLER_TOKEN"
    fi

    DOPPLER_PROJECT_NAME="${DOPPLER_PROJECT:-doppler-ssh-skill}"
    DOPPLER_CONFIG_NAME="${DOPPLER_CONFIG:-secrets}"
    DOPPLER_ENV_NAME="${DOPPLER_ENV:-prod}"

    log "Project: $DOPPLER_PROJECT_NAME, Config: $DOPPLER_CONFIG_NAME, Env: $DOPPLER_ENV_NAME"

    SECRETS_FILE="/tmp/doppler_secrets_$$.env"
    
    if ! doppler secrets download \
        --project "$DOPPLER_PROJECT_NAME" \
        --config "$DOPPLER_CONFIG_NAME" \
        --format env \
        --out "$SECRETS_FILE" 2>/dev/null; then
        error "Failed to download secrets from Doppler"
    fi

    log "Loaded secrets from Doppler"

    set -a
    . "$SECRETS_FILE"
    set +a

    rm -f "$SECRETS_FILE"

    log "Secrets loaded into environment"
}

run_ssh() {
    check_deps
    setup_ssh_agent
    load_doppler_secrets

    log "Starting doppler-ssh..."

    exec python3 -m doppler_ssh "$@"
}

run_validate() {
    log "Running validation..."

    SCRIPT_DIR="$(dirname "$0")"
    VALIDATE_SCRIPT="$SCRIPT_DIR/validate-install.py"

    if [ -f "$VALIDATE_SCRIPT" ]; then
        exec python3 "$VALIDATE_SCRIPT" "$@"
    else
        error "validate-install.py not found"
    fi
}

run_setup() {
    log "Running setup..."

    check_deps

    SCRIPT_DIR="$(dirname "$0")"
    SETUP_SCRIPT="$SCRIPT_DIR/setup.sh"

    if [ -f "$SETUP_SCRIPT" ]; then
        exec bash "$SETUP_SCRIPT" "$@"
    else
        error "setup.sh not found"
    fi
}

run_shell() {
    log "Starting interactive shell..."
    exec /bin/sh "$@"
}

VERBOSE=false
COMMAND="run"

while [ $# -gt 0 ]; do
    case "$1" in
        -h|--help)
            usage 0
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -e|--env)
            export DOPPLER_ENV="$2"
            shift 2
            ;;
        run|validate|setup|shell)
            COMMAND="$1"
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage 1
            ;;
    esac
done

if [ "$VERBOSE" = "true" ]; then
    set -x
fi

case "$COMMAND" in
    run)
        run_ssh "$@"
        ;;
    validate)
        run_validate "$@"
        ;;
    setup)
        run_setup "$@"
        ;;
    shell)
        run_shell "$@"
        ;;
esac
