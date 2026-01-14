#!/bin/bash
# Deployment script for Optimized NLP MCP Server

set -e

echo "🚀 Optimized NLP Server Deployment Script"
echo "=========================================="

# Configuration
SERVER_NAME="optimized-nlp-server"
INSTALL_DIR="${HOME}/.nlp-server"
VENV_DIR="${INSTALL_DIR}/venv"
SRC_DIR="$(pwd)/src"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[✓]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[!]${NC} $1"
}

print_error() {
    echo -e "${RED}[✗]${NC} $1"
}

# Check Python version
check_python() {
    echo "Checking Python version..."
    if command -v python3 &> /dev/null; then
        PYTHON_VERSION=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
        print_status "Python ${PYTHON_VERSION} found"
    else
        print_error "Python 3 not found. Please install Python 3.10 or higher."
        exit 1
    fi
}

# Create installation directory
create_dirs() {
    echo "Creating installation directories..."
    mkdir -p "${INSTALL_DIR}"
    mkdir -p "${INSTALL_DIR}/logs"
    print_status "Created ${INSTALL_DIR}"
}

# Setup virtual environment
setup_venv() {
    echo "Setting up virtual environment..."
    if [ ! -d "${VENV_DIR}" ]; then
        python3 -m venv "${VENV_DIR}"
        print_status "Virtual environment created"
    else
        print_warning "Virtual environment already exists"
    fi

    # Activate venv
    source "${VENV_DIR}/bin/activate"

    # Upgrade pip
    pip install --upgrade pip > /dev/null 2>&1
    print_status "Virtual environment ready"
}

# Install dependencies
install_deps() {
    echo "Installing dependencies..."
    source "${VENV_DIR}/bin/activate"

    # Install MCP
    pip install mcp>=1.0.0 > /dev/null 2>&1
    print_status "MCP installed"

    # Install server files
    pip install -e "${SRC_DIR}" > /dev/null 2>&1
    print_status "Server installed"
}

# Setup environment variables
setup_env() {
    echo "Setting up environment..."

    ENV_FILE="${INSTALL_DIR}/.env"
    if [ ! -f "${ENV_FILE}" ]; then
        cat > "${ENV_FILE}" << EOF
# MiniMax Configuration (optional)
# Get your API key from: https://api.minimax.io
MINIMAX_API_KEY=your_api_key_here
MINIMAX_API_URL=https://api.minimax.io/anthropic

# Server Configuration
LOG_LEVEL=INFO
MAX_CACHE_SIZE=1000
EOF
        print_status "Environment template created at ${ENV_FILE}"
        print_warning "Please edit ${ENV_FILE} and add your MiniMax API key"
    else
        print_warning "Environment file already exists"
    fi
}

# Create launcher script
create_launcher() {
    echo "Creating launcher script..."

    LAUNCHER="${INSTALL_DIR}/launch.sh"
    cat > "${LAUNCHER}" << 'EOF'
#!/bin/bash
# Launcher for Optimized NLP Server

INSTALL_DIR="$(dirname \"$0\")\"
VENV_DIR=\"${INSTALL_DIR}/venv\"

# Activate virtual environment
source \"${VENV_DIR}/bin/activate\"

# Load environment variables
if [ -f \"${INSTALL_DIR}/.env\" ]; then
    export $(cat \"${INSTALL_DIR}/.env\" | grep -v '^#' | xargs)
fi

# Launch server
python -m src.server \"$@\"
EOF

    chmod +x "${LAUNCHER}"
    print_status "Launcher created at ${LAUNCHER}"
}

# Create desktop config for Claude Desktop
create_claude_config() {
    echo "Creating Claude Desktop configuration..."

    CONFIG_DIR="${HOME}/Library/Application Support/Claude"
    [ -d "$CONFIG_DIR" ] || mkdir -p "$CONFIG_DIR"

    CONFIG_FILE="${CONFIG_DIR}/claude_desktop_config.json"

    # Check if config already exists and merge
    if [ -f "${CONFIG_FILE}" ]; then
        print_warning "Claude config already exists at ${CONFIG_FILE}"
        print_warning "Manual configuration required - see README.md"
    else
        cat > "${CONFIG_FILE}" << EOF
{
  \"mcpServers\": {
    \"optimized-nlp\": {
      \"command\": \"${INSTALL_DIR}/launch.sh\",
      \"args\": []
    }
  }
}
EOF
        print_status "Claude Desktop config created"
    fi
}

# Setup MiniMax integration
setup_minimax() {
    echo ""
    echo "Setting up MiniMax Integration..."
    echo "==============================="
    echo ""
    echo "MiniMax provides audio transcription and advanced NLP capabilities."
    echo ""
    echo "To enable MiniMax integration:"
    echo "  1. Get your API key from: https://api.minimax.io"
    echo "  2. Edit ${INSTALL_DIR}/.env"
    echo "  3. Set MINIMAX_API_KEY=your_key_here"
    echo ""
    echo "Without MiniMax, audio transcription will use fallback methods."
    echo ""
}

# Print success message
print_success() {
    echo ""
    echo "=========================================="
    echo -e "${GREEN}✅ Deployment Complete!${NC}"
    echo "=========================================="
    echo ""
    echo "Installation directory: ${INSTALL_DIR}"
    echo "Launcher script: ${INSTALL_DIR}/launch.sh"
    echo ""
    echo "Next steps:"
    echo "  1. Edit ${INSTALL_DIR}/.env and add MiniMax API key (optional)"
    echo "  2. Configure Claude Desktop (if needed)"
    echo "  3. Run: ${INSTALL_DIR}/launch.sh --help"
    echo ""
    echo "Usage examples:"
    echo "  ${INSTALL_DIR}/launch.sh --transport stdio"
    echo "  ${INSTALL_DIR}/launch.sh --transport streamable-http --port 8000"
    echo ""
}

# Main deployment flow
main() {
    check_python
    create_dirs
    setup_venv
    install_deps
    setup_env
    create_launcher
    create_claude_config
    setup_minimax
    print_success
}

# Run main deployment
main
