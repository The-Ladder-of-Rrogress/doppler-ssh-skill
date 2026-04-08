#!/bin/bash
set -e

usage() {
    cat <<EOF
Usage: $(basename "$0") [OPTIONS]

Setup script for doppler-ssh-skill.

OPTIONS:
    -h, --help              Show this help message
    -v, --verbose           Enable verbose output
    -e, --env ENV           Environment to use (default: dev)
    -p, --path PATH         Install path (default: ~/.doppler-ssh)
    --skip-deps             Skip dependency installation
    --skip-config          Skip configuration setup

EXAMPLES:
    $(basename "$0")
    $(basename "$0" -e prod -p /opt/doppler-ssh
    $(basename "$0" --skip-deps
EOF
    exit "${1:-0}"
}

VERBOSE=false
ENV="dev"
INSTALL_PATH="$HOME/.doppler-ssh"
SKIP_DEPS=false
SKIP_CONFIG=false

while [[ $# -gt 0 ]]; do
    case "$1" in
        -h|--help)
            usage 0
            ;;
        -v|--verbose)
            VERBOSE=true
            shift
            ;;
        -e|--env)
            ENV="$2"
            shift 2
            ;;
        -p|--path)
            INSTALL_PATH="$2"
            shift 2
            ;;
        --skip-deps)
            SKIP_DEPS=true
            shift
            ;;
        --skip-config)
            SKIP_CONFIG=true
            shift
            ;;
        *)
            echo "Unknown option: $1" >&2
            usage 1
            ;;
    esac
done

log() {
    echo "[$(date +'%Y-%m-%d %H:%M:%S')] $*"
}

error() {
    echo "[ERROR] $*" >&2
    exit 1
}

log "Starting setup for doppler-ssh-skill..."
log "Environment: $ENV"
log "Install path: $INSTALL_PATH"

if [[ "$VERBOSE" == "true" ]]; then
    set -x
fi

if [[ "$SKIP_DEPS" == "false" ]]; then
    log "Installing dependencies..."

    if ! command -v python3 &> /dev/null; then
        error "Python 3 is required but not installed"
    fi

    if ! command -v pip3 &> /dev/null; then
        error "pip3 is required but not installed"
    fi

    PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
    log "Using Python version: $PYTHON_VERSION"

    PIP_VERSION=$(pip3 --version 2>&1 | awk '{print $2}')
    log "Using pip version: $PIP_VERSION"

    pip3 install -q doppler-cli requests pyyaml cryptography keyring
    log "Dependencies installed successfully"
fi

if [[ "$SKIP_CONFIG" == "false" ]]; then
    log "Setting up configuration..."

    mkdir -p "$INSTALL_PATH"
    mkdir -p "$INSTALL_PATH/config"
    mkdir -p "$INSTALL_PATH/keys"

    CONFIG_FILE="$INSTALL_PATH/config/settings.yaml"
    if [[ ! -f "$CONFIG_FILE" ]]; then
        cat > "$CONFIG_FILE" <<EOF
environment: $ENV
ssh:
  default_key: ~/.ssh/id_rsa
  known_hosts: ~/.ssh/known_hosts
doppler:
  project: doppler-ssh-skill
  config: secrets
EOF
        log "Created configuration file at $CONFIG_FILE"
    else
        log "Configuration file already exists at $CONFIG_FILE"
    fi

    log "Configuration setup complete"
fi

log "Setup completed successfully!"
log "Run 'doppler-ssh --help' to get started"

exit 0
