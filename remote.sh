#!/bin/bash

# ETAPA 2.1: Remote SSH Helper
# ============================
# This script helps manage remote compilation and testing via SSH

set -e

# Configuration
SCRIPT_NAME=$(basename "$0")
ENV_FILE=".env"
ENV_EXAMPLE=".env.example"

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# Helper functions
print_error() {
    echo -e "${RED}✗ $1${NC}" >&2
}

print_success() {
    echo -e "${GREEN}✓ $1${NC}"
}

print_info() {
    echo -e "${CYAN}• $1${NC}"
}

print_warning() {
    echo -e "${YELLOW}⚠ $1${NC}"
}

usage() {
    cat << EOF
Usage: $SCRIPT_NAME <command> [options]

Commands:
  setup              Initialize .env file from .env.example
  status             Check SSH connection and remote environment
  build [opts]       Compile on remote server (pass -h for build options)
  test               Run compiled tests on remote server
  pull-results       Download results from remote server
  push-code          Upload local code to remote server
  ssh                Open interactive SSH shell on remote server
  info               Display current configuration

Options:
  -h, --help         Display this help message
  -v, --verbose      Verbose output

Examples:
  $SCRIPT_NAME setup
  $SCRIPT_NAME status
  $SCRIPT_NAME build -c -j 18
  $SCRIPT_NAME test
  $SCRIPT_NAME pull-results

EOF
    exit 0
}

# Check if .env exists and load it
load_env() {
    if [ ! -f "$ENV_FILE" ]; then
        print_warning "$ENV_FILE not found"
        print_info "Creating from $ENV_EXAMPLE..."
        if [ -f "$ENV_EXAMPLE" ]; then
            cp "$ENV_EXAMPLE" "$ENV_FILE"
            print_success "$ENV_FILE created from $ENV_EXAMPLE"
            print_info "Edit $ENV_FILE with your credentials"
        else
            print_error "$ENV_EXAMPLE not found"
            exit 1
        fi
    fi
    
    # Load environment variables (safe for SSH credentials)
    set -a
    source "$ENV_FILE"
    set +a
    
    # Verify required variables
    if [ -z "$SSH_IP" ] || [ -z "$SSH_USER" ] || [ -z "$REMOTE_PROJECT_PATH" ]; then
        print_error "Missing required variables in $ENV_FILE"
        print_info "Required: SSH_IP, SSH_USER, REMOTE_PROJECT_PATH"
        exit 1
    fi
}

# Setup .env file
cmd_setup() {
    if [ -f "$ENV_FILE" ]; then
        print_warning "$ENV_FILE already exists"
        read -p "Overwrite? (y/N) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
    
    cp "$ENV_EXAMPLE" "$ENV_FILE"
    print_success "$ENV_FILE created"
    print_info "Please edit $ENV_FILE with your SSH credentials"
    print_info "Do NOT commit $ENV_FILE to git (already in .gitignore)"
}

# Check SSH status
cmd_status() {
    load_env
    
    echo ""
    print_info "SSH Configuration:"
    echo "  SSH_IP:               $SSH_IP"
    echo "  SSH_USER:             $SSH_USER"
    echo "  REMOTE_PROJECT_PATH:  $REMOTE_PROJECT_PATH"
    echo ""
    
    print_info "Testing SSH connection..."
    if ssh -o ConnectTimeout=5 "${SSH_USER}@${SSH_IP}" "echo 'SSH connection OK'" 2>/dev/null; then
        print_success "SSH connection successful"
        
        print_info "Checking remote environment..."
        ssh "${SSH_USER}@${SSH_IP}" "cat << 'REMOTE_SCRIPT'
            echo 'Remote System Information:'
            echo '  Hostname: '\$(hostname)
            echo '  Kernel:   '\$(uname -s)
            echo '  Compiler: '\$(g++ --version 2>/dev/null | head -n1 || echo 'g++ not found')
            echo '  CMake:    '\$(cmake --version 2>/dev/null | head -n1 || echo 'CMake not found')
            echo '  CPU Cores: '\$(nproc 2>/dev/null || echo 'Unknown')
            echo '  RAM:      '\$(free -h 2>/dev/null | grep Mem | awk '{print $2}' || echo 'Unknown')
REMOTE_SCRIPT" 2>/dev/null
    else
        print_error "SSH connection failed"
        print_info "Check SSH_IP, SSH_USER, and SSH keys configuration"
        exit 1
    fi
}

# Build on remote
cmd_build() {
    load_env
    
    print_info "Building on remote server..."
    ssh "${SSH_USER}@${SSH_IP}" "cd '${REMOTE_PROJECT_PATH}' && bash build.sh $*"
}

# Test on remote
cmd_test() {
    load_env
    
    print_info "Running tests on remote server..."
    ssh "${SSH_USER}@${SSH_IP}" "cd '${REMOTE_PROJECT_PATH}' && bash build.sh --test"
}

# Pull results
cmd_pull_results() {
    load_env
    
    LOCAL_RESULTS="./remote_results_$(date +%Y%m%d_%H%M%S)"
    mkdir -p "$LOCAL_RESULTS"
    
    print_info "Downloading results from remote server..."
    if scp -r "${SSH_USER}@${SSH_IP}:${REMOTE_PROJECT_PATH}/build/results/*" "$LOCAL_RESULTS/" 2>/dev/null; then
        print_success "Results downloaded to: $LOCAL_RESULTS"
    else
        print_warning "Could not download results (remote directory may be empty)"
    fi
}

# Push code
cmd_push_code() {
    load_env
    
    print_info "Uploading code to remote server..."
    
    # Exclude build directory and .env
    rsync -avz \
        --exclude='build/' \
        --exclude='.env' \
        --exclude='.git/' \
        --exclude='*.o' \
        --exclude='*.a' \
        ./ "${SSH_USER}@${SSH_IP}:${REMOTE_PROJECT_PATH}/"
    
    print_success "Code uploaded successfully"
}

# SSH shell
cmd_ssh() {
    load_env
    
    print_info "Opening SSH connection to ${SSH_USER}@${SSH_IP}..."
    print_info "Remote project path: ${REMOTE_PROJECT_PATH}"
    echo ""
    
    ssh -t "${SSH_USER}@${SSH_IP}" "cd '${REMOTE_PROJECT_PATH}' && bash"
}

# Display info
cmd_info() {
    load_env
    
    echo ""
    echo "ETAPA 2.1: Remote SSH Configuration"
    echo "===================================="
    echo ""
    echo "SSH Configuration:"
    echo "  IP:       $SSH_IP"
    echo "  User:     $SSH_USER"
    echo "  Remote:   $REMOTE_PROJECT_PATH"
    echo ""
    echo "Compiler Configuration:"
    echo "  Primary:  ${CXX_DEFAULT:-g++}"
    echo "  GCC:      $CXX_GCC"
    echo "  ICPX:     $CXX_ICPX"
    echo ""
    echo "OpenMP Configuration (future):"
    echo "  Threads:  $OMP_THREADS"
    echo "  Binding:  $OMP_PROC_BIND"
    echo "  Places:   $OMP_PLACES"
    echo ""
}

# Main script
if [ $# -eq 0 ]; then
    usage
fi

COMMAND=$1
shift

case "$COMMAND" in
    setup)
        cmd_setup
        ;;
    status)
        cmd_status
        ;;
    build)
        cmd_build "$@"
        ;;
    test)
        cmd_test
        ;;
    pull-results|pull)
        cmd_pull_results
        ;;
    push-code|push)
        cmd_push_code
        ;;
    ssh|remote)
        cmd_ssh
        ;;
    info|config)
        cmd_info
        ;;
    -h|--help|help)
        usage
        ;;
    *)
        print_error "Unknown command: $COMMAND"
        usage
        ;;
esac

exit 0
